"""Transport-neutral contracts. No SDK, sockets, provider URL or model loading."""
import asyncio
from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Annotated, Literal, Protocol, runtime_checkable
from uuid import UUID

from pydantic import Field, model_validator
from shanaya_api.persona.config import ImmutableModel


class ChatMessage(ImmutableModel):
    role: Literal['system', 'user', 'assistant']
    content: str = Field(min_length=1, repr=False)


class GenerationSettings(ImmutableModel):
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.8, gt=0, le=1)
    max_output_tokens: int = Field(default=512, ge=1, le=32768)
    seed: int | None = Field(default=None, ge=0)


class Timeouts(ImmutableModel):
    connect_seconds: float = Field(default=3, gt=0, le=60)
    first_token_seconds: float = Field(default=20, gt=0, le=300)
    read_seconds: float = Field(default=30, gt=0, le=300)
    total_seconds: float = Field(default=60, gt=0, le=600)

    @model_validator(mode='after')
    def bounded_by_total(self):
        if max(self.connect_seconds, self.first_token_seconds, self.read_seconds) > self.total_seconds:
            raise ValueError('Individual deadlines cannot exceed the overall deadline')
        return self


class ModelCapabilities(ImmutableModel):
    model_key: str = Field(min_length=1, max_length=150)
    trained_context_tokens: int = Field(ge=256)
    loaded_context_tokens: int = Field(ge=256)
    streaming: bool = False
    exact_token_count: bool = False
    supported_parameters: tuple[Literal['temperature', 'top_p', 'max_output_tokens', 'seed'], ...]

    @model_validator(mode='after')
    def loaded_limit(self):
        if self.loaded_context_tokens > self.trained_context_tokens:
            raise ValueError('Loaded context cannot exceed the declared model limit')
        return self

    def validate_settings(self, settings: GenerationSettings):
        required = {'temperature', 'top_p', 'max_output_tokens'}
        if settings.seed is not None:
            required.add('seed')
        if not required <= set(self.supported_parameters):
            raise ValueError('Unsupported generation settings')
        if settings.max_output_tokens >= self.loaded_context_tokens:
            raise ValueError('Output allowance exceeds available context')


class GenerationRequest(ImmutableModel):
    request_id: UUID
    model: ModelCapabilities
    messages: tuple[ChatMessage, ...] = Field(min_length=1, repr=False)
    settings: GenerationSettings = Field(default_factory=GenerationSettings)
    timeouts: Timeouts = Field(default_factory=Timeouts)
    persona_version: str
    prompt_version: str
    policy_version: str

    @model_validator(mode='after')
    def check_settings(self):
        self.model.validate_settings(self.settings)
        if self.messages[0].role != 'system' or any(m.role == 'system' for m in self.messages[1:]):
            raise ValueError('Exactly one leading trusted instruction message is required')
        return self


class Usage(ImmutableModel):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    source: Literal['provider', 'estimated']


class FinishReason(StrEnum):
    STOP = 'stop'
    LENGTH = 'length'
    FILTERED = 'filtered'


class GenerationResult(ImmutableModel):
    request_id: UUID
    text: str = Field(min_length=1, repr=False)
    finish_reason: FinishReason
    usage: Usage | None = None


class ProviderErrorCode(StrEnum):
    DISABLED = 'inference_disabled'
    UNAVAILABLE = 'provider_unavailable'
    TIMEOUT = 'provider_timeout'
    CONTEXT_LIMIT = 'context_limit'
    INVALID_RESPONSE = 'invalid_provider_response'
    UNSUPPORTED = 'unsupported_capability'


class ProviderError(Exception):
    """Only codes cross the boundary; never attach raw provider error bodies."""
    def __init__(self, code: ProviderErrorCode):
        self.code = ProviderErrorCode(code)
        super().__init__(self.code.value)


class Cancellation:
    def __init__(self):
        self._event = asyncio.Event()

    def cancel(self):
        self._event.set()

    async def wait(self):
        await self._event.wait()

    def check(self):
        if self._event.is_set():
            raise asyncio.CancelledError()


class Event(ImmutableModel):
    request_id: UUID
    sequence: int = Field(ge=0)


class TextDelta(Event):
    type: Literal['text_delta'] = 'text_delta'
    text: str = Field(min_length=1, repr=False)


class UsageEvent(Event):
    type: Literal['usage'] = 'usage'
    usage: Usage


class Completed(Event):
    type: Literal['completed'] = 'completed'
    finish_reason: FinishReason


class Failed(Event):
    type: Literal['failed'] = 'failed'
    code: ProviderErrorCode


class Cancelled(Event):
    type: Literal['cancelled'] = 'cancelled'


GenerationEvent = Annotated[TextDelta | UsageEvent | Completed | Failed | Cancelled, Field(discriminator='type')]


@runtime_checkable
class InferenceAdapter(Protocol):
    async def capabilities(self) -> tuple[ModelCapabilities, ...]: ...
    async def generate(self, request: GenerationRequest, cancellation: Cancellation) -> GenerationResult: ...
    def stream(self, request: GenerationRequest, cancellation: Cancellation) -> AsyncIterator[GenerationEvent]: ...
