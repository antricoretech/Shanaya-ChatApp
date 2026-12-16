from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from shanaya_api.catalog_jobs import schedule_release_reminders
from shanaya_api.db.models import (CatalogMedia, MediaFavorite, Release, ReleaseReminder,
                                   EmailOutbox, UserPreferences, utcnow)
from shanaya_api.workers import cleanup, deliver
from test_auth import auth_app, client, signup

pytestmark = pytest.mark.integration


def synthetic_media(root, *, title="Test illustration", plan="Free"):
    key = f"{uuid4()}.svg"
    (root / key).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><rect width="1" height="1" fill="#432"/></svg>')
    return CatalogMedia(id=uuid4(), title=title, collection="Test collection", kind="photo", required_plan=plan,
                        category="Stories", description="Synthetic test fixture", preview_asset_key=key,
                        full_asset_key=key, content_type="image/svg+xml", status="published", synthetic=True,
                        provenance="Original synthetic test fixture", created_at=utcnow(), updated_at=utcnow())


@pytest.mark.asyncio
async def test_media_owner_scoped_favourites_and_authoritative_asset_gate(client, auth_app, tmp_path):
    await signup(client, auth_app)
    auth_app.state.settings.media_storage_dir = tmp_path
    async with auth_app.state.resources.sessions() as db, db.begin():
        free = synthetic_media(tmp_path)
        paid = synthetic_media(tmp_path, title="Paid illustration", plan="Premium")
        db.add_all([free, paid])
    page = (await client.get('/v1/media')).json()
    assert {item['id'] for item in page} >= {str(free.id), str(paid.id)}
    assert (await client.post(f'/v1/media/{free.id}/favorite')).status_code == 204
    assert (await client.post(f'/v1/media/{free.id}/favorite')).status_code == 204
    favorites = (await client.get('/v1/media?favorites=true')).json()
    assert [item['id'] for item in favorites] == [str(free.id)]
    free_full = await client.get(f'/v1/media/{free.id}/asset?variant=full')
    assert free_full.status_code == 403 and free_full.json()['error']['code'] == 'unlock_required'
    paid_full = await client.get(f'/v1/media/{paid.id}/asset?variant=full')
    assert paid_full.status_code == 403 and paid_full.json()['error']['code'] == 'entitlement_required'
    assert (await client.get(f'/v1/media/{paid.id}/asset?variant=preview')).status_code == 200
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url='http://test', headers={'Origin': 'http://localhost:3000'}) as other:
        await signup(other, auth_app)
        assert (await other.get('/v1/media?favorites=true')).json() == []
        assert (await other.get(f'/v1/media/{free.id}/asset?variant=full')).status_code == 403
        assert (await other.get(f'/v1/media/{paid.id}/asset?variant=full')).status_code == 403
    await client.delete(f'/v1/media/{free.id}/favorite')
    assert (await client.get('/v1/media?favorites=true')).json() == []
    async with auth_app.state.resources.sessions() as db:
        assert await db.scalar(select(MediaFavorite.id).where(MediaFavorite.media_id == free.id)) is None


