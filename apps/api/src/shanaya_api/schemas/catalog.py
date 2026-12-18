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


class DiscoverPostOutput(Schema):
    id: str
    title: str
    caption: str
    kind: str
    media_urls: list[str]
    poster_url: str | None = None
    alt_text: str | None = None
    audio_url: str | None = None
    audio_label: str | None = None
    chat_prompt: str | None = None
    likes: int = 0
    liked: bool = False
    saved: bool = False
    status: str = "published"
    publish_at: str | None = None
    sort_order: int = 0
    created_at: str | None = None


class DiscoverFeedPage(Schema):
    items: list[DiscoverPostOutput]
    next_cursor: str | None = None
    total: int = 0


class DiscoverInteractionOutput(Schema):
    id: str
    liked: bool
    saved: bool
    likes: int


class MomentCollectionOutput(Schema):
    id: UUID
    slug: str
    title: str
    description: str
    cover_image_url: str | None = None
    featured: bool = False
    featured_order: int = 0
    sort_order: int = 0
    status: str
    publish_at: datetime | None = None
    photo_count: int = 0
    video_count: int = 0
    total_count: int = 0


class MomentCollectionDetailOutput(Schema):
    collection: MomentCollectionOutput
    items: list[MediaOutput]


class MomentsPageOutput(Schema):
    items: list[MediaOutput]
    total: int = 0
    next_cursor: str | None = None
