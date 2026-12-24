"""Schemas for Shanaya Admin Panel V1."""
from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class AdminRole(str, Enum):
    SUPER_ADMIN = "super_admin"
    CONTENT_EDITOR = "content_editor"
    SUPPORT_OPERATOR = "support_operator"
    AUDITOR = "auditor"


class AdminStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    PENDING_MFA = "pending_mfa"


class AdminLoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=4, max_length=128)


class AdminLoginChallengeOutput(BaseModel):
    challenge_token: str
    mfa_required: bool
    email: str


class AdminMfaVerifyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_token: str = Field(min_length=16, max_length=128)
    code: str = Field(min_length=6, max_length=32)


class AdminUserOutput(BaseModel):
    id: UUID
    email: str
    display_name: str
    role: str
    status: str
    mfa_enabled: bool
    last_login_at: datetime | None = None
    created_at: datetime


class AdminSessionOutput(BaseModel):
    admin: AdminUserOutput
    csrf_token: str


class AdminServiceHealth(BaseModel):
    name: str
    status: Literal["healthy", "degraded", "unavailable", "disabled", "not_configured"]
    details: str
    latency_ms: float | None = None


class AdminDashboardOutput(BaseModel):
    users_total: int
    users_active: int
    users_pending: int
    users_deactivated: int
    memberships: dict[str, int]
    moments_total: int
    moments_published: int
    moments_archived: int
    releases_total: int
    releases_scheduled: int
    releases_published: int
    knowledge_total_sources: int
    knowledge_variants: int
    knowledge_drafts: int
    knowledge_published: int
    jobs_pending_reminders: int
    jobs_failed_reminders: int
    services: list[AdminServiceHealth]
    recent_activity: list[dict[str, Any]]
    signups_today: int = 0
    signups_7d: int = 0
    active_users_24h: int = 0
    messages_today: int = 0
    generations_today: int = 0
    revenue_total_minor: int = 0
    revenue_7d_minor: int = 0
    payments_succeeded: int = 0
    payments_failed: int = 0
    high_risk_users: int = 0
    frozen_bonus_users: int = 0
    discover_posts_published: int = 0
    wau_7d: int = 0
    mau_30d: int = 0
    email_verification_rate: float = 0.0
    revenue_today_minor: int = 0
    revenue_30d_minor: int = 0
    credits_in_circulation: int = 0
    credits_burned_7d: int = 0
    moments_unlocks_total: int = 0
    moments_favorites_total: int = 0
    generations_completed_24h: int = 0
    generations_failed_24h: int = 0
    emails_pending: int = 0
    failed_admin_logins_24h: int = 0
    rate_limit_events_24h: int = 0
    window: str = "7d"
    user_messages_today: int = 0
    payment_mode: str = "Cashfree"
    alerts: list[dict[str, Any]] = []
    ai_summary: dict[str, Any] = {}
    email_auth_summary: dict[str, Any] = {}
    trends: list[dict[str, Any]] = []
    live_feeds: dict[str, list[dict[str, Any]]] = {}
    online_now: int = 0
    active_streams: int = 0
    vip_subscribers: int = 0
    credits_sold_total: int = 0
    infra_health: dict[str, Any] = {}
    api_monitor: dict[str, Any] = {}
    image_summary: dict[str, Any] = {}
    ai_conversation_health: dict[str, Any] = {}


class ConsumerUserSummary(BaseModel):
    id: UUID
    email: str
    display_name: str
    status: str
    email_verified_at: datetime | None = None
    membership_tier: str
    created_at: datetime
    updated_at: datetime
    risk_score: int = 0
    bonus_frozen: bool = False
    credit_balance: int = 0
    last_seen_at: datetime | None = None


class ConsumerUserDetail(ConsumerUserSummary):
    conversation_count: int
    favorite_count: int
    unlocked_media_count: int
    deletion_requested_at: datetime | None = None
    language_preference: str = "auto"
    default_conversation_mode: str = "auto"
    release_notifications: bool = False
    adult_intimacy_opt_in: bool = False
    canonical_email: str | None = None
    signup_ip_hash: str | None = None
    signup_device_hash: str | None = None
    abuse_notes: str | None = None
    message_count: int = 0
    generation_count: int = 0
    free_messages_used: int = 0
    active_session_count: int = 0
    linked_accounts: list[dict[str, Any]] = Field(default_factory=list)
    recent_security_events: list[dict[str, Any]] = Field(default_factory=list)
    recent_credit_ledger: list[dict[str, Any]] = Field(default_factory=list)


class AdminUserActionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=3, max_length=500)


class AdminUserCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    membership_tier: Literal["free", "premium", "premium_plus"] = "free"
    status: Literal["active", "pending_verification", "deactivated"] = "active"


class AdminUserUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr | None = None
    display_name: str | None = Field(default=None, min_length=1, max_length=30)
    membership_tier: Literal["free", "premium", "premium_plus"] | None = None
    status: Literal["active", "pending_verification", "deactivated"] | None = None
    language_preference: str | None = Field(default=None, max_length=32)
    default_conversation_mode: Literal["auto", "romantic", "playful", "deep_connection", "sensual_romance", "adult_intimacy"] | None = None
    release_notifications: bool | None = None
    adult_intimacy_opt_in: bool | None = None


class AdminUserResetPasswordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    new_password: str = Field(min_length=8, max_length=128)
    reason: str = Field(default="Admin password reset", min_length=3, max_length=500)


class AdminPlanUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    price_inr: int = Field(ge=0, le=100000)
    photos: int = Field(ge=0, le=1000)
    videos: int = Field(ge=0, le=1000)


class AdminMediaCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    collection: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=60)
    required_plan: Literal["Free", "Premium", "Premium Plus"] = "Free"
    description: str = Field(min_length=1, max_length=500)
    color_start: str = Field(default="#744d63", pattern=r"^#[0-9a-fA-F]{6}$")
    color_end: str = Field(default="#dd9f9c", pattern=r"^#[0-9a-fA-F]{6}$")


class AdminReleaseCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    kind: str = Field(min_length=1, max_length=60)
    category: str = Field(min_length=1, max_length=60)
    release_at: datetime
    required_plan: Literal["Free", "Premium", "Premium Plus"] = "Free"
    description: str = Field(min_length=1, max_length=500)
    color_start: str = Field(default="#6d4860", pattern=r"^#[0-9a-fA-F]{6}$")
    color_end: str = Field(default="#dd9f9c", pattern=r"^#[0-9a-fA-F]{6}$")


class AdminKnowledgeItem(BaseModel):
    content_id: str
    title: str
    category: str
    language: str
    script: str
    version: str
    approval_state: str
    approved: bool
    copyright_status: str
    content_snippet: str
    source_type: Literal["pilot_canonical", "linked_script_variant", "batch2_draft"]
    word_count: int


class AdminKnowledgeRightsReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rights_status: Literal["approved", "rejected", "pending_legal"]
    reason: str = Field(min_length=3, max_length=500)


class AdminKnowledgeApproveInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notes: str = Field(default="Editorial approval verified", min_length=3, max_length=500)


class AdminAuditLogOutput(BaseModel):
    id: UUID
    admin_user_id: UUID | None = None
    admin_email: str
    role: str
    action: str
    resource_type: str
    resource_id: str | None = None
    details: dict[str, Any]
    ip_address: str | None = None
    created_at: datetime
