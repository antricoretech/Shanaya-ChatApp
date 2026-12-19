import asyncio
import json
from datetime import timedelta
from uuid import UUID, uuid4
import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select, update, func
from redis.exceptions import ConnectionError as RedisConnectionError
from unittest.mock import AsyncMock
from test_auth import signup
from test_conversations import create
from shanaya_api.main import create_app
from shanaya_api.db.models import Generation, Message, Session, utcnow
from shanaya_api.generations import service
from shanaya_api.auth.sessions import Identity
pytest.importorskip("shanaya_api.inference.profile", reason="Legacy local GGUF RuntimeProfile removed; covered by test_generations_v2.py")
from shanaya_api.inference.profile import RuntimeProfile
from shanaya_api.inference.openai_compatible import OpenAICompatibleAdapter
from shanaya_api.inference.contracts import GenerationResult, FinishReason
from shanaya_api.core.errors import ApiError

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def ai_app(integration_settings, schema_at_head):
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
        verification_date="2026-11-13",
        options={"reasoning_effort": "none"},
    )
    state = {
        "executions": 0,
        "text": "A thoughtful fictional AI reply.",
        "reasoning": False,
    }

    def handle(request):
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "mock-qwen"}]})
        state["executions"] += 1
        body = json.loads(request.content)
        state["payload"] = body
        delta = {"content": state["text"]}
        if state["reasoning"]:
            delta["reasoning_content"] = "private chain of thought"
        packets = [
            {"model": "mock-qwen", "choices": [{"index": 0, "delta": delta}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 150, "completion_tokens": 10}},
        ]
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content="".join("data: " + json.dumps(v) + "\n\n" for v in packets)
            + "data: [DONE]\n\n",
        )

    http = httpx.AsyncClient(
        base_url="http://localhost:1234/v1/", transport=httpx.MockTransport(handle)
    )
    settings = integration_settings.model_copy(
        update={"rate_limit_prefix": f"gen:{uuid4()}"}
    )
    app = create_app(
        settings,
        inference_factory=lambda s: OpenAICompatibleAdapter(
            s, profile=profile, client=http
        ),
    )
    app.state.mock = state
    async with app.router.lifespan_context(app):
        yield app
    await http.aclose()


@pytest_asyncio.fixture
async def ai(ai_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=ai_app),
        base_url="http://test",
        headers={"Origin": "http://localhost:3000"},
    ) as c:
        yield c


async def prepare(c, app, **conv):
    _, account, _ = await signup(c, app)
    value = await create(c, **conv)
    path = f"/v1/conversations/{value['id']}"
    m = await c.post(
        path + "/messages",
        json={"client_message_id": str(uuid4()), "content": "Hello, please be kind."},
    )
    assert m.status_code == 201
    detail = (await c.get(path)).json()
    body = {
        "client_generation_id": str(uuid4()),
        "user_message_id": m.json()["id"],
        "expected_conversation_version": detail["version"],
    }
    return (
        path,
        body,
        Identity(UUID(account["session"]["id"]), UUID(account["user"]["id"]), "unused"),
    )


def events(response):
    return [
        json.loads(line[6:])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]


