import asyncio
import json
from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from sqlalchemy import select, update

from shanaya_api.main import create_app
from shanaya_api.db.models import AuthToken, EmailOutbox, Session, User, Acknowledgement, AccountDeletionRequest, utcnow
from shanaya_api.workers import cleanup, deliver

pytestmark = pytest.mark.integration

PASSWORD = "A long unique password 731!"
ORIGIN = "http://localhost:3000"


@pytest_asyncio.fixture
async def auth_app(integration_settings, schema_at_head):
    settings = integration_settings.model_copy(update={"rate_limit_prefix": f"test:{uuid4()}"})
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        yield app


@pytest_asyncio.fixture
async def client(auth_app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url="http://test", headers={"Origin": ORIGIN}) as client:
        yield client


async def csrf(client):
    response = await client.get("/v1/auth/csrf")
    assert response.status_code == 200
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return response


async def token_for(app, email, purpose):
    async with app.state.resources.sessions() as db:
        row = await db.scalar(select(EmailOutbox).join(User, User.id == EmailOutbox.user_id).join(AuthToken, AuthToken.id == EmailOutbox.token_id)
                     .where(User.email_normalized == email, AuthToken.purpose == purpose).order_by(EmailOutbox.created_at.desc()))
        assert row is not None
        payload = json.loads(Fernet(app.state.settings.outbox_key.get_secret_value().encode()).decrypt(row.encrypted_payload.encode()))
        return payload["body"].split("#token=")[1].split()[0]


async def signup(client, app):
    email = f"{uuid4()}@example.com"
    await csrf(client)
    body = {
        "email": email,
        "password": PASSWORD,
        "display_name": "Test Friend",
        "adult_attested": True,
        "terms_version": app.state.settings.policy_version,
        "privacy_version": app.state.settings.policy_version,
        "ai_disclosure_version": app.state.settings.policy_version,
    }
    response = await client.post("/v1/auth/register", json=body)
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return email, response.json(), body


async def login(client, email):
    await csrf(client)
    response = await client.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return response


@pytest.mark.asyncio
async def test_verification_rotation_cookie_digest_and_acknowledgements(client, auth_app):
    await csrf(client)
    old = client.cookies.get("shanaya_session_dev")
    email, account, body = await signup(client, auth_app)
    assert client.cookies.get("shanaya_session_dev") != old
    assert (await client.get("/v1/me")).json()["email"] == email
    async with auth_app.state.resources.sessions() as db:
        user = await db.scalar(select(User).where(User.email_normalized == email))
        assert user.password_hash.startswith("$argon2id$")
        sessions = (await db.scalars(select(Session).where(Session.user_id == user.id))).all()
        assert all(s.token_digest != client.cookies.get("shanaya_session_dev") for s in sessions)
        acks = (await db.scalars(select(Acknowledgement).where(Acknowledgement.user_id == user.id))).all()
        assert len(acks) == 4
        assert next(a for a in acks if a.kind == "adult_eligibility").method == "self_attestation"
    verify_body = {k: v for k, v in body.items() if k != "email"}
    assert (await client.post("/v1/auth/email/verify", json={"token": "x" * 64, **verify_body})).status_code == 400
    response = await client.get("/v1/auth/csrf")
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_csrf_origin_and_generic_login(client, auth_app):
    await signup(client, auth_app)
    assert (await client.post("/v1/auth/logout", headers={"X-CSRF-Token": "wrong"})).status_code == 403
    assert (await client.patch("/v1/me", json={"display_name": "Intruder"}, headers={"Origin": "https://evil.example"})).status_code == 403
    await client.post("/v1/auth/logout")
    await csrf(client)
    existing = await client.post("/v1/auth/login", json={"email": "nobody@example.com", "password": "invalid"})
    assert existing.status_code == 401
    assert "nobody" not in existing.text
    assert (await client.post("/v1/auth/password/reset/request", json={"email": "nobody@example.com"})).status_code == 202


