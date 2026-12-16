from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID
from pydantic import ConfigDict, Field, field_validator
from shanaya_api.schemas.foundation import Schema


class Mode(StrEnum):
    AUTO = "auto"
    ROMANTIC = "romantic"
    PLAYFUL = "playful"
    DEEP_CONNECTION = "deep_connection"
    SENSUAL_ROMANCE = "sensual_romance"
    ADULT_INTIMACY = "adult_intimacy"


class ConversationInput(Schema):
    client_request_id: UUID
    title: str = Field(default="New conversation", min_length=1, max_length=120)
    mode: Mode = Mode.AUTO


class ConversationUpdate(Schema):
    expected_version: int = Field(ge=1)
    mode: Mode | None = None
    archived: bool | None = None


class ConversationOutput(Schema):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    id: UUID
    client_request_id: UUID
    title: str
    mode: Mode
    version: int
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class ConversationPage(Schema):
    items: list[ConversationOutput]
    next_cursor: str | None


class MessageInput(Schema):
    client_message_id: UUID
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def bounded_text(cls, value):
        if not value.strip() or len(value.encode()) > 32768:
            raise ValueError("Message must contain bounded non-empty text")
        return value


class MessageOutput(Schema):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    id: UUID
    conversation_id: UUID
    client_message_id: UUID | None
    generation_id: UUID | None = None
    sequence: int
    role: str
    content: str
    reaction: str | None = None
    created_at: datetime


class MessageReactionInput(Schema):
    reaction: Literal["❤️", "✨", "🔥"] | None = None


class MessagePage(Schema):
    items: list[MessageOutput]
    next_before_sequence: int | None