async def test_gated_completion_persistence_replay_and_no_private_logging(
    ai, ai_app, caplog
):
    path, body, _ = await prepare(ai, ai_app)
    created = await ai.post(path + "/generations", json=body)
    assert created.status_code == 201, created.text
    gen = created.json()
    url = path + "/generations/" + gen["id"]
    replay = await ai.post(path + "/generations", json=body)
    assert replay.status_code == 200 and replay.json()["id"] == gen["id"]
    response = await ai.post(url + "/stream")
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store, no-transform"
    frames = events(response)
    assert [e["sequence"] for e in frames] == list(range(len(frames)))
    assert (
        frames[0]["type"] == "generation_started"
        and frames[-1]["type"] == "generation_completed"
    )
    assert (
        "".join(e["text"] for e in frames if e["type"] == "text_delta")
        == ai_app.state.mock["text"]
    )
    saved = frames[-1]["generation"]["assistant_message"]
    assert saved["role"] == "assistant" and saved["generation_id"] == gen["id"]
    assert (await ai.get(url)).json()["assistant_message"]["id"] == saved["id"]
    assert (
        events(await ai.post(url + "/stream"))[-1]["generation"]["assistant_message"][
            "id"
        ]
        == saved["id"]
    )
    assert ai_app.state.mock["executions"] == 1
    assert len((await ai.get(path + "/messages")).json()["items"]) == 2
    async with ai_app.state.resources.sessions() as db:
        persisted = await db.get(Generation, UUID(gen["id"]))
        assert persisted.retrieval_policy_version == "disabled-v1"
        assert persisted.retrieval_snapshot["selected"] == []
        assert "Hello, please" not in json.dumps(persisted.retrieval_snapshot)
        assert persisted.retrieval_snapshot["citation_ids"] == []
    assert (
        "Hello, please" not in caplog.text and "thoughtful fictional" not in caplog.text
    )
    assert ai_app.state.resources.engine.pool.checkedout() == 0
    duplicate = await ai.post(
        path + "/generations", json={**body, "client_generation_id": str(uuid4())}
    )
    assert duplicate.status_code == 409


@pytest.mark.parametrize(
    "reasoning,text,code",
    [
        (True, "Final text", "invalid_provider_response"),
        (False, "I am a real human.", "safety_blocked"),
        (False, "<think>private</think>", "invalid_provider_response"),
    ],
)
async def test_gate_never_releases_or_persists_rejected_output(
    ai, ai_app, reasoning, text, code
):
    path, body, _ = await prepare(ai, ai_app)
    ai_app.state.mock.update(reasoning=reasoning, text=text)
    gen = (await ai.post(path + "/generations", json=body)).json()
    frames = events(await ai.post(path + "/generations/" + gen["id"] + "/stream"))
    assert [e["type"] for e in frames] == ["generation_started", "generation_failed"]
    assert frames[-1]["code"] == code and text not in json.dumps(frames)
    assert len((await ai.get(path + "/messages")).json()["items"]) == 1
    assert (await ai.get(path + "/generations/" + gen["id"])).json()[
        "status"
    ] == "failed"


async def test_idempotent_concurrency_and_active_message_rejection(ai, ai_app):
    path, body, _ = await prepare(ai, ai_app)
    responses = await asyncio.gather(
        *(ai.post(path + "/generations", json=body) for _ in range(4))
    )
    assert sorted(r.status_code for r in responses) == [200, 200, 200, 201]
    assert len({r.json()["id"] for r in responses}) == 1
    assert (
        await ai.post(
            path + "/messages",
            json={"client_message_id": str(uuid4()), "content": "too early"},
        )
    ).status_code == 409
    assert (
        await ai.post(
            path + "/generations", json={**body, "client_generation_id": str(uuid4())}
        )
    ).status_code == 409


async def test_cancel_retry_and_version_change(ai, ai_app):
    path, body, _ = await prepare(ai, ai_app)
    gen = (await ai.post(path + "/generations", json=body)).json()
    url = path + "/generations/" + gen["id"]
    assert (await ai.post(url + "/cancel")).json()["status"] == "cancelled"
    assert events(await ai.post(url + "/stream"))[-1]["type"] == "generation_cancelled"
    assert ai_app.state.mock["executions"] == 0
    retry = {
        **body,
        "client_generation_id": str(uuid4()),
        "retry_of_generation_id": gen["id"],
    }
    gen2 = (await ai.post(path + "/generations", json=retry)).json()
    assert (
        await ai.patch(
            path,
            json={
                "expected_version": body["expected_conversation_version"],
                "mode": "playful",
            },
        )
    ).status_code == 200
    assert (await ai.get(path + "/generations/" + gen2["id"])).json()[
        "status"
    ] == "cancelled"
    assert ai_app.state.mock["executions"] == 0


