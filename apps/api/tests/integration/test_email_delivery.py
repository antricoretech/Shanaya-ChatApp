"""Real SMTP delivery to the isolated Mailpit service, not a skipped mock."""
import json
import os
from pathlib import Path
from datetime import timedelta
from uuid import uuid4
import pytest
import httpx
from dotenv import dotenv_values
from sqlalchemy import select, update
from shanaya_api.auth.email import issue_token
from shanaya_api.catalog_jobs import schedule_release_reminders
from shanaya_api.db.models import EmailOutbox, Release, User, utcnow
from shanaya_api.workers import deliver
from test_auth import auth_app, client, signup

pytestmark = pytest.mark.integration


async def test_mailpit_smtp_receives_verification(live_resources, integration_settings):
    address = f'mail-{uuid4()}@example.com'
    async with live_resources.sessions() as db, db.begin():
        user = User(email=address, email_normalized=address)
        db.add(user); await db.flush()
        await issue_token(db, integration_settings, user, 'verify')
        identifier = user.id
        await db.execute(update(EmailOutbox).where(EmailOutbox.user_id == identifier).values(
            next_attempt_at=utcnow() - timedelta(days=1)))
    assert await deliver(live_resources, integration_settings, batch_size=1) == 1
    env_path = Path(os.environ.get(
        'SHANAYA_TEST_ENV_FILE', Path(__file__).resolve().parents[2] / '.env.test'
    )).resolve()
    mailpit_ui_port = dotenv_values(env_path).get('SHANAYA_MAILPIT_UI_PORT', '18025')
    async with httpx.AsyncClient(base_url=f'http://127.0.0.1:{mailpit_ui_port}') as client:
        inbox = (await client.get('/api/v1/messages')).json()
        assert any(any(to['Address'] == address for to in message['To']) for message in inbox['messages'])
    async with live_resources.sessions() as db:
        assert await db.scalar(select(EmailOutbox).where(EmailOutbox.user_id == identifier)) is None


async def test_scheduled_release_reminder_reaches_mailpit(client, auth_app, integration_settings):
    address, _, _ = await signup(client, auth_app)
    release = Release(title="Local reminder integration fixture", kind="Synthetic story", category="Stories",
        release_at=utcnow(), required_plan="Free", description="Synthetic reminder delivery check.",
        status="scheduled", synthetic=True, provenance="Original synthetic integration fixture")
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add(release)
    response = await client.post(f"/v1/releases/{release.id}/reminder", json={})
    assert response.status_code == 201
    assert await schedule_release_reminders(auth_app.state.resources, integration_settings) == 1
    async with auth_app.state.resources.sessions() as db, db.begin():
        await db.execute(update(EmailOutbox).where(EmailOutbox.reminder_id == response.json()["id"])
            .values(next_attempt_at=utcnow() - timedelta(days=1)))
    assert await deliver(auth_app.state.resources, integration_settings, batch_size=1) == 1

    env_path = Path(os.environ.get(
        'SHANAYA_TEST_ENV_FILE', Path(__file__).resolve().parents[2] / '.env.test'
    )).resolve()
    mailpit_ui_port = dotenv_values(env_path).get('SHANAYA_MAILPIT_UI_PORT', '18025')
    async with httpx.AsyncClient(base_url=f'http://127.0.0.1:{mailpit_ui_port}') as mail:
        inbox = (await mail.get('/api/v1/search', params={'query': f'to:{address}'})).json()
        assert any(any(to['Address'] == address for to in message['To']) for message in inbox['messages'])
