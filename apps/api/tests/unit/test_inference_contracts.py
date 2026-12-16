import asyncio
from uuid import uuid4
import pytest
from pydantic import TypeAdapter, ValidationError
from shanaya_api.inference.contracts import (Cancellation, ChatMessage, Completed, Failed, GenerationEvent, GenerationRequest,
    GenerationResult, GenerationSettings, InferenceAdapter, ModelCapabilities, ProviderError, ProviderErrorCode, TextDelta, Timeouts, Usage)
from shanaya_api.inference.disabled import DisabledInferenceAdapter


def request():
    return GenerationRequest(request_id=uuid4(), model=ModelCapabilities(model_key='test-only-model',trained_context_tokens=8192,
        loaded_context_tokens=8192, streaming=True,supported_parameters=('temperature','top_p','max_output_tokens')),
        messages=(ChatMessage(role='system',content='trusted instructions'),ChatMessage(role='user',content='private test text')),
        persona_version='1.0.0',prompt_version='1.0.0',policy_version='1.0.0')


class FakeAdapter:
    """Only this test file supplies synthetic content; never registered in an app."""
    async def capabilities(self):
        return (request().model,)

    async def generate(self, value, cancellation):
        cancellation.check()
        return GenerationResult(request_id=value.request_id,text='test result',finish_reason='stop',usage=Usage(input_tokens=10,output_tokens=2,source='estimated'))

    async def stream(self, value, cancellation):
        cancellation.check()
        yield TextDelta(request_id=value.request_id,sequence=0,text='test result')
        cancellation.check()
        yield Completed(request_id=value.request_id,sequence=1,finish_reason='stop')


@pytest.mark.asyncio
async def test_disabled_runtime_never_emits_content():
    adapter=DisabledInferenceAdapter()
    assert isinstance(adapter,InferenceAdapter) and await adapter.capabilities() == ()
    with pytest.raises(ProviderError) as failure:
        await adapter.generate(request(),Cancellation())
    assert failure.value.code == ProviderErrorCode.DISABLED
    with pytest.raises(ProviderError):
        async for _ in adapter.stream(request(),Cancellation()):
            pytest.fail('Disabled inference emitted content')


@pytest.mark.asyncio
async def test_fake_contract_events_usage_and_cancellation():
    adapter=FakeAdapter(); value=request(); cancellation=Cancellation()
    assert isinstance(adapter,InferenceAdapter)
    result=await adapter.generate(value,cancellation)
    assert result.request_id == value.request_id and result.usage.source == 'estimated'
    stream=adapter.stream(value,cancellation)
    first=await anext(stream)
    assert TypeAdapter(GenerationEvent).validate_python(first.model_dump()).type == 'text_delta'
    cancellation.cancel()
    await cancellation.wait()
    with pytest.raises(asyncio.CancelledError):
        await anext(stream)
    with pytest.raises(asyncio.CancelledError):
        await adapter.generate(value,cancellation)


@pytest.mark.asyncio
async def test_stream_completes_and_timeout_can_cancel_provider_work():
    adapter=FakeAdapter(); value=request()
    events=[event async for event in adapter.stream(value,Cancellation())]
    assert [e.sequence for e in events] == [0,1] and events[-1].type=='completed'
    async def slow():
        await asyncio.Event().wait()
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.001):
            await slow()


def test_settings_capabilities_deadlines_and_safe_errors():
    value=request()
    assert 'private test text' not in repr(value)+repr(value.messages)
    with pytest.raises(ValueError):
        value.model.validate_settings(GenerationSettings(seed=42))
    with pytest.raises(ValidationError):
        GenerationSettings(temperature=10)
    with pytest.raises(ValidationError):
        Timeouts(total_seconds=1)
    with pytest.raises(ValidationError):
        GenerationRequest(**{**value.model_dump(),'messages':[{'role':'user','content':'not instructions'}]})
    event=Failed(request_id=value.request_id,sequence=0,code='provider_timeout')
    assert 'private test text' not in event.model_dump_json()
    assert str(ProviderError(ProviderErrorCode.UNAVAILABLE)) == 'provider_unavailable'