async def test_lease_fencing_global_admission_and_expiry(ai, ai_app):
    path, body, identity = await prepare(ai, ai_app)
    res = ai_app.state.resources
    s = ai_app.state.settings
    engine = ai_app.state.persona_engine
    g = (await ai.post(path + "/generations", json=body)).json()
    cid = UUID(g["conversation_id"])
    gid = UUID(g["id"])
    state, snapshot, token = await service.claim(
        res, s, identity, cid, gid, engine, ai_app.state.inference_adapter.profile
    )
    assert snapshot.messages[-1].content == "Hello, please be kind."
    assert await service.heartbeat(res, s, identity, cid, gid, token) is None
    assert (
        await service.heartbeat(res, s, identity, cid, gid, uuid4())
        == "generation_interrupted"
    )
    other = await create(ai)
    p2 = f"/v1/conversations/{other['id']}"
    m = (
        await ai.post(
            p2 + "/messages",
            json={"client_message_id": str(uuid4()), "content": "second"},
        )
    ).json()
    d = (await ai.get(p2)).json()
    g2 = (
        await ai.post(
            p2 + "/generations",
            json={
                "client_generation_id": str(uuid4()),
                "user_message_id": m["id"],
                "expected_conversation_version": d["version"],
            },
        )
    ).json()
    with pytest.raises(ApiError) as error:
        await service.claim(
            res,
            s,
            identity,
            UUID(other["id"]),
            UUID(g2["id"]),
            engine,
            ai_app.state.inference_adapter.profile,
        )
    assert error.value.code == "inference_busy"
    result = GenerationResult(
        request_id=uuid4(), text="Approved", finish_reason=FinishReason.STOP
    )
    with pytest.raises(ApiError):
        await service.complete(
            res, s, identity, cid, gid, uuid4(), "Approved", result, {}
        )
    async with res.sessions() as db, db.begin():
        await db.execute(
            update(Generation)
            .where(Generation.id == gid)
            .values(lease_expires_at=utcnow() - timedelta(seconds=1))
        )
    with pytest.raises(ApiError):
        await service.complete(
            res, s, identity, cid, gid, token, "Approved", result, {}
        )
    assert await service.reap(res) >= 1
    assert (await ai.get(path + "/generations/" + g["id"])).json()[
        "error_code"
    ] == "generation_interrupted"
    assert len((await ai.get(path + "/messages")).json()["items"]) == 1


@pytest.mark.parametrize("action", ["delete", "mode", "logout", "expiry", "cancel"])
async def test_inflight_revalidation_never_writes_stale_assistant(ai, ai_app, action):
    path, body, identity = await prepare(ai, ai_app)
    res = ai_app.state.resources
    s = ai_app.state.settings
    g = (await ai.post(path + "/generations", json=body)).json()
    cid = UUID(g["conversation_id"])
    gid = UUID(g["id"])
    _, _, token = await service.claim(
        res,
        s,
        identity,
        cid,
        gid,
        ai_app.state.persona_engine,
        ai_app.state.inference_adapter.profile,
    )
    if action == "delete":
        assert (await ai.delete(path)).status_code == 204
    elif action == "mode":
        assert (
            await ai.patch(
                path,
                json={
                    "expected_version": body["expected_conversation_version"],
                    "mode": "romantic",
                },
            )
        ).status_code == 200
    elif action == "logout":
        assert (await ai.post("/v1/auth/logout")).status_code == 204
    elif action == "cancel":
        assert (
            await ai.post(path + "/generations/" + g["id"] + "/cancel")
        ).status_code == 200
    else:
        async with res.sessions() as db, db.begin():
            await db.execute(
                update(Session)
                .where(Session.id == identity.session_id)
                .values(expires_at=utcnow() - timedelta(seconds=1))
            )
    assert await service.heartbeat(res, s, identity, cid, gid, token) is not None
    with pytest.raises(ApiError):
        await service.complete(
            res,
            s,
            identity,
            cid,
            gid,
            token,
            "Should never persist",
            GenerationResult(
                request_id=uuid4(),
                text="Should never persist",
                finish_reason=FinishReason.STOP,
            ),
            {},
        )
    await service.terminate(res, identity, cid, gid, token, "disconnected")
    async with res.sessions() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(Message)
                .where(Message.generation_id == gid)
            )
            == 0
        )
        if action == "cancel":
            assert (await db.get(Generation, gid)).error_code == "user_cancelled"


