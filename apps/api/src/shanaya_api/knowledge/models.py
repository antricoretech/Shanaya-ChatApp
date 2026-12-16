from datetime import datetime, timezone
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from shanaya_api.db.base import Base

VECTOR_DIMENSIONS = 1024


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class KnowledgeSource(Base):
    __tablename__ = "knowledge_sources"
    __table_args__ = (
        CheckConstraint(
            "rights_status IN ('proposed','approved','rejected')",
            name="ck_knowledge_source_rights_status",
        ),
        CheckConstraint(
            "rights_status != 'approved' OR "
            "(license_identifier IS NOT NULL AND license_evidence_uri IS NOT NULL "
            "AND commercial_reuse_allowed AND embedding_allowed AND retrieval_allowed "
            "AND rights_reviewed_at IS NOT NULL "
            "AND translation_rights_status IN ('approved','not_applicable') "
            "AND (translation_rights_status != 'approved' OR translation_rights_evidence_uri IS NOT NULL))",
            name="ck_knowledge_source_approved_rights_complete",
        ),
        CheckConstraint(
            "translation_rights_status IN ('unknown','approved','not_applicable','rejected')",
            name="ck_knowledge_translation_rights_status",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    author_or_publisher: Mapped[str] = mapped_column(String(300), nullable=False)
    provenance_uri: Mapped[str] = mapped_column(String(1000), nullable=False)
    original_edition: Mapped[str | None] = mapped_column(String(300))
    translator: Mapped[str | None] = mapped_column(String(300))
    translation_rights_status: Mapped[str] = mapped_column(String(20), default="unknown", nullable=False)
    translation_rights_evidence_uri: Mapped[str | None] = mapped_column(String(1000))
    license_identifier: Mapped[str | None] = mapped_column(String(160))
    license_evidence_uri: Mapped[str | None] = mapped_column(String(1000))
    commercial_reuse_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    embedding_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retrieval_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rights_status: Mapped[str] = mapped_column(String(16), default="proposed", nullable=False)
    rights_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeSourcePermissionReview(Base):
    """Append-only, source-specific decision for one distinct permission."""

    __tablename__ = "knowledge_source_permission_reviews"
    __table_args__ = (
        CheckConstraint(
            "permission_code IN ('commercial_use','embedding','retrieval','translation_derivative')",
            name="ck_knowledge_permission_code",
        ),
        CheckConstraint(
            "decision IN ('approved','rejected','not_applicable')",
            name="ck_knowledge_permission_decision",
        ),
        UniqueConstraint("id", "source_id", name="uq_knowledge_permission_review_scope"),
        Index("ix_knowledge_permission_latest", "source_id", "permission_code", "reviewed_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_sources.id", ondelete="CASCADE"), nullable=False)
    permission_code: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence_uri: Mapped[str] = mapped_column(String(1000), nullable=False)
    reviewer_key: Mapped[str] = mapped_column(String(120), nullable=False)
    note_code: Mapped[str] = mapped_column(String(80), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["active_revision_id", "id"],
            ["knowledge_document_revisions.id", "knowledge_document_revisions.document_id"],
            name="fk_knowledge_document_active_revision",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint(
            "category IN ('romance_communication','playful_banter','deep_connection',"
            "'literature_cultural_history','creative_fiction','everyday_interests',"
            "'consent_relationship_education','multilingual_cultural_references')",
            name="ck_knowledge_document_category",
        ),
        CheckConstraint(
            "content_type IN ('factual_reference','editorial_style_example','fictional_material')",
            name="ck_knowledge_document_content_type",
        ),
        CheckConstraint(
            "language IN ('en','hi','hi-Latn','hinglish','gu','gu-Latn','mr','pa','bn','ta','te','ur','es','fr','de','pt','ar','mul')",
            name="ck_knowledge_document_language",
        ),
        CheckConstraint("status IN ('draft','published','depublished','removed')", name="ck_knowledge_document_status"),
        UniqueConstraint("source_id", "external_key", name="uq_knowledge_document_source_key"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_sources.id", ondelete="RESTRICT"), nullable=False, index=True)
    external_key: Mapped[str] = mapped_column(String(300), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    language: Mapped[str] = mapped_column(String(12), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)
    active_revision_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeDocumentRevision(Base):
    __tablename__ = "knowledge_document_revisions"
    __table_args__ = (
        UniqueConstraint("document_id", "revision_number", name="uq_knowledge_revision_number"),
        UniqueConstraint("id", "document_id", name="uq_knowledge_revision_scope"),
        CheckConstraint("revision_number > 0", name="ck_knowledge_revision_positive_number"),
        CheckConstraint("length(content_sha256) = 64", name="ck_knowledge_revision_sha256_length"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    language: Mapped[str] = mapped_column(String(12), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    extractor_version: Mapped[str] = mapped_column(String(64), nullable=False)
    chunker_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint("revision_id", "ordinal", name="uq_knowledge_chunk_ordinal"),
        UniqueConstraint("revision_id", "content_sha256", name="uq_knowledge_chunk_checksum"),
        CheckConstraint("ordinal >= 0", name="ck_knowledge_chunk_nonnegative_ordinal"),
        Index("ix_knowledge_chunk_text_search", "search_vector", postgresql_using="gin"),
        Index("ix_knowledge_chunk_revision", "revision_id", "ordinal"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    revision_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_document_revisions.id", ondelete="CASCADE"), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    search_vector = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('simple', content)", persisted=True),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EmbeddingModelVersion(Base):
    __tablename__ = "knowledge_embedding_model_versions"
    __table_args__ = (
        CheckConstraint("dimensions = 1024", name="ck_knowledge_embedding_dimensions"),
        CheckConstraint("normalization = 'l2'", name="ck_knowledge_embedding_normalization"),
        CheckConstraint("similarity_metric = 'cosine'", name="ck_knowledge_embedding_similarity"),
        CheckConstraint("status IN ('candidate','active','retired','test_only')", name="ck_knowledge_embedding_status"),
        UniqueConstraint("version", name="uq_knowledge_embedding_version"),
        UniqueConstraint("fingerprint_sha256", name="uq_knowledge_embedding_fingerprint"),
        Index(
            "uq_knowledge_embedding_single_active", "status", unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    version: Mapped[str] = mapped_column(String(100), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model_name: Mapped[str] = mapped_column(String(160), nullable=False)
    model_revision: Mapped[str] = mapped_column(String(96), nullable=False)
    artifact_sha256: Mapped[str | None] = mapped_column(String(64))
    artifact_hashes: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    tokenizer_version: Mapped[str] = mapped_column(String(100), default="unrecorded", nullable=False)
    library_versions: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    query_format: Mapped[str] = mapped_column(String(500), default="unrecorded", nullable=False)
    document_format: Mapped[str] = mapped_column(String(500), default="unrecorded", nullable=False)
    pooling: Mapped[str] = mapped_column(String(100), default="unrecorded", nullable=False)
    similarity_metric: Mapped[str] = mapped_column(String(30), default="cosine", nullable=False)
    runtime_config: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    status_before_task0061: Mapped[str | None] = mapped_column(String(12))
    preprocessing_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    fingerprint_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    dimensions: Mapped[int] = mapped_column(SmallInteger, default=VECTOR_DIMENSIONS, nullable=False)
    normalization: Mapped[str] = mapped_column(String(8), default="l2", nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="candidate", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeChunkEmbedding(Base):
    __tablename__ = "knowledge_chunk_embeddings"
    __table_args__ = (
        Index("ix_knowledge_embedding_version", "embedding_version_id"),
    )
    chunk_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_chunks.id", ondelete="CASCADE"), primary_key=True)
    embedding_version_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_embedding_model_versions.id", ondelete="RESTRICT"), primary_key=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(VECTOR_DIMENSIONS), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeIngestionJob(Base):
    __tablename__ = "knowledge_ingestion_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','failed','completed','cancelled')", name="ck_knowledge_job_status"),
        CheckConstraint("attempts >= 0 AND attempts <= 5", name="ck_knowledge_job_attempts"),
        UniqueConstraint("idempotency_key", name="uq_knowledge_job_idempotency"),
        Index("ix_knowledge_job_claim", "stage", "status", "lease_expires_at", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    idempotency_key: Mapped[str] = mapped_column(String(96), nullable=False)
    document_id: Mapped[UUID | None] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="SET NULL"))
    revision_id: Mapped[UUID | None] = mapped_column(ForeignKey("knowledge_document_revisions.id", ondelete="SET NULL"))
    embedding_version_id: Mapped[UUID | None] = mapped_column(ForeignKey("knowledge_embedding_model_versions.id", ondelete="RESTRICT"))
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="queued", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    safe_error_code: Mapped[str | None] = mapped_column(String(64))
    worker_id: Mapped[str | None] = mapped_column(String(120))
    lease_token: Mapped[UUID | None] = mapped_column(Uuid)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeReviewEvent(Base):
    __tablename__ = "knowledge_review_events"
    __table_args__ = (
        CheckConstraint("event_type IN ('rights_approved','rights_rejected','editorial_approved','published','depublished','removed')", name="ck_knowledge_review_event_type"),
        Index("ix_knowledge_review_document_created", "document_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    source_id: Mapped[UUID | None] = mapped_column(ForeignKey("knowledge_sources.id", ondelete="SET NULL"))
    document_id: Mapped[UUID | None] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="SET NULL"))
    revision_id: Mapped[UUID | None] = mapped_column(ForeignKey("knowledge_document_revisions.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_key: Mapped[str] = mapped_column(String(120), nullable=False)
    note_code: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
