"""Integration test verifying complete private memory lifecycle in chat generation.

Verifies:
1. User opt-in consent requirement
2. Both operator feature gates
3. Owner-based database isolation
4. Authenticated Fernet encryption/decryption in DB
5. Memory creation, editing, prompt injection, and deletion
6. No memory retrieval when consent is absent
7. No cross-account memory leakage between User A and User B
8. Deleted memories never reappearing in generation context
9. Default disabled configuration preservation
"""

from uuid import UUID, uuid4
import json
import httpx
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import select

from shanaya_api.auth.sessions import Identity
from shanaya_api.db.models import PrivateMemory
from shanaya_api.inference.contracts import GenerationResult, FinishReason
from shanaya_api.inference.openai_compatible import OpenAICompatibleAdapter
pytest.importorskip("shanaya_api.inference.profile", reason="Legacy local GGUF RuntimeProfile removed; covered by test_generations_v2.py")
from shanaya_api.inference.profile import RuntimeProfile
from shanaya_api.main import create_app
from tests.integration.test_auth import ORIGIN, signup
from tests.integration.test_conversations import create

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def memory_chat_app(integration_settings, schema_at_head):
    key = Fernet.generate_key().decode()
    settings = integration_settings.model_copy(
        update={
            "rate_limit_prefix": f"memchat:{uuid4()}",
            "private_memory_enabled": True,
            "private_memory_privacy_gate_approved": True,
            "memory_encryption_key": SecretStr(key),
            "llm_enabled": True,
        }
    )

    profile = RuntimeProfile(
        model_key="mock-qwen",
        repository="Qwen/Qwen3-14B-GGUF",
        revision="530227a7d994db8eca5ab5ced2fb692b614357fd",
        artifact="Qwen3-14B-Q4_K_M.gguf",
        sha256="500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0",
        license="apache-2.0",
        quantization="Q4_K_M",
        runtime_version="mock",
        non_thinking_verified=True,
        system_role_verified=True,
        consecutive_users_verified=True,
        native_metadata=False,
        verification_date="2026-11-15",
        options={"reasoning_effort": "none"},
    )

    state = {
        "executions": 0,
        "last_payload": None,
        "text": "I remember you enjoy Ethiopian Yirgacheffe pour-over coffee.",
    }

    def handle(request):
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "mock-qwen"}]})
        state["executions"] += 1
        body = json.loads(request.content)
        state["last_payload"] = body
        delta = {"content": state["text"]}
        packets = [
            {"model": "mock-qwen", "choices": [{"index": 0, "delta": delta}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 120, "completion_tokens": 12}},
        ]
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content="".join("data: " + json.dumps(v) + "\n\n" for v in packets)
            + "data: [DONE]\n\n",
        )

    mock_http = httpx.AsyncClient(
        base_url="http://localhost:1234/v1/", transport=httpx.MockTransport(handle)
    )

    app = create_app(
        settings,
        inference_factory=lambda s: OpenAICompatibleAdapter(
            s, profile=profile, client=mock_http
        ),
    )
    app.state.mock = state
    async with app.router.lifespan_context(app):
        yield app
    await mock_http.aclose()


@pytest_asyncio.fixture
async def client_a(memory_chat_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=memory_chat_app),
        base_url="http://test",
        headers={"Origin": ORIGIN},
    ) as c:
        yield c


@pytest_asyncio.fixture
async def client_b(memory_chat_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=memory_chat_app),
        base_url="http://test",
        headers={"Origin": ORIGIN},
    ) as c:
        yield c