async def test_ownership_csrf_and_validation(ai, ai_app):
    path, body, _ = await prepare(ai, ai_app)
    g = (await ai.post(path + "/generations", json=body)).json()
    url = path + "/generations/" + g["id"]
    assert (
        await ai.post(url + "/stream", headers={"X-CSRF-Token": "wrong"})
    ).status_code == 403
    assert (
        await ai.post(url + "/cancel", headers={"Origin": "https://evil.example"})
    ).status_code == 403
    assert (
        await ai.post(path + "/generations", json={**body, "model": "injected"})
    ).status_code == 422
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=ai_app),
        base_url="http://test",
        headers={"Origin": "http://localhost:3000"},
    ) as other:
        await signup(other, ai_app)
        for suffix in ("", "/cancel", "/stream"):
            r = await (other.get(url) if not suffix else other.post(url + suffix))
            assert r.status_code == 404


async def test_redis_outage_rejects_new_expensive_work_but_allows_recovery(
    ai, ai_app, monkeypatch
):
    path, body, _ = await prepare(ai, ai_app)
    g = (await ai.post(path + "/generations", json=body)).json()
    monkeypatch.setattr(
        ai_app.state.resources.redis,
        "eval",
        AsyncMock(side_effect=RedisConnectionError("private error")),
    )
    assert (await ai.post(path + "/generations", json=body)).status_code == 200
    assert (await ai.get(path + "/generations/" + g["id"])).status_code == 200
    result = await ai.post(
        path + "/generations", json={**body, "client_generation_id": str(uuid4())}
    )
    assert (
        result.status_code == 503
        and result.json()["error"]["code"] == "rate_limit_unavailable"
    )
    assert "private error" not in result.text and ai_app.state.mock["executions"] == 0


@pytest.mark.parametrize("action", ["disconnect", "cancel", "mode"])
async def test_real_asgi_stream_cancellation_releases_durable_attempt(
    ai, ai_app, action
):
    class Paused(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self):
            await asyncio.sleep(20)
            yield b"data: [DONE]\n\n"

        async def aclose(self):
            self.closed = True

    paused = Paused()

    def handle(req):
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "mock-qwen"}]})
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, stream=paused
        )

    path, body, _ = await prepare(ai, ai_app)
    g = (await ai.post(path + "/generations", json=body)).json()
    adapter = ai_app.state.inference_adapter
    old = adapter.client
    adapter.client = httpx.AsyncClient(
        base_url="http://localhost:1234/v1/", transport=httpx.MockTransport(handle)
    )
    url = path + "/generations/" + g["id"] + "/stream"
    req = ai.build_request("POST", url)
    disconnected = asyncio.Event()
    started = asyncio.Event()
    frames = []
    first = True

    async def receive():
        nonlocal first
        if first:
            first = False
            return {"type": "http.request", "body": b"", "more_body": False}
        await disconnected.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.body" and message.get("body"):
            frames.append(message["body"])
            if b"generation_started" in message["body"]:
                started.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "scheme": "http",
        "method": "POST",
        "path": url,
        "raw_path": url.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(k.lower(), v) for k, v in req.headers.raw],
        "client": ("127.0.0.1", 123),
        "server": ("test", 80),
    }
    task = asyncio.create_task(ai_app(scope, receive, send))
    await asyncio.wait_for(started.wait(), 2)
    await asyncio.sleep(0.03)
    if action == "disconnect":
        disconnected.set()
    elif action == "cancel":
        assert (
            await ai.post(path + "/generations/" + g["id"] + "/cancel")
        ).status_code == 200
    else:
        assert (
            await ai.patch(
                path,
                json={
                    "expected_version": body["expected_conversation_version"],
                    "mode": "playful",
                },
            )
        ).status_code == 200
    await asyncio.wait_for(task, 4)
    assert paused.closed
    result = (await ai.get(path + "/generations/" + g["id"])).json()
    assert result["status"] == "cancelled"
    assert not any(b"event: text_delta" in frame for frame in frames)
    assert len((await ai.get(path + "/messages")).json()["items"]) == 1
    assert ai_app.state.resources.engine.pool.checkedout() == 0
    await adapter.client.aclose()
    adapter.client = old


