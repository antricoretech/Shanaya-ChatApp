from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID
from pydantic import Field
from shanaya_api.schemas.foundation import Schema
from shanaya_api.schemas.conversations import MessageOutput, Mode
from shanaya_api.persona.config import ResponseStyle
from shanaya_api.inference.contracts import Usage

GenerationStatus = Literal[
    "pending", "running", "cancelling", "completed", "failed", "cancelled"
]
ErrorCode = Literal[
    "inference_disabled",
    "provider_unavailable",
    "provider_timeout",
    "context_limit",
    "invalid_provider_response",
    "unsupported_capability",
    "safety_blocked",
    "generation_interrupted",
    "conversation_changed",
    "session_expired",
    "user_cancelled",
    "disconnected",
    "server_shutdown",
    "pending_expired",
    "commit_unknown",
]


class InferenceStatus(Schema):
    status: Literal["disabled", "ready", "unavailable", "busy"]
    reason: str | None = None
    model_label: str | None = None
    delivery_policy: Literal["complete_response_gating"] = "complete_response_gating"


class GenerationInput(Schema):
    client_generation_id: UUID
    action_type: Literal["chat_message", "image_request"] | None = None
    user_message_id: UUID
    expected_conversation_version: int = Field(ge=1)
    retry_of_generation_id: UUID | None = None


class GenerationOutput(Schema):
    id: UUID
    conversation_id: UUID
    client_generation_id: UUID
    user_message_id: UUID
    status: GenerationStatus
    context_version: int
    selected_mode: Mode
    effective_style: ResponseStyle | None
    persona_version: str
    prompt_version: str
    policy_version: str
    error_code: ErrorCode | None
    created_at: datetime
    updated_at: datetime
    assistant_message: MessageOutput | None
    finish_reason: str | None
    usage: Usage | None


class GenerationPage(Schema):
    items: list[GenerationOutput]


class PublicEvent(Schema):
    generation_id: UUID
    stream_id: UUID
    sequence: int = Field(ge=0)
    request_id: str


class GenerationStarted(PublicEvent):
    type: Literal["generation_started"] = "generation_started"
    generation: GenerationOutput


class ApprovedTextDelta(PublicEvent):
    type: Literal["text_delta"] = "text_delta"
    text: str = Field(min_length=1)


class GenerationCompleted(PublicEvent):
    type: Literal["generation_completed"] = "generation_completed"
    generation: GenerationOutput


class GenerationFailed(PublicEvent):
    type: Literal["generation_failed"] = "generation_failed"
    code: ErrorCode
    retryable: bool


class GenerationCancelled(PublicEvent):
    type: Literal["generation_cancelled"] = "generation_cancelled"
    reason: ErrorCode


PublicGenerationEvent = Annotated[
    GenerationStarted
    | ApprovedTextDelta
    | GenerationCompleted
    | GenerationFailed
    | GenerationCancelled,
    Field(discriminator="type"),
]
