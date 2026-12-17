from datetime import datetime
from uuid import UUID
from pydantic import ConfigDict, Field
from shanaya_api.schemas.foundation import Schema


class MediaOutput(Schema):
    id: UUID
    title: str
    kind: str
    collection: str
    required_plan: str
    credit_price: int = 0
    category: str
    description: str
    duration: str | None
    image_url: str
    is_favorite: bool = False
    is_unlocked: bool = False
    synthetic: bool


class ReleaseOutput(Schema):
    id: UUID
    title: str
    kind: str
    category: str
    release_at: datetime
    required_plan: str
    description: str
    image_url: str | None
    reminded: bool = False
    synthetic: bool


class ReleasePage(Schema):
    items: list[ReleaseOutput]


class InterestOutput(Schema):
    categories: list[str]


class InterestInput(Schema):
    categories: list[str] = Field(max_length=20)


class ReminderOutput(Schema):
    id: UUID
    release_id: UUID
    release_title: str
    due_at: datetime
    status: str


class RecentConversationOutput(Schema):
    id: UUID
    title: str
    updated_at: datetime


class HomeOutput(Schema):
    recent_conversations: list[RecentConversationOutput]
    upcoming_releases: list[ReleaseOutput]
    featured_media: list[MediaOutput]


class GeneratedChatPhotoOutput(Schema):
    conversation_id: UUID
    conversation_title: str
    filename: str
    image_url: str
    created_at: datetime