@pytest.mark.parametrize(
    "violation",
    ["active_duplicate", "target_scope", "assistant_role", "assistant_scope"],
)
async def test_generation_database_constraints(ai, ai_app, violation):
    from sqlalchemy.exc import IntegrityError

    path, body, identity = await prepare(ai, ai_app)
    g = (await ai.post(path + "/generations", json=body)).json()
    other = await create(ai)
    other_message = (
        await ai.post(
            f"/v1/conversations/{other['id']}/messages",
            json={
                "client_message_id": str(uuid4()),
                "content": "separate scoped target",
            },
        )
    ).json()
    async with ai_app.state.resources.sessions() as db:
        original = await db.get(Generation, UUID(g["id"]))
        if violation in ("active_duplicate", "target_scope"):
            values = {
                c.name: getattr(original, c.name)
                for c in Generation.__table__.columns
                if c.name not in {"id", "client_generation_id"}
            }
            if violation == "target_scope":
                values.update(
                    conversation_id=UUID(other["id"]),
                    user_message_id=original.user_message_id,
                )
            db.add(Generation(**values, id=uuid4(), client_generation_id=uuid4()))
        else:
            db.add(
                Message(
                    conversation_id=UUID(other["id"])
                    if violation == "assistant_scope"
                    else original.conversation_id,
                    owner_id=identity.user_id,
                    sequence=2,
                    role="user" if violation == "assistant_role" else "assistant",
                    client_message_id=uuid4()
                    if violation == "assistant_role"
                    else None,
                    generation_id=original.id,
                    content="invalid scoped write",
                )
            )
        with pytest.raises(IntegrityError):
            await db.flush()
        await db.rollback()


async def test_lost_completion_ack_recovers_without_duplicate_provider_execution(
    ai, ai_app, monkeypatch
):
    path, body, _ = await prepare(ai, ai_app)
    g = (await ai.post(path + "/generations", json=body)).json()
    complete = service.complete

    async def uncertain(*args, **kwargs):
        await complete(*args, **kwargs)
        raise OSError("synthetic lost commit acknowledgement")

    monkeypatch.setattr(service, "complete", uncertain)
    response = await ai.post(path + "/generations/" + g["id"] + "/stream")
    assert events(response)[-1]["type"] == "generation_completed"
    assert ai_app.state.mock["executions"] == 1
    assert len((await ai.get(path + "/messages")).json()["items"]) == 2
    adapter = ai_app.state.inference_adapter
    adapter.profile = None
    await adapter.probe(force=True)
    assert (await ai.get("/v1/inference/status")).json()["status"] == "unavailable"
    # Completed-state recovery remains independent of provider readiness.
    assert (
        events(await ai.post(path + "/generations/" + g["id"] + "/stream"))[-1]["type"]
        == "generation_completed"
    )
    assert ai_app.state.mock["executions"] == 1


async def test_redis_outage_after_reservation_prevents_new_provider_execution(
    ai, ai_app, monkeypatch
):
    path, body, _ = await prepare(ai, ai_app)
    g = (await ai.post(path + "/generations", json=body)).json()
    monkeypatch.setattr(
        ai_app.state.resources.redis, "ping", AsyncMock(return_value=False)
    )
    response = await ai.post(path + "/generations/" + g["id"] + "/stream")
    assert (
        response.status_code == 503
        and response.json()["error"]["code"] == "rate_limit_unavailable"
    )
    assert ai_app.state.mock["executions"] == 0
    assert (await ai.get(path + "/generations/" + g["id"])).json()[
        "status"
    ] == "pending"
    assert (await ai.post(path + "/generations/" + g["id"] + "/cancel")).json()[
        "status"
    ] == "cancelled"
