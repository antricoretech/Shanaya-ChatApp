from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from shanaya_api.schemas.foundation import Schema

MemoryCategory = Literal["preference", "fact", "boundary", "goal", "other"]


class MemoryCreate(Schema):
    title: str = Field(min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=500)
    category: MemoryCategory = "other"

    @field_validator("title", "content")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Memory text cannot be blank")
        return value.strip()


class MemoryUpdate(Schema):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    content: str | None = Field(default=None, min_length=1, max_length=500)
    category: MemoryCategory | None = None

    @field_validator("title", "content")
    @classmethod
    def nonblank_update(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Memory text cannot be blank")
        return value.strip() if value is not None else value

    @model_validator(mode="after")
    def at_least_one_field(self):
        if self.title is None and self.content is None and self.category is None:
            raise ValueError("Provide at least one memory field to update")
        return self


class MemoryOutput(Schema):
    id: UUID
    title: str
    content: str
    category: MemoryCategory
    origin: Literal["user_authored", "auto_extracted"]
    memory_type: Literal["long_term", "short_term"] = "long_term"
    importance: float = 0.7
    event_at: datetime | None = None
    expires_at: datetime | None = None
    source_conversation_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class MemoryConsentInput(Schema):
    enabled: bool
    policy_version: str | None = Field(default=None, max_length=40)


class MemorySemanticConsentInput(Schema):
    enabled: bool
    policy_version: str | None = Field(default=None, max_length=40)


class MemoryAutoToggleInput(Schema):
    enabled: bool


class MemoryStatusOutput(Schema):
    available: bool
    consented: bool
    policy_version: str
    retrieval_active: Literal[False] = False
    stored_count: int = 0
    semantic_available: bool = False
    semantic_consented: bool = False
    semantic_policy_version: str
    automatic_memory_enabled: bool = True


class MemorySearchInput(Schema):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=3, ge=1, le=5)

    @field_validator("query")
    @classmethod
    def nonblank_query(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Search text cannot be blank")
        return value.strip()


class MemorySearchResult(Schema):
    memory: MemoryOutput
    similarity: float = Field(ge=-1, le=1)