@pytest.mark.asyncio
async def test_reset_single_use_revokes_all_sessions(client, auth_app):
    email, account, _ = await signup(client, auth_app)
    old_cookie = client.cookies.get("shanaya_session_dev")
    assert (await client.post("/v1/auth/password/reset/request", json={"email": email})).status_code == 202
    token = await token_for(auth_app, email, "reset")
    body = {"token": token, "new_password": "Another unique long password 893!"}
    assert (await client.post("/v1/auth/password/reset/confirm", json=body)).status_code == 200
    client.cookies.set("shanaya_session_dev", old_cookie)
    assert (await client.get("/v1/me")).status_code == 401
    client.cookies.clear()
    await csrf(client)
    assert (await client.post("/v1/auth/password/reset/confirm", json=body)).status_code == 400
    assert (await client.post("/v1/auth/login", json={"email": email, "password": PASSWORD})).status_code == 401


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["last_seen_at", "expires_at"])
async def test_idle_and_absolute_expiry(client, auth_app, field):
    email, account, _ = await signup(client, auth_app)
    async with auth_app.state.resources.sessions() as db, db.begin():
        await db.execute(update(Session).where(Session.id == account["session"]["id"]).values(**{field: utcnow() - timedelta(days=2)}))
    assert (await client.get("/v1/me")).status_code == 401
    assert (await client.patch("/v1/me", json={"display_name": "Expired"})).status_code == 401


