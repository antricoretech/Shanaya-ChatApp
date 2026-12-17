from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from sqlalchemy import select
from pydantic import SecretStr

from shanaya_api.db.models import PrivateMemory
from shanaya_api.main import create_app
from shanaya_api.workers import cleanup
from tests.integration.test_auth import ORIGIN, signup

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def memory_app(integration_settings, schema_at_head):
    settings = integration_settings.model_copy(update={
        "rate_limit_prefix": f"memory:{uuid4()}",
        "private_memory_enabled": True,
        "private_memory_privacy_gate_approved": True,
        "memory_encryption_key": SecretStr(Fernet.generate_key().decode()),
    })
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        yield app


@pytest_asyncio.fixture
async def memory_client(memory_app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=memory_app),
        base_url="http://test", headers={"Origin": ORIGIN}) as client:
        yield client


@pytest.mark.asyncio
async def test_private_memory_is_manual_encrypted_owner_scoped_exportable_and_deletable(memory_client, memory_app):
    _, account, _ = await signup(memory_client, memory_app)
    status = await memory_client.get("/v1/private-memory/status")
    assert status.status_code == 200
    status_json = status.json()
    assert status_json["available"] is True
    assert status_json["consented"] is False
    assert status_json["policy_version"] == "private-memory-local-v2"
    assert status_json["retrieval_active"] is False
    assert status_json["stored_count"] == 0
    assert status_json["semantic_consented"] is False
    assert status_json["semantic_policy_version"] == "private-memory-semantic-local-v1"
    denied = await memory_client.post("/v1/private-memory", json={
        "title": "My preference", "content": "I like quiet walks.", "category": "preference"})
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "memory_consent_required"
    consent = await memory_client.put("/v1/private-memory/consent", json={
        "enabled": True, "policy_version": "private-memory-local-v2"})
    assert consent.status_code == 200 and consent.json()["consented"] is True
    created = await memory_client.post("/v1/private-memory", json={
        "title": "My preference", "content": "I like quiet walks.", "category": "preference"})
    assert created.status_code == 201, created.text
    memory_id = created.json()["id"]
    assert created.json()["origin"] == "user_authored"
    async with memory_app.state.resources.sessions() as db:
        row = await db.get(PrivateMemory, memory_id)
        assert "My preference" not in row.encrypted_title
        assert "quiet walks" not in row.encrypted_content

    other = httpx.AsyncClient(transport=httpx.ASGITransport(app=memory_app), base_url="http://test", headers={"Origin": ORIGIN})
    try:
        await signup(other, memory_app)
        assert (await other.get("/v1/private-memory")).status_code == 403
        opted_in = await other.put("/v1/private-memory/consent", json={
            "enabled": True, "policy_version": "private-memory-local-v2"})
        assert opted_in.status_code == 200
        cross_owner = await other.patch(f"/v1/private-memory/{memory_id}", json={"title": "stolen"})
        assert cross_owner.status_code == 404
    finally:
        await other.aclose()

    changed = await memory_client.patch(f"/v1/private-memory/{memory_id}", json={"content": "I like quiet beach walks."})
    assert changed.status_code == 200 and changed.json()["content"] == "I like quiet beach walks."
    reauth = await memory_client.post("/v1/auth/reauthenticate", json={"password": "A long unique password 731!"})
    assert reauth.status_code == 200
    memory_client.headers["X-CSRF-Token"] = reauth.json()["csrf_token"]
    export = await memory_client.get("/v1/me/export")
    assert export.status_code == 200
    assert export.json()["private_memories"][0]["content"] == "I like quiet beach walks."
    assert export.json()["preferences"]["private_memory_enabled"] is True
    assert export.json()["preferences"]["private_memory_consent_version"] == "private-memory-local-v2"

    disabled = await memory_client.put("/v1/private-memory/consent", json={"enabled": False})
    assert disabled.status_code == 200 and disabled.json()["consented"] is False
    async with memory_app.state.resources.sessions() as db:
        assert await db.scalar(select(PrivateMemory.id).where(PrivateMemory.owner_id == account["user"]["id"])) is None
    assert (await memory_client.get("/v1/private-memory")).status_code == 403


@pytest.mark.asyncio
async def test_private_memory_policy_and_content_validation(memory_client, memory_app):
    await signup(memory_client, memory_app)
    stale_policy = await memory_client.put("/v1/private-memory/consent", json={
        "enabled": True, "policy_version": "private-memory-local-v1"})
    assert stale_policy.status_code == 409 and stale_policy.json()["error"]["code"] == "memory_policy_changed"
    stale = await memory_client.put("/v1/private-memory/consent", json={"enabled": True, "policy_version": "old"})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "memory_policy_changed"
    invalid = await memory_client.post("/v1/private-memory", json={"title": "", "content": "x", "category": "invalid"})
    assert invalid.status_code == 422
    whitespace = await memory_client.post("/v1/private-memory", json={"title": "  ", "content": "x"})
    assert whitespace.status_code == 422


@pytest.mark.asyncio
async def test_account_deletion_worker_cascades_private_memory(memory_client, memory_app):
    _, account, _ = await signup(memory_client, memory_app)
    consent = await memory_client.put("/v1/private-memory/consent", json={
        "enabled": True, "policy_version": "private-memory-local-v2"})
    assert consent.status_code == 200
    created = await memory_client.post("/v1/private-memory", json={"title": "A note", "content": "Synthetic test note."})
    assert created.status_code == 201
    auth = await memory_client.post("/v1/auth/reauthenticate", json={"password": "A long unique password 731!"})
    assert auth.status_code == 200
    memory_client.headers["X-CSRF-Token"] = auth.json()["csrf_token"]
    deletion = await memory_client.delete("/v1/me")
    assert deletion.status_code == 202
    assert await cleanup(memory_app.state.resources, memory_app.state.settings) == 1
    async with memory_app.state.resources.sessions() as db:
        assert await db.scalar(select(PrivateMemory.id).where(PrivateMemory.owner_id == account["user"]["id"])) is None
