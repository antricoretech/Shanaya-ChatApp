from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, BigInteger, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from shanaya_api.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('pending_verification','active','deactivated','deletion_pending')", name="ck_user_status"),
        CheckConstraint("status = 'pending_verification' OR (password_hash IS NOT NULL AND email_verified_at IS NOT NULL)", name="ck_verified_credentials"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320))
    email_normalized: Mapped[str] = mapped_column(String(320), unique=True)
    display_name: Mapped[str] = mapped_column(String(30), default="Friend")
    password_hash: Mapped[str | None] = mapped_column(Text)
    credential_version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(25), default="pending_verification", index=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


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
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    release_notifications: Mapped[bool] = mapped_column(Boolean, default=False)
    default_conversation_mode: Mapped[str] = mapped_column(String(20), default="auto", server_default="auto")
    language_preference: Mapped[str] = mapped_column(String(24), default="auto", server_default="auto")
    private_memory_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    private_memory_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    private_memory_consent_version: Mapped[str | None] = mapped_column(String(40))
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
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_id: Mapped[UUID | None] = mapped_column(ForeignKey("auth_tokens.id", ondelete="CASCADE"))
    reminder_id: Mapped[UUID | None] = mapped_column(ForeignKey("release_reminders.id", ondelete="CASCADE"))
    encrypted_payload: Mapped[str] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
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



APP_TABLES = set(Base.metadata.tables)
