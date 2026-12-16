from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from shanaya_api.db.models import (CatalogMedia, MediaUnlock, MembershipEvent,
    MembershipSubscription, utcnow)
from shanaya_api.workers import expire_memberships
from test_auth import auth_app, client, signup

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def simulator_enabled(auth_app):
    auth_app.state.settings.billing_simulator_enabled = True


def media(root, *, title, kind="photo", plan="Free"):
    key = f"{uuid4()}.svg"
    (root / key).write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>')
    return CatalogMedia(id=uuid4(), title=title, collection="Synthetic tests", kind=kind,
        required_plan=plan, category="Stories", description="synthetic only",
        preview_asset_key=key, full_asset_key=key, content_type="image/svg+xml",
        status="published", synthetic=True, provenance="Synthetic integration fixture",
        created_at=utcnow(), updated_at=utcnow())


@pytest.mark.asyncio
async def test_plan_catalog_matches_approved_tiers_and_new_account_starts_free(client, auth_app):
    await signup(client, auth_app)
    plans = (await client.get('/v1/membership/plans')).json()
    assert [(p['name'], p['price_inr_example'], p['photo_unlocks_per_period'], p['video_unlocks_per_period'])
            for p in plans['plans']] == [('Free', 0, 3, 1), ('Premium', 399, 20, 5), ('Premium Plus', 799, 60, 15)]
    current = (await client.get('/v1/membership/me')).json()
    assert current['recorded_plan'] == 'free' and current['plan']['name'] == 'Free'
    assert current['usage'] == {'photos_used': 0, 'videos_used': 0, 'photos_limit': 3, 'videos_limit': 1}
    assert plans['billing_simulator_enabled'] is True


@pytest.mark.asyncio
async def test_server_unlock_quota_asset_access_and_owner_isolation(client, auth_app, tmp_path):
    _email, account, _ = await signup(client, auth_app)
    auth_app.state.settings.media_storage_dir = tmp_path
    pictures = [media(tmp_path, title=f"Free photo {i}") for i in range(4)]
    video = media(tmp_path, title="Free video", kind="video")
    paid = media(tmp_path, title="Paid photo", plan="Premium")
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add_all([*pictures, video, paid])
    too_early = await client.post(f'/v1/membership/media/{paid.id}/unlock')
    assert too_early.status_code == 403 and too_early.json()['error']['code'] == 'entitlement_required'
    before_unlock = await client.get(f'/v1/media/{pictures[0].id}/asset?variant=full')
    assert before_unlock.status_code == 403 and before_unlock.json()['error']['code'] == 'unlock_required'
    for item in pictures[:3]:
        assert (await client.post(f'/v1/membership/media/{item.id}/unlock')).status_code == 201
    limited = await client.post(f'/v1/membership/media/{pictures[3].id}/unlock')
    assert limited.status_code == 409 and limited.json()['error']['code'] == 'usage_limit_reached'
    assert (await client.post(f'/v1/membership/media/{video.id}/unlock')).status_code == 201
    video2 = media(tmp_path, title="Free video two", kind="video")
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add(video2)
    assert (await client.post(f'/v1/membership/media/{video2.id}/unlock')).json()['error']['code'] == 'usage_limit_reached'
    full = await client.get(f'/v1/media/{pictures[0].id}/asset?variant=full')
    assert full.status_code == 200 and full.headers['content-security-policy'].endswith('sandbox')
    unlocked = (await client.get('/v1/media')).json()
    assert next(item for item in unlocked if item['id'] == str(pictures[0].id))['is_unlocked'] is True
    async with auth_app.state.resources.sessions() as db:
        count = await db.scalar(select(func.count()).select_from(MediaUnlock).where(
            MediaUnlock.owner_id == account['user']['id']))
    assert count == 4
    # A second cookie jar cannot reuse the first account's unlock.
    import httpx
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url='http://test', headers={'Origin': 'http://localhost:3000'}) as other:
        await signup(other, auth_app)
        response = await other.get(f'/v1/media/{pictures[0].id}/asset?variant=full')
        assert response.status_code == 403 and response.json()['error']['code'] == 'unlock_required'


@pytest.mark.asyncio
async def test_local_plan_switch_is_idempotent_and_payment_failure_recovers(client, auth_app, tmp_path):
    _email, account, _ = await signup(client, auth_app)
    auth_app.state.settings.media_storage_dir = tmp_path
    paid = media(tmp_path, title="Premium synthetic", plan="Premium")
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add(paid)
    first_key = str(uuid4())
    body = {'plan_code': 'premium', 'client_event_id': first_key}
    switched = await client.post('/v1/membership/simulator/switch', json=body)
    assert switched.status_code == 200 and switched.json()['payment_status'] == 'simulated_success'
    assert (await client.post('/v1/membership/simulator/switch', json=body)).json()['recorded_plan'] == 'premium'
    failed = await client.post('/v1/membership/simulator/payment-failure', json={'client_event_id': str(uuid4())})
    assert failed.status_code == 200 and failed.json()['status'] == 'past_due'
    assert failed.json()['plan']['name'] == 'Free'
    assert (await client.post(f'/v1/membership/media/{paid.id}/unlock')).status_code == 403
    recovered = await client.post('/v1/membership/simulator/payment-success', json={'client_event_id': str(uuid4())})
    assert recovered.status_code == 200 and recovered.json()['status'] == 'active'
    assert (await client.post(f'/v1/membership/media/{paid.id}/unlock')).status_code == 201
    cancel = await client.post('/v1/membership/simulator/cancel', json={'client_event_id': str(uuid4())})
    assert cancel.status_code == 200 and cancel.json()['cancel_at_period_end'] is True
    async with auth_app.state.resources.sessions() as db:
        assert await db.scalar(select(func.count()).select_from(MembershipEvent).where(
            MembershipEvent.owner_id == account['user']['id'])) == 4


@pytest.mark.asyncio
async def test_period_expiry_returns_plan_to_free_and_keeps_unlock_history(client, auth_app):
    _email, account, _ = await signup(client, auth_app)
    await client.post('/v1/membership/simulator/switch', json={'plan_code': 'premium_plus', 'client_event_id': str(uuid4())})
    async with auth_app.state.resources.sessions() as db, db.begin():
        sub = await db.scalar(select(MembershipSubscription).where(
            MembershipSubscription.user_id == account['user']['id']))
        sub.current_period_start = utcnow() - timedelta(days=31)
        sub.current_period_end = utcnow() - timedelta(seconds=1)
    assert await expire_memberships(auth_app.state.resources) == 1
    result = (await client.get('/v1/membership/me')).json()
    assert result['recorded_plan'] == 'free' and result['status'] == 'expired'
    assert result['payment_status'] == 'not_required'


@pytest.mark.asyncio
async def test_simulator_is_closed_when_flag_is_disabled(client, auth_app):
    await signup(client, auth_app)
    auth_app.state.settings.billing_simulator_enabled = False
    response = await client.post('/v1/membership/simulator/switch', json={
        'plan_code': 'premium', 'client_event_id': str(uuid4())})
    assert response.status_code == 403 and response.json()['error']['code'] == 'billing_simulator_disabled'
