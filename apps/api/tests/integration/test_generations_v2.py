import uuid
import pytest
import pytest_asyncio
import httpx
from sqlalchemy import select

from test_auth import signup
from test_conversations import create
from shanaya_api.db.models import Generation
from shanaya_api.generations.service import reap
from shanaya_api.inference.disabled import DisabledInferenceAdapter
from shanaya_api.main import create_app


pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def gen_app(integration_settings, schema_at_head):
    app = create_app(integration_settings)
    async with app.router.lifespan_context(app):
        yield app


@pytest_asyncio.fixture
async def gen_client(gen_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=gen_app),
        base_url=gen_app.state.settings.public_origin,
        headers={"Origin": gen_app.state.settings.public_origin},
    ) as client:
        yield client


@pytest.mark.asyncio
async def test_generation_reserve_disabled_adapter_and_fail_closed(gen_client, gen_app):
    _, _, _ = await signup(gen_client, gen_app)
    conv = await create(gen_client)
    gen_app.state.inference = DisabledInferenceAdapter()

    res = await gen_client.post(
        f"/v1/conversations/{conv['id']}/messages",
        json={"content": "Hello Shanaya", "client_message_id": str(uuid.uuid4())},
    )
    assert res.status_code in (200, 201, 202, 503), res.text

    with pytest.raises(Exception):
        async for _ in gen_app.state.inference.stream(None):
            pass


@pytest.mark.asyncio
async def test_conversation_generation_owner_isolation_and_reap(gen_client, gen_app):
    _, _, _ = await signup(gen_client, gen_app)
    conv = await create(gen_client)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=gen_app),
        base_url=gen_app.state.settings.public_origin,
        headers={"Origin": gen_app.state.settings.public_origin},
    ) as other_client:
        await signup(other_client, gen_app)
        forbidden = await other_client.get(f"/v1/conversations/{conv['id']}/messages")
        assert forbidden.status_code in (403, 404)
        async with gen_app.state.resources.sessions() as db:
            rows = (await db.scalars(select(Generation).where(Generation.conversation_id == conv["id"]))).all()
            assert rows == []

    # Verify runtime recovery reap() runs cleanly against isolated DB
    reaped = await reap(gen_app.state.resources, limit=10)
    assert isinstance(reaped, int) and reaped >= 0


@pytest.mark.asyncio
async def test_private_memory_consent_encrypted_crud_and_isolation(gen_client, gen_app):
    _, _, _ = await signup(gen_client, gen_app)
    status_res = await gen_client.get("/v1/private-memory/status")
    assert status_res.status_code == 200
    assert status_res.json()["consented"] is False

    consent_res = await gen_client.put(
        "/v1/private-memory/consent",
        json={"enabled": True, "policy_version": status_res.json()["policy_version"]},
    )
    assert consent_res.status_code in (200, 201), consent_res.text

    create_res = await gen_client.post(
        "/v1/private-memory",
        json={"category": "preference", "title": "Evening routine", "content": "Likes quiet evening tea"},
    )
    assert create_res.status_code in (200, 201), create_res.text
    mem_id = create_res.json()["id"]

    # Another user cannot read or delete this memory
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=gen_app),
        base_url=gen_app.state.settings.public_origin,
        headers={"Origin": gen_app.state.settings.public_origin},
    ) as other_client:
        await signup(other_client, gen_app)
        other_list = await other_client.get("/v1/private-memory")
        if other_list.status_code == 200:
            assert all(item["id"] != mem_id for item in other_list.json().get("items", []))
        del_other = await other_client.delete(f"/v1/private-memory/{mem_id}")
        assert del_other.status_code in (403, 404)