@pytest.mark.asyncio
async def test_release_interest_reminder_job_delivery_and_unsubscribe(client, auth_app):
    email, _, _ = await signup(client, auth_app)
    release = Release(id=uuid4(), title="Test release", kind="Synthetic story", category="Stories",
                      release_at=utcnow() + timedelta(minutes=20), required_plan="Free",
                      description="A synthetic reminder fixture.", status="scheduled", synthetic=True,
                      provenance="Original synthetic test fixture", created_at=utcnow(), updated_at=utcnow())
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add(release)
    response = await client.put('/v1/releases/interests', json={'categories': ['Stories', 'Video Diaries', 'Stories']})
    assert response.status_code == 200 and response.json()['categories'] == ['Stories', 'Video Diaries']
    assert (await client.get('/v1/releases/interests')).json()['categories'] == ['Stories', 'Video Diaries']
    reminder_response = await client.post(f'/v1/releases/{release.id}/reminder', json={})
    assert reminder_response.status_code == 201, reminder_response.text
    scheduled = reminder_response.json()
    assert scheduled['release_title'] == release.title and scheduled['status'] == 'pending'
    async with auth_app.state.resources.sessions() as db:
        preference = await db.get(UserPreferences, (await db.scalar(select(ReleaseReminder.owner_id).where(ReleaseReminder.id == scheduled['id']))))
        assert preference.release_notifications is True
    sent = []
    queued = await schedule_release_reminders(auth_app.state.resources, auth_app.state.settings)
    assert queued == 1
    async with auth_app.state.resources.sessions() as db:
        job = await db.get(ReleaseReminder, scheduled['id'])
        assert job.status == 'queued' and job.attempts == 0
    async def fake_sender(message, **_kwargs):
        sent.append(message)
    count = await deliver(auth_app.state.resources, auth_app.state.settings, sender=fake_sender)
    assert count >= 1 and any(message['To'] == email for message in sent)
    reminders = (await client.get('/v1/releases/reminders')).json()
    assert reminders[0]['status'] == 'sent'
    release_items = (await client.get('/v1/releases')).json()['items']
    assert next(item for item in release_items if item['id'] == str(release.id))['reminded'] is True
    assert (await client.delete(f'/v1/releases/{release.id}/reminder')).status_code == 204
    assert (await client.get('/v1/releases/reminders')).json() == []
    async with auth_app.state.resources.sessions() as db:
        assert await db.get(ReleaseReminder, scheduled['id']) is None


@pytest.mark.asyncio
async def test_reminder_delivery_retries_and_preference_opt_out_clears_jobs(client, auth_app):
    await signup(client, auth_app)
    release = Release(id=uuid4(), title="Retry release", kind="Synthetic story", category="Stories",
                      release_at=utcnow() + timedelta(minutes=20), required_plan="Free",
                      description="Retry fixture.", status="scheduled", synthetic=True,
                      provenance="Original synthetic test fixture", created_at=utcnow(), updated_at=utcnow())
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add(release)
    created = await client.post(f'/v1/releases/{release.id}/reminder', json={})
    reminder_id = created.json()['id']
    await schedule_release_reminders(auth_app.state.resources, auth_app.state.settings)
    async def failing_sender(*_args, **_kwargs):
        raise RuntimeError("SMTP details stay private")
    assert await deliver(auth_app.state.resources, auth_app.state.settings, sender=failing_sender) == 0
    async with auth_app.state.resources.sessions() as db, db.begin():
        reminder = await db.get(ReleaseReminder, reminder_id)
        outbox = await db.scalar(select(EmailOutbox).where(EmailOutbox.reminder_id == reminder.id))
        assert reminder.status == "queued" and reminder.attempts == 1 and outbox.attempts == 1
        outbox.next_attempt_at = utcnow() - timedelta(seconds=1)
    async def successful_sender(*_args, **_kwargs):
        return None
    assert await deliver(auth_app.state.resources, auth_app.state.settings, sender=successful_sender) == 1
    async with auth_app.state.resources.sessions() as db:
        assert (await db.get(ReleaseReminder, reminder_id)).status == "sent"

    second_release = Release(id=uuid4(), title="Opt-out release", kind="Synthetic story", category="Stories",
                             release_at=utcnow() + timedelta(minutes=20), required_plan="Free",
                             description="Opt-out fixture.", status="scheduled", synthetic=True,
                             provenance="Original synthetic test fixture", created_at=utcnow(), updated_at=utcnow())
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add(second_release)
    second = await client.post(f'/v1/releases/{second_release.id}/reminder', json={})
    assert second.status_code == 201
    assert (await client.patch('/v1/me/preferences', json={'release_notifications': False})).status_code == 200
    assert (await client.get('/v1/releases/reminders')).json() == []
    async with auth_app.state.resources.sessions() as db:
        assert await db.get(ReleaseReminder, second.json()['id']) is None
        assert await db.scalar(select(EmailOutbox.id).where(EmailOutbox.reminder_id == second.json()['id'])) is None
