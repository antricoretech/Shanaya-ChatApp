import asyncio
import json
from uuid import uuid4
import httpx
import pytest
from shanaya_api.core.settings import Settings
from shanaya_api.inference.contracts import (
    Cancellation,
    ChatMessage,
    GenerationRequest,
    GenerationSettings,
    ModelCapabilities,
    ProviderError,
    Timeouts,
)
from shanaya_api.inference.openai_compatible import OpenAICompatibleAdapter
from shanaya_api.inference.sse import SSEDecoder
from shanaya_api.persona.config import ImmutableModel


class _TestProfileOptions(ImmutableModel):
    reasoning_effort: str | None = "none"
    enable_thinking: bool | None = None


class _TestProfile(ImmutableModel):
    model_key: str
    repository: str
    revision: str
    artifact: str
    sha256: str
    license: str
    quantization: str
    runtime_version: str
    context_tokens: int = 8192
    output_tokens: int = 512
    trained_context_tokens: int = 32768
    native_metadata: bool = False
    parameters: GenerationSettings = GenerationSettings()
    options: _TestProfileOptions = _TestProfileOptions()
    artifact_path: str | None = None
    artifact_mtime_ns: int | None = None


def profile():
    return _TestProfile(
        model_key="test-qwen",
        repository="cloud-openai-compatible",
        revision="cloud-api",
        artifact="test-qwen",
        sha256="cloud-api",
        license="apache-2.0",
        quantization="cloud",
        runtime_version="synthetic",
        native_metadata=False,
    )


def frames(text="A warm fictional AI reply.", **delta):
    packets = [
        {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
        {"choices": [{"index": 0, "delta": {"content": text, **delta}}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 12}},
    ]
    return (
        "".join("data: " + json.dumps(p) + "\n\n" for p in packets) + "data: [DONE]\n\n"
    )


async def adapter_for(body=None, stream=None, **settings):
    seen = []

    def handle(request):
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "test-qwen"}]})
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            content=body if body is not None else frames(),
            stream=stream,
            headers={"content-type": "text/event-stream"},
        )

    client = httpx.AsyncClient(
        base_url="http://localhost:1234/v1/", transport=httpx.MockTransport(handle)
    )
    adapter = OpenAICompatibleAdapter(
        Settings(
            _env_file=None,
            environment="test",
            db_user="test",
            db_name="test",
            db_password="synthetic-password",
            redis_password="synthetic-password",
            **settings,
        ),
        profile=profile(),
        client=client,
    )
    request = GenerationRequest(
        request_id=uuid4(),
        model=ModelCapabilities(
            model_key="test-qwen",
            trained_context_tokens=32768,
            loaded_context_tokens=8192,
            streaming=True,
            supported_parameters=("temperature", "top_p", "max_output_tokens", "seed"),
        ),
        messages=(
            ChatMessage(role="system", content="Trusted test instruction"),
            ChatMessage(role="user", content="Hello"),
        ),
        persona_version="v1",
        prompt_version="v1",
        policy_version="v1",
    )
    return adapter, request, seen, client


async def test_serialization_and_usage():
    a, r, seen, c = await adapter_for()
    async with c:
        result = await a.generate(r, Cancellation())
        assert (
            result.text == "A warm fictional AI reply."
            and result.usage.output_tokens == 12
        )
        assert seen[0]["reasoning_effort"] == "none" and seen[0]["stream"] is True
        assert "tools" not in seen[0] and seen[0]["messages"][0]["role"] == "system"
        assert await a.count_tokens(r.messages) is None


@pytest.mark.parametrize(
    "delta",
    [
        {"reasoning_content": "private"},
        {"reasoning": "private"},
        {"tool_calls": [{"id": "x"}]},
        {"function_call": {"name": "x"}},
        {"role": "system"},
        {"analysis": "private"},
        {"refusal": "refused"},
    ],
)
async def test_reject_reasoning_and_tools(delta):
    a, r, _, c = await adapter_for(frames(**delta))
    with pytest.raises(ProviderError, match="invalid_provider_response"):
        await a.generate(r, Cancellation())


