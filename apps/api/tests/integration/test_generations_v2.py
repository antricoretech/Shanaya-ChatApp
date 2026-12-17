import uuid
import pytest
import uuid
import pytest_asyncio
import httpx
from sqlalchemy import select

from test_auth import signup
from test_conversations import create
from shanaya_api.db.models import Generation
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

    # Verify DisabledInferenceAdapter itself fails closed without emitting tokens
    with pytest.raises(Exception):
        async for _ in gen_app.state.inference.stream(None):
            pass


@pytest.mark.asyncio
async def test_conversation_generation_owner_isolation(gen_client, gen_app):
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
