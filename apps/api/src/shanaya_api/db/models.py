from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, ForeignKeyConstraint, Index, Integer, BigInteger, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from shanaya_api.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('pending_verification','active','deactivated','deletion_pending')", name="ck_user_status"),
        CheckConstraint("status = 'pending_verification' OR password_hash IS NOT NULL", name="ck_verified_credentials"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320))
    email_normalized: Mapped[str] = mapped_column(String(320), unique=True)
    canonical_email: Mapped[str | None] = mapped_column(String(320), index=True)
    display_name: Mapped[str] = mapped_column(String(30), default="Friend")
    password_hash: Mapped[str | None] = mapped_column(Text)
    credential_version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(25), default="pending_verification", index=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_ip_hash: Mapped[str | None] = mapped_column(String(64))
    last_failed_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_reason: Mapped[str | None] = mapped_column(String(500))
    registration_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    registration_benefits_granted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    signup_ip_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    signup_device_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    last_ip_hash: Mapped[str | None] = mapped_column(String(64))
    last_device_hash: Mapped[str | None] = mapped_column(String(64))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    bonus_frozen: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    abuse_notes: Mapped[str | None] = mapped_column(String(500))
    referral_code: Mapped[str | None] = mapped_column(String(24), unique=True)
    referred_by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserSecurityEvent(Base):
    __tablename__ = "user_security_events"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(48), index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    device_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    risk_delta: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    details_json: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class MembershipSubscription(Base):
    __tablename__ = "membership_subscriptions"
    __table_args__ = (
        CheckConstraint("plan_code IN ('free','premium','premium_plus')", name="ck_membership_plan"),
        CheckConstraint("status IN ('active','past_due','cancelled','expired')", name="ck_membership_status"),
        CheckConstraint("payment_status IN ('not_required','simulated_success','simulated_failure')", name="ck_membership_payment_status"),
        CheckConstraint("current_period_end > current_period_start", name="ck_membership_period"),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    plan_code: Mapped[str] = mapped_column(String(20), default="free", server_default="free")
    status: Mapped[str] = mapped_column(String(12), default="active", server_default="active")
    payment_status: Mapped[str] = mapped_column(String(24), default="not_required", server_default="not_required")
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MembershipEvent(Base):
    __tablename__ = "membership_events"
    __table_args__ = (
        UniqueConstraint("owner_id", "client_event_id", name="uq_membership_event_idempotency"),
        CheckConstraint("event_type IN ('simulated_checkout','simulated_payment_failure','simulated_payment_success','cancel_scheduled','expired')", name="ck_membership_event_type"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    client_event_id: Mapped[UUID] = mapped_column(Uuid)
    event_type: Mapped[str] = mapped_column(String(32))
    from_plan: Mapped[str | None] = mapped_column(String(20))
    to_plan: Mapped[str | None] = mapped_column(String(20))
    payment_status: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MediaUnlock(Base):
    __tablename__ = "media_unlocks"
    __table_args__ = (
        UniqueConstraint("owner_id", "media_id", name="uq_media_unlock_owner_item"),
        CheckConstraint("plan_code IN ('free','premium','premium_plus')", name="ck_media_unlock_plan"),
        Index("ix_media_unlock_owner_period", "owner_id", "period_start", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    media_id: Mapped[UUID] = mapped_column(ForeignKey("catalog_media.id", ondelete="CASCADE"), index=True)
    plan_code: Mapped[str] = mapped_column(String(20))
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    unlock_source: Mapped[str] = mapped_column(String(24), default="subscription")
    credits_spent: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserPreferences(Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint("default_conversation_mode IN ('auto','romantic','playful','deep_connection','sensual_romance','adult_intimacy')", name="ck_user_preferences_mode"),
        CheckConstraint(
            "language_preference IN ('auto','english','hindi','hinglish','gujarati','marathi','punjabi','bengali','tamil','telugu','urdu','spanish','french','german','portuguese','arabic')",
            name="ck_user_preferences_language",
        ),
        CheckConstraint("(private_memory_enabled = false AND private_memory_consent_at IS NULL AND private_memory_consent_version IS NULL) OR (private_memory_enabled = true AND private_memory_consent_at IS NOT NULL AND private_memory_consent_version IS NOT NULL)", name="ck_private_memory_consent_pair"),
        CheckConstraint("(private_memory_semantic_enabled = false AND private_memory_semantic_consent_at IS NULL AND private_memory_semantic_consent_version IS NULL) OR (private_memory_semantic_enabled = true AND private_memory_semantic_consent_at IS NOT NULL AND private_memory_semantic_consent_version IS NOT NULL)", name="ck_private_memory_semantic_consent_pair"),
        CheckConstraint("(adult_intimacy_opt_in = false AND adult_intimacy_confirmed_at IS NULL AND adult_intimacy_confirmed_version IS NULL) OR (adult_intimacy_opt_in = true AND adult_intimacy_confirmed_at IS NOT NULL AND adult_intimacy_confirmed_version IS NOT NULL)", name="ck_adult_intimacy_consent_pair"),
        CheckConstraint("(adult_intimacy_opt_in = true) OR (default_conversation_mode != 'adult_intimacy')", name="ck_user_preferences_adult_mode_guard"),
        CheckConstraint("appearance_theme IS NULL OR appearance_theme IN ('atelier','rose-midnight')", name="ck_user_preferences_appearance_theme"),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    release_notifications: Mapped[bool] = mapped_column(Boolean, default=False)
    default_conversation_mode: Mapped[str] = mapped_column(String(20), default="auto", server_default="auto")
    language_preference: Mapped[str] = mapped_column(String(24), default="auto", server_default="auto")
    appearance_theme: Mapped[str | None] = mapped_column(String(24), nullable=True)
    private_memory_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    private_memory_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))
    private_memory_consent_version: Mapped[str | None] = mapped_column(String(40), default="default-on-v1", server_default="default-on-v1")
    private_memory_semantic_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    private_memory_semantic_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    private_memory_semantic_consent_version: Mapped[str | None] = mapped_column(String(40))
    adult_intimacy_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    adult_intimacy_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    adult_intimacy_confirmed_version: Mapped[str | None] = mapped_column(String(40))
    automatic_memory_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class PrivateMemory(Base):
    __tablename__ = "private_memories"
    __table_args__ = (
        CheckConstraint("category IN ('preference','fact','boundary','goal','other')", name="ck_private_memory_category"),
        CheckConstraint("origin IN ('user_authored', 'auto_extracted')", name="ck_private_memory_origin"),
        Index("ix_private_memories_owner_updated", "owner_id", "updated_at"),
        UniqueConstraint("id", "owner_id", name="uq_private_memory_id_owner"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    encrypted_title: Mapped[str] = mapped_column(Text)
    encrypted_content: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(16), default="other", server_default="other")
    origin: Mapped[str] = mapped_column(String(20), default="user_authored", server_default="user_authored")
    memory_type: Mapped[str] = mapped_column(String(20), default="long_term", server_default="long_term")
    source_conversation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"), index=True
    )
    importance: Mapped[float] = mapped_column(Float, default=0.7, server_default="0.7")
    event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_recalled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recall_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PrivateMemoryEmbedding(Base):
    __tablename__ = "private_memory_embeddings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["memory_id", "owner_id"],
            ["private_memories.id", "private_memories.owner_id"],
            ondelete="CASCADE",
            name="fk_private_memory_embedding_owner_memory",
        ),
        CheckConstraint("dimensions = 1024", name="ck_private_memory_embedding_dimensions"),
        CheckConstraint("length(embedding_fingerprint) = 64", name="ck_private_memory_embedding_fingerprint"),
        Index("ix_private_memory_embeddings_owner", "owner_id"),
    )
    memory_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    embedding_version: Mapped[str] = mapped_column(String(80))
    embedding_fingerprint: Mapped[str] = mapped_column(String(64))
    encrypted_vector: Mapped[str] = mapped_column(Text)
    dimensions: Mapped[int] = mapped_column(Integer, default=1024, server_default="1024")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AccountDeletionRequest(Base):
    __tablename__ = "account_deletion_requests"
    __table_args__ = (
        CheckConstraint("status IN ('pending','completed')", name="ck_account_deletion_status"),
        Index("ix_account_deletion_expiry", "expires_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Acknowledgement(Base):
    __tablename__ = "account_acknowledgements"
    __table_args__ = (UniqueConstraint("user_id", "kind", "version", name="uq_ack_version"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(40))
    method: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("kind IN ('preauth','authenticated')", name="ck_session_kind"),
        CheckConstraint("(kind = 'preauth' AND user_id IS NULL) OR (kind = 'authenticated' AND user_id IS NOT NULL)", name="ck_session_owner"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    csrf_secret: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    reauthenticated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    remember_me: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class AuthToken(Base):
    __tablename__ = "auth_tokens"
    __table_args__ = (CheckConstraint("purpose IN ('verify','reset','reactivate')", name="ck_auth_token_purpose"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    credential_version: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EmailOutbox(Base):
    __tablename__ = "email_outbox"
    __table_args__ = (Index("uq_email_outbox_reminder", "reminder_id", unique=True, postgresql_where=text("reminder_id IS NOT NULL")),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    token_id: Mapped[UUID | None] = mapped_column(ForeignKey("auth_tokens.id", ondelete="CASCADE"))
    reminder_id: Mapped[UUID | None] = mapped_column(ForeignKey("release_reminders.id", ondelete="CASCADE"))
    encrypted_payload: Mapped[str] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    delivery_log_id: Mapped[UUID | None] = mapped_column(Uuid)
    email_type: Mapped[str | None] = mapped_column(String(48))
    dedupe_key: Mapped[str | None] = mapped_column(String(128), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint("mode IN ('auto','romantic','playful','deep_connection','sensual_romance','adult_intimacy')", name="ck_conversation_mode"),
        UniqueConstraint("id", "owner_id", name="uq_conversation_owner"),
        UniqueConstraint("owner_id", "client_request_id", name="uq_conversation_retry"),
        Index("ix_conversations_owner_created", "owner_id", "created_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    client_request_id: Mapped[UUID] = mapped_column(Uuid)
    title: Mapped[str] = mapped_column(String(120), default="New conversation")
    mode: Mapped[str] = mapped_column(String(20), default="auto", server_default="auto")
    version: Mapped[int] = mapped_column(Integer, default=1)
    next_sequence: Mapped[int] = mapped_column(BigInteger, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(["conversation_id", "owner_id"], ["conversations.id", "conversations.owner_id"], ondelete="CASCADE", name="fk_message_owner"),
        UniqueConstraint("id", "conversation_id", "owner_id", name="uq_message_scope"),
        ForeignKeyConstraint(["generation_id", "conversation_id", "owner_id"], ["generations.id", "generations.conversation_id", "generations.owner_id"], ondelete="CASCADE", name="fk_assistant_generation"),
        UniqueConstraint("generation_id", name="uq_assistant_generation"),
        CheckConstraint("generation_id IS NULL OR role = 'assistant'", name="ck_generated_assistant"),
        UniqueConstraint("conversation_id", "sequence", name="uq_message_sequence"),
        UniqueConstraint("conversation_id", "client_message_id", name="uq_message_retry"),
        CheckConstraint("role IN ('user','assistant')", name="ck_message_role"),
        CheckConstraint("role != 'user' OR client_message_id IS NOT NULL", name="ck_user_message_retry"),
        CheckConstraint("sequence > 0", name="ck_message_positive_sequence"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(Uuid)
    owner_id: Mapped[UUID] = mapped_column(Uuid)
    sequence: Mapped[int] = mapped_column(BigInteger)
    client_message_id: Mapped[UUID | None] = mapped_column(Uuid)
    generation_id: Mapped[UUID | None] = mapped_column(Uuid)
    role: Mapped[str] = mapped_column(String(12))
    content: Mapped[str] = mapped_column(Text)
    reaction: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Generation(Base):
    __tablename__ = "generations"
    __table_args__ = (
        ForeignKeyConstraint(["conversation_id", "owner_id"], ["conversations.id", "conversations.owner_id"], ondelete="CASCADE", name="fk_generation_owner"),
        ForeignKeyConstraint(["user_message_id", "conversation_id", "owner_id"], ["messages.id", "messages.conversation_id", "messages.owner_id"], ondelete="CASCADE", name="fk_generation_target"),
        UniqueConstraint("id", "conversation_id", "owner_id", name="uq_generation_scope"),
        UniqueConstraint("owner_id", "client_generation_id", name="uq_generation_retry"),
        CheckConstraint("status IN ('pending','running','cancelling','completed','failed','cancelled')", name="ck_generation_status"),
        CheckConstraint("context_version > 0", name="ck_generation_version"),
        CheckConstraint("status != 'running' OR (lease_token IS NOT NULL AND lease_expires_at IS NOT NULL)", name="ck_generation_lease"),
        Index("uq_generation_active_conversation", "conversation_id", unique=True, postgresql_where=text("status IN ('pending','running','cancelling')")),
        Index("uq_generation_completed_target", "user_message_id", unique=True, postgresql_where=text("status = 'completed'")),
        Index("ix_generation_expiry", "status", "lease_expires_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(Uuid)
    conversation_id: Mapped[UUID] = mapped_column(Uuid)
    user_message_id: Mapped[UUID] = mapped_column(Uuid)
    client_generation_id: Mapped[UUID] = mapped_column(Uuid)
    retry_of_generation_id: Mapped[UUID | None] = mapped_column(ForeignKey("generations.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    context_version: Mapped[int] = mapped_column(Integer)
    selected_mode: Mapped[str] = mapped_column(String(20))
    effective_style: Mapped[str | None] = mapped_column(String(20))
    persona_version: Mapped[str] = mapped_column(String(30))
    prompt_version: Mapped[str] = mapped_column(String(30))
    policy_version: Mapped[str] = mapped_column(String(30))
    selector_version: Mapped[str] = mapped_column(String(30))
    profile: Mapped[dict] = mapped_column(JSONB, default=dict)
    session_id: Mapped[UUID | None] = mapped_column(ForeignKey("sessions.id", ondelete="SET NULL"))
    lease_token: Mapped[UUID | None] = mapped_column(Uuid)
    lease_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(40))
    finish_reason: Mapped[str | None] = mapped_column(String(20))
    usage: Mapped[dict | None] = mapped_column(JSONB)
    timings: Mapped[dict | None] = mapped_column(JSONB)
    retrieval_policy_version: Mapped[str | None] = mapped_column(String(40))
    retrieval_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    billing_action: Mapped[str] = mapped_column(String(24), default="chat_message")
    billing_source: Mapped[str | None] = mapped_column(String(32))
    credits_charged: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# Knowledge is a separate module, but its reviewed models belong to the same
# Alembic metadata registry. No knowledge table references a user or message.
from shanaya_api.knowledge import models as _knowledge_models  # noqa: E402,F401


class CatalogMedia(Base):
    __tablename__ = "catalog_media"
    __table_args__ = (
        CheckConstraint("kind IN ('photo','video')", name="ck_catalog_media_kind"),
        CheckConstraint("required_plan IN ('Free','Premium','Premium Plus')", name="ck_catalog_media_plan"),
        CheckConstraint("status IN ('draft','published','archived')", name="ck_catalog_media_status"),
        Index("ix_catalog_media_published", "status", "created_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(120))
    collection: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10))
    required_plan: Mapped[str] = mapped_column(String(20), default="Free")
    credit_price: Mapped[int] = mapped_column(Integer, default=0)
    category: Mapped[str] = mapped_column(String(60), default="Moments")
    description: Mapped[str] = mapped_column(String(500))
    preview_asset_key: Mapped[str] = mapped_column(String(180))
    full_asset_key: Mapped[str] = mapped_column(String(180))
    content_type: Mapped[str] = mapped_column(String(80), default="image/svg+xml")
    duration: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12), default="draft")
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    provenance: Mapped[str] = mapped_column(String(300), default="Original synthetic local-development illustration")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MediaFavorite(Base):
    __tablename__ = "media_favorites"
    __table_args__ = (UniqueConstraint("owner_id", "media_id", name="uq_media_favorite_owner_item"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    media_id: Mapped[UUID] = mapped_column(ForeignKey("catalog_media.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Release(Base):
    __tablename__ = "releases"
    __table_args__ = (
        CheckConstraint("required_plan IN ('Free','Premium','Premium Plus')", name="ck_release_plan"),
        CheckConstraint("status IN ('draft','scheduled','published','archived')", name="ck_release_status"),
        Index("ix_releases_public_schedule", "status", "release_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(60))
    release_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    required_plan: Mapped[str] = mapped_column(String(20), default="Free")
    description: Mapped[str] = mapped_column(String(500))
    hero_asset_key: Mapped[str | None] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(12), default="draft")
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    provenance: Mapped[str] = mapped_column(String(300), default="Original synthetic local-development announcement")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReleaseInterest(Base):
    __tablename__ = "release_interests"
    __table_args__ = (UniqueConstraint("owner_id", "category", name="uq_release_interest_owner_category"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReleaseReminder(Base):
    __tablename__ = "release_reminders"
    __table_args__ = (
        UniqueConstraint("owner_id", "release_id", name="uq_release_reminder_owner_release"),
        CheckConstraint("status IN ('pending','queued','sent','failed')", name="ck_release_reminder_status"),
        CheckConstraint("attempts >= 0", name="ck_release_reminder_attempts"),
        Index("ix_release_reminders_due", "status", "due_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    release_id: Mapped[UUID] = mapped_column(ForeignKey("releases.id", ondelete="CASCADE"), index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(10), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AdminUser(Base):
    __tablename__ = "admin_users"
    __table_args__ = (
        CheckConstraint("role IN ('super_admin', 'content_editor', 'support_operator', 'auditor')", name="ck_admin_user_role"),
        CheckConstraint("status IN ('active', 'suspended', 'pending_mfa')", name="ck_admin_user_status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    email_normalized: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(25), default="active")
    mfa_secret: Mapped[str | None] = mapped_column(Text)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_recovery_codes: Mapped[list] = mapped_column(JSONB, default=list)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AdminSession(Base):
    __tablename__ = "admin_sessions"
    __table_args__ = (
        Index("ix_admin_sessions_token_hash", "session_token_hash"),
        Index("ix_admin_sessions_user_id", "admin_user_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    admin_user_id: Mapped[UUID] = mapped_column(ForeignKey("admin_users.id", ondelete="CASCADE"))
    session_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    role: Mapped[str] = mapped_column(String(30))
    csrf_token: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"
    __table_args__ = (
        Index("ix_admin_audit_logs_user_id", "admin_user_id"),
        Index("ix_admin_audit_logs_created_at", "created_at"),
        Index("ix_admin_audit_logs_action", "action"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    admin_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="SET NULL"))
    admin_email: Mapped[str] = mapped_column(String(320))
    role: Mapped[str] = mapped_column(String(30))
    action: Mapped[str] = mapped_column(String(80))
    resource_type: Mapped[str] = mapped_column(String(50))
    resource_id: Mapped[str | None] = mapped_column(String(120))
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SeoPageConfig(Base):
    __tablename__ = "seo_page_configs"
    route_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    meta_title: Mapped[str] = mapped_column(String(160))
    meta_description: Mapped[str] = mapped_column(String(320))
    keywords: Mapped[list] = mapped_column(JSONB, default=list)
    og_title: Mapped[str | None] = mapped_column(String(160))
    og_description: Mapped[str | None] = mapped_column(String(320))
    og_image_url: Mapped[str | None] = mapped_column(String(512))
    canonical_path: Mapped[str | None] = mapped_column(String(255))
    robots_index: Mapped[bool] = mapped_column(Boolean, default=True)
    robots_follow: Mapped[bool] = mapped_column(Boolean, default=True)
    h1_title: Mapped[str | None] = mapped_column(String(200))
    seo_summary: Mapped[str | None] = mapped_column(Text)
    editorial_content: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    faq_items: Mapped[list] = mapped_column(JSONB, default=list)
    schema_type: Mapped[str] = mapped_column(String(40), default="WebPage")
    extra_meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    updated_by_admin_id: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="SET NULL"))


class AppRuntimeSetting(Base):
    __tablename__ = "app_runtime_settings"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    value_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    encrypted_value: Mapped[str | None] = mapped_column(Text)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    updated_by_admin_id: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="SET NULL"))


class CreditWallet(Base):
    __tablename__ = "credit_wallets"
    __table_args__ = (
        CheckConstraint("balance >= 0", name="ck_credit_wallet_balance_nonneg"),
        CheckConstraint("free_messages_used >= 0", name="ck_credit_wallet_free_used_nonneg"),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    balance: Mapped[int] = mapped_column(Integer, default=0)
    free_messages_used: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CreditLedger(Base):
    __tablename__ = "credit_ledger"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_credit_ledger_idempotency"),
        CheckConstraint(
            "action_type IN ('chat_message','image_request','content_unlock','pack_unlock','purchase','subscription_grant','admin_adjustment','refund','dispute_reversal')",
            name="ck_credit_ledger_action",
        ),
        CheckConstraint(
            "source IN ('free_allowance','subscription_allowance','purchased_credits','payment','admin')",
            name="ck_credit_ledger_source",
        ),
        CheckConstraint(
            "status IN ('reserved','completed','refunded','reversed','flagged')",
            name="ck_credit_ledger_status",
        ),
        Index("ix_credit_ledger_user_created", "user_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    action_type: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(32))
    amount: Mapped[int] = mapped_column(Integer)
    resulting_balance: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    related_type: Mapped[str | None] = mapped_column(String(40))
    related_id: Mapped[str | None] = mapped_column(String(120))
    idempotency_key: Mapped[str] = mapped_column(String(140))
    reason: Mapped[str | None] = mapped_column(String(300))
    actor_admin_id: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CreditPack(Base):
    __tablename__ = "credit_packs"
    __table_args__ = (
        CheckConstraint("credits > 0", name="ck_credit_pack_credits_pos"),
        CheckConstraint("bonus_credits >= 0", name="ck_credit_pack_bonus_nonneg"),
        CheckConstraint("price_minor > 0", name="ck_credit_pack_price_pos"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(400), default="")
    credits: Mapped[int] = mapped_column(Integer)
    bonus_credits: Mapped[int] = mapped_column(Integer, default=0)
    price_minor: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_purchases_per_user: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ContentPack(Base):
    __tablename__ = "content_packs"
    __table_args__ = (
        CheckConstraint("credit_price >= 0", name="ck_content_pack_price_nonneg"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500), default="")
    credit_price: Mapped[int] = mapped_column(Integer, default=0)
    required_plan: Mapped[str] = mapped_column(String(20), default="Free")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ContentPackItem(Base):
    __tablename__ = "content_pack_items"
    __table_args__ = (
        UniqueConstraint("pack_id", "media_id", name="uq_content_pack_item"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    pack_id: Mapped[UUID] = mapped_column(ForeignKey("content_packs.id", ondelete="CASCADE"), index=True)
    media_id: Mapped[UUID] = mapped_column(ForeignKey("catalog_media.id", ondelete="CASCADE"), index=True)


class ContentPackUnlock(Base):
    __tablename__ = "content_pack_unlocks"
    __table_args__ = (
        UniqueConstraint("owner_id", "pack_id", name="uq_content_pack_unlock_owner"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pack_id: Mapped[UUID] = mapped_column(ForeignKey("content_packs.id", ondelete="CASCADE"), index=True)
    unlock_source: Mapped[str] = mapped_column(String(24), default="purchased_credits")
    credits_spent: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"
    __table_args__ = (
        CheckConstraint("price_minor >= 0", name="ck_sub_plan_price_nonneg"),
        CheckConstraint("billing_period_days > 0", name="ck_sub_plan_period_pos"),
        CheckConstraint("chat_messages_allowance >= 0", name="ck_sub_plan_chat_nonneg"),
        CheckConstraint("image_requests_allowance >= 0", name="ck_sub_plan_img_nonneg"),
        CheckConstraint("moments_allowance >= 0", name="ck_sub_plan_moments_nonneg"),
    )
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500), default="")
    price_minor: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    billing_period_days: Mapped[int] = mapped_column(Integer, default=30)
    chat_messages_allowance: Mapped[int] = mapped_column(Integer, default=0)
    image_requests_allowance: Mapped[int] = mapped_column(Integer, default=0)
    moments_allowance: Mapped[int] = mapped_column(Integer, default=0)
    exclusive_content_access: Mapped[bool] = mapped_column(Boolean, default=False)
    included_collections: Mapped[list] = mapped_column(JSONB, default=list)
    rollover_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    rollover_cap: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SubscriptionPeriodAllowance(Base):
    __tablename__ = "subscription_period_allowances"
    __table_args__ = (
        UniqueConstraint("user_id", "period_start", name="uq_sub_allowance_user_period"),
        CheckConstraint("chat_messages_used >= 0", name="ck_sub_allow_chat_nonneg"),
        CheckConstraint("image_requests_used >= 0", name="ck_sub_allow_img_nonneg"),
        CheckConstraint("moments_used >= 0", name="ck_sub_allow_moments_nonneg"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plan_code: Mapped[str] = mapped_column(String(40))
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    chat_messages_granted: Mapped[int] = mapped_column(Integer, default=0)
    chat_messages_used: Mapped[int] = mapped_column(Integer, default=0)
    image_requests_granted: Mapped[int] = mapped_column(Integer, default=0)
    image_requests_used: Mapped[int] = mapped_column(Integer, default=0)
    moments_granted: Mapped[int] = mapped_column(Integer, default=0)
    moments_used: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PaymentProviderConfig(Base):
    __tablename__ = "payment_provider_configs"
    __table_args__ = (
        CheckConstraint("provider IN ('razorpay','paypal','cashfree')", name="ck_payment_provider_name"),
        CheckConstraint("mode IN ('test','live')", name="ck_payment_provider_mode"),
    )
    provider: Mapped[str] = mapped_column(String(24), primary_key=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    mode: Mapped[str] = mapped_column(String(12), default="test")
    merchant_or_client_id: Mapped[str] = mapped_column(String(180), default="")
    encrypted_secret: Mapped[str | None] = mapped_column(Text)
    encrypted_webhook_secret: Mapped[str | None] = mapped_column(Text)
    supported_currencies: Mapped[list] = mapped_column(JSONB, default=list)
    settings_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    last_validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_validation_status: Mapped[str | None] = mapped_column(String(24))
    last_validation_message: Mapped[str | None] = mapped_column(String(300))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    updated_by_admin_id: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="SET NULL"))


class PaymentOrder(Base):
    __tablename__ = "payment_orders"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_payment_order_idempotency"),
        CheckConstraint("provider IN ('razorpay','paypal','cashfree')", name="ck_payment_order_provider"),
        CheckConstraint("order_kind IN ('credit_pack','subscription')", name="ck_payment_order_kind"),
        CheckConstraint(
            "status IN ('pending','completed','failed','cancelled','refunded','disputed','flagged_review')",
            name="ck_payment_order_status",
        ),
        Index("ix_payment_orders_user_created", "user_id", "created_at"),
        Index("ix_payment_orders_provider_order", "provider", "provider_order_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(24))
    order_kind: Mapped[str] = mapped_column(String(24))
    target_id: Mapped[str] = mapped_column(String(120))
    amount_minor: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    status: Mapped[str] = mapped_column(String(24), default="pending")
    provider_order_id: Mapped[str | None] = mapped_column(String(160))
    provider_payment_id: Mapped[str | None] = mapped_column(String(160))
    provider_fee_minor: Mapped[int | None] = mapped_column(Integer)
    checkout_url: Mapped[str | None] = mapped_column(String(512))
    metadata_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    idempotency_key: Mapped[str] = mapped_column(String(140))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PaymentProviderEvent(Base):
    __tablename__ = "payment_provider_events"
    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_payment_provider_event"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    provider: Mapped[str] = mapped_column(String(24))
    provider_event_id: Mapped[str] = mapped_column(String(180))
    order_id: Mapped[UUID | None] = mapped_column(ForeignKey("payment_orders.id", ondelete="SET NULL"), index=True)
    event_type: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(24), default="processed")
    payload_summary: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DiscoverUserInteraction(Base):
    __tablename__ = "discover_user_interactions"
    __table_args__ = (
        UniqueConstraint("user_id", "post_id", name="uq_discover_interaction_user_post"),
        Index("ix_discover_interaction_post_liked", "post_id", "liked"),
        Index("ix_discover_interaction_user_saved", "user_id", "saved", "saved_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    post_id: Mapped[str] = mapped_column(String(120), index=True)
    liked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    saved: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    liked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MomentCollection(Base):
    __tablename__ = "moment_collections"
    __table_args__ = (
        CheckConstraint("status IN ('draft','scheduled','published','archived')", name="ck_moment_collection_status"),
        Index("ix_moment_collections_status_order", "status", "sort_order", "created_at"),
        Index("ix_moment_collections_featured", "featured", "featured_order"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500), default="", server_default="")
    cover_media_id: Mapped[UUID | None] = mapped_column(ForeignKey("catalog_media.id", ondelete="SET NULL"))
    cover_asset_key: Mapped[str | None] = mapped_column(String(180))
    featured: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    featured_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(16), default="published", server_default="published")
    publish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MomentCollectionItem(Base):
    __tablename__ = "moment_collection_items"
    __table_args__ = (
        UniqueConstraint("collection_id", "media_id", name="uq_moment_collection_item"),
        Index("ix_moment_collection_items_order", "collection_id", "sort_order", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    collection_id: Mapped[UUID] = mapped_column(ForeignKey("moment_collections.id", ondelete="CASCADE"), index=True)
    media_id: Mapped[UUID] = mapped_column(ForeignKey("catalog_media.id", ondelete="CASCADE"), index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Referral(Base):
    __tablename__ = "referrals"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    referrer_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    referred_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    referral_code: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(32), default="pending_verification", server_default="pending_verification", index=True)
    inviter_credits: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    invitee_credits: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    milestone_bonus_credits: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    hold_reason: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rewarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class PromoCampaign(Base):
    __tablename__ = "promo_campaigns"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    festival_tag: Mapped[str | None] = mapped_column(String(40))
    campaign_type: Mapped[str] = mapped_column(String(24), default="claim_credits", server_default="claim_credits")
    bonus_credits: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    bonus_percent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    audience: Mapped[str] = mapped_column(String(24), default="all", server_default="all")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_redemptions: Mapped[int | None] = mapped_column(Integer)
    redemptions_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    per_user_limit: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PromoRedemption(Base):
    __tablename__ = "promo_redemptions"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("promo_campaigns.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    credits_granted: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    redeemed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DailyCheckin(Base):
    __tablename__ = "daily_checkins"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    current_streak: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    longest_streak: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_checkin_ist_date: Mapped[str | None] = mapped_column(String(10))
    grace_used_month: Mapped[str | None] = mapped_column(String(7))
    total_checkins: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PendingRegistration(Base):
    __tablename__ = "pending_registrations"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320))
    email_normalized: Mapped[str] = mapped_column(String(320), index=True)
    canonical_email: Mapped[str | None] = mapped_column(String(320), index=True)
    display_name: Mapped[str] = mapped_column(String(60))
    password_hash: Mapped[str] = mapped_column(Text)
    referral_code: Mapped[str | None] = mapped_column(String(24))
    terms_version: Mapped[str] = mapped_column(String(40))
    privacy_version: Mapped[str] = mapped_column(String(40))
    ai_disclosure_version: Mapped[str] = mapped_column(String(40))
    adult_attested: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    ip_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    device_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    session_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OtpChallenge(Base):
    __tablename__ = "otp_challenges"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('register_verify','existing_verify','password_reset','email_change')",
            name="ck_otp_challenge_purpose",
        ),
        CheckConstraint(
            "delivery_status IN ('queued','accepted','failed','expired','rate_limited')",
            name="ck_otp_delivery_status",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pending_registration_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("pending_registrations.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(320))
    email_normalized: Mapped[str] = mapped_column(String(320), index=True)
    purpose: Mapped[str] = mapped_column(String(32), index=True)
    otp_hash: Mapped[str] = mapped_column(String(128))
    session_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, server_default="5")
    resend_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivery_status: Mapped[str] = mapped_column(String(32), default="queued", server_default="queued")
    failure_reason: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PasswordResetAuthorization(Base):
    __tablename__ = "password_reset_authorizations"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    otp_challenge_id: Mapped[UUID] = mapped_column(ForeignKey("otp_challenges.id", ondelete="CASCADE"))
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    session_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EmailDeliveryLog(Base):
    __tablename__ = "email_delivery_logs"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email_type: Mapped[str] = mapped_column(String(48), index=True)
    recipient_email: Mapped[str] = mapped_column(String(320), index=True)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    otp_challenge_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    outbox_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    subject: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), default="queued", server_default="queued", index=True)
    failure_category: Mapped[str | None] = mapped_column(String(64))
    failure_reason: Mapped[str | None] = mapped_column(String(500))
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    retry_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    smtp_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class EmailTemplate(Base):
    __tablename__ = "email_templates"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    template_key: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(300), default="", server_default="")
    subject: Mapped[str] = mapped_column(String(255))
    html_body: Mapped[str] = mapped_column(Text)
    text_body: Mapped[str] = mapped_column(Text)
    required_placeholders: Mapped[list] = mapped_column(JSONB, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    updated_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EmailTemplateVersion(Base):
    __tablename__ = "email_template_versions"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    template_id: Mapped[UUID] = mapped_column(ForeignKey("email_templates.id", ondelete="CASCADE"), index=True)
    template_key: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[int] = mapped_column(Integer)
    subject: Mapped[str] = mapped_column(String(255))
    html_body: Mapped[str] = mapped_column(Text)
    text_body: Mapped[str] = mapped_column(Text)
    edited_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LlmProviderEvent(Base):
    __tablename__ = "llm_provider_events"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    account_label: Mapped[str] = mapped_column(String(120))
    provider: Mapped[str] = mapped_column(String(48), index=True)
    model: Mapped[str] = mapped_column(String(120))
    status_code: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(32), index=True)
    is_failover: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)
    failover_from_id: Mapped[str | None] = mapped_column(String(64))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    rate_limit_requests_limit: Mapped[int | None] = mapped_column(Integer)
    rate_limit_requests_remaining: Mapped[int | None] = mapped_column(Integer)
    rate_limit_requests_reset: Mapped[str | None] = mapped_column(String(64))
    rate_limit_tokens_limit: Mapped[int | None] = mapped_column(Integer)
    rate_limit_tokens_remaining: Mapped[int | None] = mapped_column(Integer)
    rate_limit_tokens_reset: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(String(400))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ImageGenerationEvent(Base):
    __tablename__ = "image_generation_events"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    conversation_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    source: Mapped[str] = mapped_column(String(24), default="chat", server_default="chat", index=True)
    provider: Mapped[str] = mapped_column(String(32), default="pixverse", server_default="pixverse", index=True)
    model_requested: Mapped[str] = mapped_column(String(64), default="seedream-4.0", server_default="seedream-4.0")
    model_used: Mapped[str | None] = mapped_column(String(64))
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="3:4", server_default="3:4")
    relax_mode: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    status: Mapped[str] = mapped_column(String(32), index=True)
    credits_charged: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    queue_wait_ms: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(String(400))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class MemoryExtractionLog(Base):
    __tablename__ = "memory_extraction_logs"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"), index=True
    )
    job_id: Mapped[str | None] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    extracted_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    memory_type: Mapped[str] = mapped_column(String(20), default="long_term", server_default="long_term")
    summary: Mapped[str | None] = mapped_column(String(240))
    error_message: Mapped[str | None] = mapped_column(String(400))
    attempts: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class MemoryRetrievalDiagnostic(Base):
    __tablename__ = "memory_retrieval_diagnostics"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"), index=True
    )
    generation_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    strategy: Mapped[str] = mapped_column(String(32), index=True)
    candidate_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    selected_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    selected_memory_ids: Mapped[list] = mapped_column(JSONB, default=list)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    degraded_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ResponseIssue(Base):
    __tablename__ = "response_issues"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    signature: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    conversation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"), index=True
    )
    message_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    generation_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    category: Mapped[str] = mapped_column(String(48), index=True)
    severity: Mapped[str] = mapped_column(String(16), default="medium", server_default="medium", index=True)
    status: Mapped[str] = mapped_column(String(24), default="open", server_default="open", index=True)
    provider: Mapped[str | None] = mapped_column(String(48), index=True)
    model: Mapped[str | None] = mapped_column(String(120), index=True)
    conversation_mode: Mapped[str | None] = mapped_column(String(24), index=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    user_snippet: Mapped[str | None] = mapped_column(String(300))
    assistant_snippet: Mapped[str | None] = mapped_column(String(300))
    investigation_note: Mapped[str | None] = mapped_column(Text)
    resolution_ref: Mapped[str | None] = mapped_column(String(200))
    resolved_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConversationExport(Base):
    __tablename__ = "conversation_exports"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    format: Mapped[str] = mapped_column(String(16))
    redacted: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    flagged_message_id: Mapped[UUID | None] = mapped_column(Uuid)
    investigation_note: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PromotionalOffer(Base):
    __tablename__ = "promotional_offers"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(140))
    description: Mapped[str] = mapped_column(Text)
    badge_text: Mapped[str | None] = mapped_column(String(40))
    cta_label: Mapped[str] = mapped_column(String(60))
    cta_url: Mapped[str] = mapped_column(String(300))
    creative_media_key: Mapped[str | None] = mapped_column(String(240))
    status: Mapped[str] = mapped_column(String(24), default="draft", server_default="draft", index=True)
    audience: Mapped[str] = mapped_column(String(24), default="all", server_default="all")
    page_targets: Mapped[list[str]] = mapped_column(JSONB, default=lambda: ["*"], server_default=text("'[\"*\"]'::jsonb"))
    priority: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    display_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PromotionalPopup(Base):
    __tablename__ = "promotional_popups"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    offer_id: Mapped[UUID | None] = mapped_column(ForeignKey("promotional_offers.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(140))
    title: Mapped[str] = mapped_column(String(140))
    description: Mapped[str] = mapped_column(Text)
    cta_label: Mapped[str] = mapped_column(String(60))
    cta_url: Mapped[str] = mapped_column(String(300))
    secondary_cta_label: Mapped[str | None] = mapped_column(String(60))
    secondary_cta_url: Mapped[str | None] = mapped_column(String(300))
    close_label: Mapped[str] = mapped_column(String(40), default="Close", server_default="Close")
    desktop_media_key: Mapped[str | None] = mapped_column(String(240))
    mobile_media_key: Mapped[str | None] = mapped_column(String(240))
    page_targets: Mapped[list[str]] = mapped_column(JSONB, default=lambda: ["*"], server_default=text("'[\"*\"]'::jsonb"))
    audience: Mapped[str] = mapped_column(String(24), default="all", server_default="all")
    device_target: Mapped[str] = mapped_column(String(24), default="all", server_default="all")
    display_trigger: Mapped[str] = mapped_column(String(24), default="on_open", server_default="on_open")
    delay_seconds: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    frequency: Mapped[str] = mapped_column(String(24), default="once_per_campaign", server_default="once_per_campaign")
    status: Mapped[str] = mapped_column(String(24), default="draft", server_default="draft", index=True)
    priority: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PromotionAnalyticsEvent(Base):
    __tablename__ = "promotion_analytics_events"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    entity_type: Mapped[str] = mapped_column(String(16), index=True)
    entity_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    event_type: Mapped[str] = mapped_column(String(24), index=True)
    viewer_key_hash: Mapped[str] = mapped_column(String(64), index=True)
    is_authenticated: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    device_type: Mapped[str] = mapped_column(String(16), default="desktop", server_default="desktop")
    page_path: Mapped[str] = mapped_column(String(120), default="/", server_default="/")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class MonetizationCampaign(Base):
    __tablename__ = "monetization_campaigns"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(140))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    preset: Mapped[str] = mapped_column(String(32), default="custom", server_default="custom")
    status: Mapped[str] = mapped_column(String(24), default="draft", server_default="draft", index=True)
    duration_type: Mapped[str] = mapped_column(String(24), default="fixed_window", server_default="fixed_window")
    registration_window_hours: Mapped[int | None] = mapped_column(Integer)
    audience_type: Mapped[str] = mapped_column(String(32), default="all_authenticated", server_default="all_authenticated")
    audience_cutoff_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    allowed_user_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    timezone_name: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", server_default="Asia/Kolkata")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    policy_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    promo_offer_id: Mapped[UUID | None] = mapped_column(ForeignKey("promotional_offers.id", ondelete="SET NULL"))
    created_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    updated_by_admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MonetizationFeatureRule(Base):
    __tablename__ = "monetization_feature_rules"
    __table_args__ = (
        UniqueConstraint("campaign_id", "feature_key", name="uq_monetization_campaign_feature"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("monetization_campaigns.id", ondelete="CASCADE"), index=True)
    feature_key: Mapped[str] = mapped_column(String(40))
    access_mode: Mapped[str] = mapped_column(String(24), default="original", server_default="original")
    quota_limit: Mapped[int | None] = mapped_column(Integer)
    quota_period: Mapped[str] = mapped_column(String(24), default="campaign_lifetime", server_default="campaign_lifetime")


class MonetizationUsage(Base):
    __tablename__ = "monetization_usages"
    __table_args__ = (
        UniqueConstraint("campaign_id", "user_id", "feature_key", "quota_window", name="uq_monetization_usage_window"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("monetization_campaigns.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    feature_key: Mapped[str] = mapped_column(String(40))
    quota_window: Mapped[str] = mapped_column(String(32))
    consumed_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    reserved_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MonetizationAccessGrant(Base):
    __tablename__ = "monetization_access_grants"
    __table_args__ = (
        UniqueConstraint("campaign_id", "user_id", "feature_key", "resource_id", name="uq_monetization_access_grant"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("monetization_campaigns.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    feature_key: Mapped[str] = mapped_column(String(40))
    resource_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    quota_window: Mapped[str] = mapped_column(String(32))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MonetizationReservation(Base):
    __tablename__ = "monetization_reservations"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("monetization_campaigns.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    feature_key: Mapped[str] = mapped_column(String(40))
    quota_window: Mapped[str] = mapped_column(String(32))
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    generation_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    access_mode: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24), default="reserved", server_default="reserved", index=True)
    credits_waived: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LaunchConfig(Base):
    __tablename__ = "launch_configs"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    config_key: Mapped[str] = mapped_column(String(32), unique=True, default="default", server_default="default")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    status: Mapped[str] = mapped_column(String(32), default="draft", server_default="draft", index=True)
    launch_datetime_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    display_timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", server_default="Asia/Kolkata")
    headline: Mapped[str] = mapped_column(String(200), default="Something special is coming… ♡")
    subtitle: Mapped[str] = mapped_column(String(280), default="Bas thoda sa intezaar… 6 baje milte hain! ❤️")
    secondary_text: Mapped[str] = mapped_column(String(280), default="Your private world is almost here.")
    countdown_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    automatic_launch_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    automatic_redirect_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    text_alignment: Mapped[str] = mapped_column(String(16), default="center", server_default="center")
    overlay_opacity: Mapped[float] = mapped_column(Float, default=0.45, server_default="0.45")
    image_storage_key: Mapped[str | None] = mapped_column(String(240))
    image_metadata: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    focal_point_x: Mapped[float] = mapped_column(Float, default=50.0, server_default="50.0")
    focal_point_y: Mapped[float] = mapped_column(Float, default=50.0, server_default="50.0")
    draft_config: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    draft_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    published_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[str | None] = mapped_column(String(160))
    launch_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    emergency_closed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    emergency_reason: Mapped[str | None] = mapped_column(String(280))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_by: Mapped[str | None] = mapped_column(String(160))


APP_TABLES = set(Base.metadata.tables)