@pytest.mark.parametrize(
    "body",
    [
        frames("<think>private</think>"),
        frames("<|im_end|>"),
        frames()[:-14],
        "data: {bad}\n\n",
        frames() + "data: {}\n\n",
    ],
)
async def test_reject_malformed_and_control_output(body):
    a, r, _, c = await adapter_for(body)
    with pytest.raises(ProviderError):
        await a.generate(r, Cancellation())


async def test_output_bound():
    a, r, _, c = await adapter_for(frames("x" * 8001))
    with pytest.raises(ProviderError, match="context_limit"):
        await a.generate(r, Cancellation())


class Hanging(httpx.AsyncByteStream):
    closed = False

    async def __aiter__(self):
        await asyncio.sleep(20)
        yield b"data: [DONE]\n\n"

    async def aclose(self):
        self.closed = True


async def test_direct_cancellation_closes_http_stream():
    stream = Hanging()
    a, r, _, c = await adapter_for(stream=stream)
    cancel = Cancellation()
    async with c:
        task = asyncio.create_task(a.generate(r, cancel))
        await asyncio.sleep(0.03)
        cancel.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        assert stream.closed


async def test_total_timeout_is_sanitized():
    a, r, _, c = await adapter_for(stream=Hanging())
    r = r.model_copy(
        update={
            "timeouts": Timeouts(
                connect_seconds=0.02,
                first_token_seconds=0.03,
                read_seconds=0.03,
                total_seconds=0.05,
            )
        }
    )
    with pytest.raises(ProviderError, match="provider_timeout"):
        await a.generate(r, Cancellation())


async def test_unavailable_and_unverified_profile():
    a, r, _, c = await adapter_for()
    async with c:
        a.profile = None
        assert (await a.probe(force=True))["reason"] == "unverified_profile"
        with pytest.raises(ProviderError, match="provider_unavailable"):
            await a.generate(r, Cancellation())


def test_sse_fragmented_utf8_and_crlf():
    parser = SSEDecoder()
    events = []
    for byte in "event: text_delta\r\ndata: હિન્દી 💜\r\n\r\n".encode():
        events += parser.feed(bytes([byte]))
    parser.finish()
    assert events == [("text_delta", "હિન્દી 💜")]


def test_sse_limits_and_incomplete():
    with pytest.raises(ValueError):
        SSEDecoder().feed(b"x" * 70000)
    p = SSEDecoder()
    p.feed(b"data: incomplete")
    with pytest.raises(ValueError):
        p.finish()


@pytest.mark.parametrize(
    "packet",
    [
        [],
        None,
        "raw provider secret",
        {"choices": [None]},
        {"choices": [{"delta": None}]},
    ],
)
async def test_non_object_packets_are_sanitized(packet):
    a, r, _, c = await adapter_for("data: " + json.dumps(packet) + "\n\n")
    with pytest.raises(ProviderError, match="invalid_provider_response"):
        await a.generate(r, Cancellation())


async def test_first_token_deadline_covers_silent_stream():
    a, r, _, c = await adapter_for(stream=Hanging())
    r = r.model_copy(
        update={
            "timeouts": Timeouts(
                connect_seconds=0.02,
                first_token_seconds=0.04,
                read_seconds=0.2,
                total_seconds=0.3,
            )
        }
    )
    with pytest.raises(ProviderError, match="provider_timeout"):
        await a.generate(r, Cancellation())



def test_sse_accepts_coalesced_events_while_bounding_each_event():
    parser = SSEDecoder()
    event = 'data: ' + 'x' * 100 + '\n\n'
    result = parser.feed((event * 1000).encode())
    parser.finish()
    assert len(result) == 1000
    assert result[0] == ('', 'x' * 100)


async def test_diagnostic_category_never_contains_reasoning_or_provider_error_text():
    a,r,_,client=await adapter_for(frames(reasoning_content='synthetic-private-reasoning'))
    try:
        with pytest.raises(ProviderError) as caught:await a.generate(r,Cancellation())
        assert str(caught.value)=='invalid_provider_response'
        assert caught.value.diagnostic=='reasoning_or_tool_channel'
        assert 'synthetic-private' not in repr(caught.value)
    finally:await client.aclose()