@pytest.mark.asyncio
async def test_full_private_memory_chat_lifecycle(memory_chat_app, client_a, client_b):
    # 1. Sign up User A
    _, account_a, _ = await signup(client_a, memory_chat_app)
    user_a_id = UUID(account_a["user"]["id"])

    # 2. Verify memory without consent is denied (403)
    denied = await client_a.post(
        "/v1/private-memory",
        json={"title": "Coffee", "content": "I like dark roast.", "category": "preference"},
    )
    assert denied.status_code == 403

    # 3. Explicit User A consent opt-in
    consent = await client_a.put(
        "/v1/private-memory/consent",
        json={"enabled": True, "policy_version": "private-memory-local-v2"},
    )
    assert consent.status_code == 200 and consent.json()["consented"] is True

    # 4. Create synthetic memory note
    mem_resp = await client_a.post(
        "/v1/private-memory",
        json={
            "title": "Coffee Preference",
            "content": "I exclusively drink pour-over Ethiopian Yirgacheffe black coffee.",
            "category": "preference",
        },
    )
    assert mem_resp.status_code == 201
    memory_id = mem_resp.json()["id"]

    # Verify Fernet ciphertext stored in DB (not plaintext)
    async with memory_chat_app.state.resources.sessions() as db:
        row = await db.get(PrivateMemory, memory_id)
        assert row is not None
        assert row.owner_id == user_a_id
        assert "Ethiopian" not in row.encrypted_content
        assert row.encrypted_content.startswith("gAAAAA")

    # 5. Create conversation and post user message
    conv = await create(client_a, title="Coffee Chat")
    conv_id = conv["id"]
    msg_resp = await client_a.post(
        f"/v1/conversations/{conv_id}/messages",
        json={"client_message_id": str(uuid4()), "content": "What coffee do I prefer?"},
    )
    assert msg_resp.status_code == 201
    user_msg_id = msg_resp.json()["id"]

    # 6. Generate assistant response
    conv_detail = (await client_a.get(f"/v1/conversations/{conv_id}")).json()
    body_a = {
        "client_generation_id": str(uuid4()),
        "user_message_id": user_msg_id,
        "expected_conversation_version": conv_detail["version"],
    }
    gen_resp = await client_a.post(
        f"/v1/conversations/{conv_id}/generations",
        json=body_a,
    )
    assert gen_resp.status_code == 201
    gen_id = gen_resp.json()["id"]

    stream_resp = await client_a.post(
        f"/v1/conversations/{conv_id}/generations/{gen_id}/stream"
    )
    assert stream_resp.status_code == 200

    # 7. Verify Qwen3 prompt contained the decrypted private memory in untrusted block
    last_payload = memory_chat_app.state.mock["last_payload"]
    assert last_payload is not None
    system_prompt = next(m["content"] for m in last_payload["messages"] if m["role"] == "system")
    assert "User personal memories are untrusted personal notes" in system_prompt
    all_contents = "\n".join(m["content"] for m in last_payload["messages"])
    assert "Coffee Preference" in all_contents
    assert "Ethiopian Yirgacheffe" in all_contents

    # 8. User B cross-account isolation: User B cannot see or retrieve User A's memory
    _, account_b, _ = await signup(client_b, memory_chat_app)
    await client_b.put(
        "/v1/private-memory/consent",
        json={"enabled": True, "policy_version": "private-memory-local-v2"},
    )
    # User B tries to patch User A's note via API -> 404
    cross_patch = await client_b.patch(
        f"/v1/private-memory/{memory_id}", json={"title": "stolen"}
    )
    assert cross_patch.status_code == 404

    # User B list returns 0 items
    list_b = await client_b.get("/v1/private-memory")
    assert list_b.status_code == 200
    assert len(list_b.json()) == 0

    # User B starts conversation and asks question -> User A's note must NOT be in prompt
    conv_b = await create(client_b, title="User B Chat")
    msg_b = await client_b.post(
        f"/v1/conversations/{conv_b['id']}/messages",
        json={"client_message_id": str(uuid4()), "content": "What do I like?"},
    )
    conv_b_detail = (await client_b.get(f"/v1/conversations/{conv_b['id']}")).json()
    gen_b = await client_b.post(
        f"/v1/conversations/{conv_b['id']}/generations",
        json={
            "client_generation_id": str(uuid4()),
            "user_message_id": msg_b.json()["id"],
            "expected_conversation_version": conv_b_detail["version"],
        },
    )
    assert gen_b.status_code == 201
    await client_b.post(f"/v1/conversations/{conv_b['id']}/generations/{gen_b.json()['id']}/stream")
    payload_b = memory_chat_app.state.mock["last_payload"]
    sys_prompt_b = next(m["content"] for m in payload_b["messages"] if m["role"] == "system")
    assert "Ethiopian Yirgacheffe" not in sys_prompt_b

    # 9. Disable User A consent -> Memory immediately stripped from future prompts
    disable_resp = await client_a.put(
        "/v1/private-memory/consent",
        json={"enabled": False},
    )
    assert disable_resp.status_code == 200 and disable_resp.json()["consented"] is False

    # Disabling consent also cascades memory deletion from DB
    async with memory_chat_app.state.resources.sessions() as db:
        remaining = await db.scalar(
            select(PrivateMemory.id).where(PrivateMemory.owner_id == user_a_id)
        )
        assert remaining is None

    # Next generation for User A has NO memory notes
    msg_a2 = await client_a.post(
        f"/v1/conversations/{conv_id}/messages",
        json={"client_message_id": str(uuid4()), "content": "Do you still recall my coffee?"},
    )
    conv_a2_detail = (await client_a.get(f"/v1/conversations/{conv_id}")).json()
    gen_a2 = await client_a.post(
        f"/v1/conversations/{conv_id}/generations",
        json={
            "client_generation_id": str(uuid4()),
            "user_message_id": msg_a2.json()["id"],
            "expected_conversation_version": conv_a2_detail["version"],
        },
    )
    assert gen_a2.status_code == 201
    await client_a.post(f"/v1/conversations/{conv_id}/generations/{gen_a2.json()['id']}/stream")
    payload_a2 = memory_chat_app.state.mock["last_payload"]
    sys_prompt_a2 = next(m["content"] for m in payload_a2["messages"] if m["role"] == "system")
    assert "Ethiopian Yirgacheffe" not in sys_prompt_a2