@pytest.mark.asyncio
async def test_renewal_does_not_extend_absolute_and_revocation(client, auth_app):
    email, account, _ = await signup(client, auth_app)
    first = await client.get("/v1/auth/sessions")
    assert first.json()[0]["expires_at"] == account["session"]["expires_at"]
    response = await client.post("/v1/auth/reauthenticate", json={"password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["session"]["id"] != account["session"]["id"]
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    assert (await client.delete(f'/v1/auth/sessions/{response.json()["session"]["id"]}')).status_code == 204
    assert (await client.get("/v1/me")).status_code == 401


@pytest.mark.asyncio
async def test_redis_failure_fails_closed_but_logout_works(client, auth_app, monkeypatch):
    email, _, _ = await signup(client, auth_app)
    async def fail(*args, **kwargs):
        from redis.exceptions import ConnectionError
        raise ConnectionError("secret connection")
    monkeypatch.setattr(auth_app.state.resources.redis, "eval", fail)
    response = await client.post("/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 503 and "secret" not in response.text
    assert (await client.post("/v1/auth/logout")).status_code == 204


@pytest.mark.asyncio
async def test_deactivation_reactivation_and_deletion_worker(client, auth_app):
    email, account, _ = await signup(client, auth_app)
    assert (await client.post("/v1/me/deactivate")).status_code == 204
    assert (await client.get("/v1/me")).status_code == 401
    await csrf(client)
    assert (await client.post("/v1/auth/reactivation/request", json={"email": email})).status_code == 202
    token = await token_for(auth_app, email, "reactivate")
    response = await client.post("/v1/auth/reactivation/confirm", json={"token": token, "password": PASSWORD})
    assert response.status_code == 200
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    requested = await client.delete("/v1/me")
    assert requested.status_code == 202 and requested.json()["status"] == "pending"
    status_cookie = next(value for value in requested.headers.get_list("set-cookie") if value.startswith("shanaya_deletion_status="))
    assert "httponly" in status_cookie.lower() and "samesite=strict" in status_cookie.lower()
    assert (await client.get("/v1/me")).status_code == 401
    status = await client.get("/v1/me/deletion-status")
    assert status.status_code == 200 and status.json()["status"] == "pending"
    await cleanup(auth_app.state.resources, auth_app.state.settings)
    completed = await client.get("/v1/me/deletion-status")
    assert completed.status_code == 200 and completed.json()["status"] == "completed"
    assert await cleanup(auth_app.state.resources, auth_app.state.settings) == 0
    async with auth_app.state.resources.sessions() as db:
        assert await db.get(User, account["user"]["id"]) is None
        request_row = await db.scalar(select(AccountDeletionRequest).where(
            AccountDeletionRequest.token_digest.is_not(None)))
        assert request_row is not None and request_row.user_id is None and request_row.status == "completed"


@pytest.mark.asyncio
async def test_preferences_export_and_recent_password_confirmation(client, auth_app):
    _, account, _ = await signup(client, auth_app)
    prefs = await client.patch("/v1/me/preferences", json={
        "release_notifications": True, "default_conversation_mode": "playful", "language_preference": "hinglish"})
    assert prefs.status_code == 200
    assert prefs.json()["release_notifications"] is True
    assert prefs.json()["default_conversation_mode"] == "playful"
    assert prefs.json()["language_preference"] == "hinglish"
    bad = await client.patch("/v1/me/preferences", json={
        "release_notifications": True, "default_conversation_mode": "unsafe", "language_preference": "hinglish"})
    assert bad.status_code == 422
    conversation = await client.post("/v1/conversations", json={
        "client_request_id": str(uuid4()), "mode": "romantic", "title": "Private export test"})
    assert conversation.status_code == 201
    message = await client.post(f"/v1/conversations/{conversation.json()['id']}/messages", json={
        "client_message_id": str(uuid4()), "content": "A private synthetic test message."})
    assert message.status_code == 201
    async with auth_app.state.resources.sessions() as db, db.begin():
        await db.execute(update(Session).where(Session.id == account["session"]["id"]).values(
            reauthenticated_at=utcnow() - timedelta(minutes=10)))
    denied = await client.get("/v1/me/export")
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "reauthentication_required"
    response = await client.post("/v1/auth/reauthenticate", json={"password": PASSWORD})
    assert response.status_code == 200
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    exported = await client.get("/v1/me/export")
    assert exported.status_code == 200 and exported.headers["cache-control"] == "no-store"
    data = exported.json()
    assert data["format"] == "shanaya-account-export-v1"
    assert data["preferences"]["language_preference"] == "hinglish"
    assert data["messages"][0]["content"] == "A private synthetic test message."
    assert data["conversations"][0]["title"] == "Private export test"
    assert "password_hash" not in str(data) and "csrf_token" not in str(data)
    assert "shanaya-account-export-" in exported.headers["content-disposition"]
    other_client = httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url="http://test", headers={"Origin": ORIGIN})
    try:
        await signup(other_client, auth_app)
        other_export = await other_client.get("/v1/me/export")
        assert other_export.status_code == 200
        assert other_export.json()["messages"] == []
        assert other_export.json()["account"]["id"] != data["account"]["id"]
    finally:
        await other_client.aclose()


@pytest.mark.asyncio
async def test_recent_auth_required(client, auth_app):
    _, account, _ = await signup(client, auth_app)
    async with auth_app.state.resources.sessions() as db, db.begin():
        await db.execute(update(Session).where(Session.id == account["session"]["id"]).values(reauthenticated_at=utcnow() - timedelta(minutes=10)))
    assert (await client.delete("/v1/me")).status_code == 403
    assert (await client.post("/v1/auth/logout-all")).status_code == 204


@pytest.mark.asyncio
async def test_outbox_encryption_retry_and_delivery(client, auth_app):
    email, account, _ = await signup(client, auth_app)
    await client.post("/v1/auth/password/reset/request", json={"email": email})
    async def failed(*args, **kwargs):
        raise OSError("sensitive SMTP response")
    await deliver(auth_app.state.resources, auth_app.state.settings, sender=failed, batch_size=100)
    async with auth_app.state.resources.sessions() as db, db.begin():
        row = await db.scalar(select(EmailOutbox).where(EmailOutbox.user_id == account["user"]["id"]))
        assert email not in row.encrypted_payload and "#token" not in row.encrypted_payload
        assert row.attempts == 1 and row.next_attempt_at > utcnow()
        row.next_attempt_at = utcnow() - timedelta(seconds=1)
    delivered = []
    async def sent(message, **kwargs):
        delivered.append(message)
    assert await deliver(auth_app.state.resources, auth_app.state.settings, sender=sent) >= 1
    assert any(m["To"] == email for m in delivered)


@pytest.mark.asyncio
async def test_rate_limits_and_new_token_revokes_old(client, auth_app):
    await csrf(client)
    email = f'{uuid4()}@example.com'
    assert (await client.post('/v1/auth/email/verification/resend', json={'email': email})).status_code == 202
    first = await token_for(auth_app, email, 'verify')
    assert (await client.post('/v1/auth/email/verification/resend', json={'email': email})).status_code == 202
    second = await token_for(auth_app, email, 'verify')
    assert first != second
    body = {'token': first, 'password': PASSWORD, 'display_name': 'Friend', 'adult_attested': True,
            'terms_version': 'development-v1', 'privacy_version': 'development-v1', 'ai_disclosure_version': 'development-v1'}
    assert (await client.post('/v1/auth/email/verify', json=body)).status_code == 400
    assert (await client.post('/v1/auth/email/verification/resend', json={'email': email})).status_code == 202
    response = await client.post('/v1/auth/email/verification/resend', json={'email': email})
    assert response.status_code == 429 and int(response.headers['retry-after']) > 0


@pytest.mark.asyncio
async def test_profile_preferences_and_critical_validation(client, auth_app):
    email, account, _ = await signup(client, auth_app)
    assert (await client.patch('/v1/me', json={'display_name': 'Updated name'})).json()['display_name'] == 'Updated name'
    assert (await client.patch('/v1/me/preferences', json={'release_notifications': True})).status_code == 200
    assert (await client.get('/v1/me/preferences')).json()['release_notifications'] is True
    assert (await client.patch('/v1/me/preferences', json={'memory': True})).status_code == 422
    assert (await client.patch('/v1/me', json={'display_name': 'X', 'email': 'other@example.com'})).status_code == 422
    await client.post('/v1/auth/logout-all')
    assert (await client.get('/v1/auth/sessions')).status_code == 401


@pytest.mark.asyncio
async def test_recovery_expiry_and_simultaneous_consumption(client, auth_app):
    email, _, _ = await signup(client, auth_app)
    await client.post('/v1/auth/password/reset/request', json={'email': email})
    token = await token_for(auth_app, email, 'reset')
    body = {'token': token, 'new_password': 'An entirely different password 567!'}
    responses = await asyncio.gather(*[client.post('/v1/auth/password/reset/confirm', json=body) for _ in range(2)])
    assert sorted(r.status_code for r in responses) == [200, 400]
    client.cookies.clear(); await csrf(client)
    await client.post('/v1/auth/password/reset/request', json={'email': email})
    token = await token_for(auth_app, email, 'reset')
    async with auth_app.state.resources.sessions() as db, db.begin():
        await db.execute(update(AuthToken).where(AuthToken.digest == __import__('hashlib').sha256(token.encode()).hexdigest()).values(expires_at=utcnow()-timedelta(seconds=1)))
    assert (await client.post('/v1/auth/password/reset/confirm', json={**body, 'token': token})).status_code == 400


@pytest.mark.asyncio
async def test_outbox_exhaustion_and_security_retention(client, auth_app):
    email, account, _ = await signup(client, auth_app)
    await client.post('/v1/auth/password/reset/request', json={'email': email})
    async with auth_app.state.resources.sessions() as db, db.begin():
        rows = (await db.scalars(select(EmailOutbox).where(EmailOutbox.user_id == account['user']['id']))).all()
        for row in rows:
            row.attempts = 4
        db.add(Session(kind='preauth', token_digest='retention-'+str(uuid4()), csrf_secret='dummy',
                       expires_at=utcnow()-timedelta(days=31)))
    async def fail(*args, **kwargs):
        raise OSError('redact this')
    await deliver(auth_app.state.resources, auth_app.state.settings, sender=fail, batch_size=100)
    await cleanup(auth_app.state.resources, auth_app.state.settings)
    async with auth_app.state.resources.sessions() as db:
        assert await db.scalar(select(EmailOutbox).where(EmailOutbox.user_id == account['user']['id'])) is None
        assert await db.scalar(select(Session).where(Session.expires_at < utcnow()-timedelta(days=30))) is None


@pytest.mark.asyncio
async def test_auth_cors_allowlist(client, integration_settings):
    origin = integration_settings.cors_origins[0]
    allowed = await client.options('/v1/auth/login', headers={
        'Origin': origin, 'Access-Control-Request-Method': 'POST',
        'Access-Control-Request-Headers': 'x-csrf-token,content-type',
    })
    assert allowed.status_code == 200
    assert allowed.headers['access-control-allow-origin'] == origin
    assert 'POST' in allowed.headers['access-control-allow-methods']

    rejected = await client.options('/v1/auth/login', headers={
        'Origin': 'https://untrusted.example', 'Access-Control-Request-Method': 'POST',
        'Access-Control-Request-Headers': 'x-csrf-token,content-type',
    })
    assert rejected.status_code == 400
    assert rejected.json()['error']['code'] == 'cors_rejected'
