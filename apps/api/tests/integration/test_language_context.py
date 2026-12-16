"""Real SQL/auth/provider transport; synthetic mock completions, not human fluency tests."""

from uuid import uuid4
import httpx
import pytest
from test_generations import ai_app, ai, prepare
from test_auth import signup
from test_conversations import create
from shanaya_api.persona.service import PersonaEngine
from shanaya_api.persona.config import load_persona

pytestmark = pytest.mark.integration


async def generate(c, path):
    detail = (await c.get(path)).json()
    messages = (await c.get(path + "/messages")).json()["items"]
    response = await c.post(
        path + "/generations",
        json={
            "client_generation_id": str(uuid4()),
            "user_message_id": messages[-1]["id"],
            "expected_conversation_version": detail["version"],
        },
    )
    assert response.status_code == 201, response.text
    result = await c.post(path + "/generations/" + response.json()["id"] + "/stream")
    assert "generation_completed" in result.text
    return (await c.get(path + "/generations/" + response.json()["id"])).json()


@pytest.mark.parametrize('release',['instructions','compact','stabilization','grounded'])
async def test_resolved_preference_is_scoped_and_never_copied_into_trusted_prompt(
    ai, ai_app, release
):
    config=load_persona(release)
    ai_app.state.persona_engine = PersonaEngine(config)
    path, _, _ = await prepare(ai, ai_app)
    private = "Reply in Gujarati using Roman script. private-marker-0051"
    for content in [private, "Okay."]:
        assert (
            await ai.post(
                path + "/messages",
                json={"client_message_id": str(uuid4()), "content": content},
            )
        ).status_code == 201
    result = await generate(ai, path)
    payload = ai_app.state.mock["payload"]
    system = payload["messages"][0]["content"]
    assert result["persona_version"] == config.persona_version and result["prompt_version"] == config.prompt_version
    assert result["policy_version"] == "1.0.0"
    assert "language=gu; script=latin" in system
    assert "private-marker-0051" not in system
    assert sum(m["content"] == "Okay." for m in payload["messages"]) == 1
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=ai_app),
        base_url="http://test",
        headers={"Origin": "http://localhost:3000"},
    ) as other:
        await signup(other, ai_app)
        conversation = await create(other)
        other_path = f"/v1/conversations/{conversation['id']}"
        await other.post(
            other_path + "/messages",
            json={
                "client_message_id": str(uuid4()),
                "content": "Hello, how are you today?",
            },
        )
        await generate(other, other_path)
        system_b = ai_app.state.mock["payload"]["messages"][0]["content"]
        assert (
            "language=en; script=latin" in system_b
            and "private-marker-0051" not in system_b
        )
        assert (await other.get(path + "/messages")).status_code == 404
    assert ai_app.state.resources.engine.pool.checkedout() == 0


@pytest.mark.parametrize('release',['instructions','compact','stabilization','grounded'])
async def test_preference_is_recomputed_after_a_new_user_correction(ai, ai_app, release):
    ai_app.state.persona_engine = PersonaEngine(load_persona(release))
    path, _, _ = await prepare(ai, ai_app)
    for content in ["Reply in Hindi using Roman script.", "Okay."]:
        await ai.post(
            path + "/messages",
            json={"client_message_id": str(uuid4()), "content": content},
        )
    await generate(ai, path)
    assert (
        "language=hi; script=latin"
        in ai_app.state.mock["payload"]["messages"][0]["content"]
    )
    await ai.post(
        path + "/messages",
        json={
            "client_message_id": str(uuid4()),
            "content": "Now reply in Gujarati using Gujarati script.",
        },
    )
    await generate(ai, path)
    assert (
        "language=gu; script=gujarati"
        in ai_app.state.mock["payload"]["messages"][0]["content"]
    )
