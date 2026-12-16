"""Curated global knowledge corpus and versioned vector retrieval.

Revision ID: 0004_knowledge_base
Revises: 0003_generations
"""

from alembic import context, op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision = "0004_knowledge_base"
down_revision = "0003_generations"
branch_labels = None
depends_on = None


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _role_names():
    config = context.get_context().config
    app_role = config.attributes.get("knowledge_application_role")
    password = config.attributes.get("knowledge_operator_password")
    if not app_role or not isinstance(app_role, str):
        raise RuntimeError("Configured application database role is required for knowledge migration")
    if not password or not isinstance(password, str) or password == "REPLACE_ME":
        raise RuntimeError("Set a random SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD in the private migration environment")
    return app_role, password


def _ensure_operator_roles(connection, password: str):
    owner_exists = connection.scalar(sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'shanaya_knowledge_owner'"))
    if not owner_exists:
        connection.execute(sa.text(
            "CREATE ROLE shanaya_knowledge_owner NOLOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOREPLICATION"
        ))
    operator_exists = connection.scalar(sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'shanaya_knowledge_operator'"))
    if not operator_exists:
        connection.execute(sa.text(
            "CREATE ROLE shanaya_knowledge_operator LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOREPLICATION PASSWORD " + _literal(password)
        ))
    connection.execute(sa.text("GRANT shanaya_knowledge_owner TO shanaya_knowledge_operator"))


def upgrade():
    connection = op.get_bind()
    app_role, operator_password = _role_names()

    # This requires the separate bootstrap migration connection. The ordinary
    # application user never receives extension-management privileges.
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
    _ensure_operator_roles(connection, operator_password)
    quoted_app_role = connection.dialect.identifier_preparer.quote(app_role)
    connection.execute(sa.text("GRANT USAGE, CREATE ON SCHEMA public TO shanaya_knowledge_owner"))
    connection.execute(sa.text(f"GRANT USAGE ON SCHEMA public TO {quoted_app_role}"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    try:
        op.create_table(
            "knowledge_sources",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("title", sa.String(300), nullable=False),
            sa.Column("author_or_publisher", sa.String(300), nullable=False),
            sa.Column("provenance_uri", sa.String(1000), nullable=False),
            sa.Column("original_edition", sa.String(300)),
            sa.Column("translator", sa.String(300)),
            sa.Column("translation_rights_status", sa.String(20), nullable=False, server_default="unknown"),
            sa.Column("translation_rights_evidence_uri", sa.String(1000)),
            sa.Column("license_identifier", sa.String(160)),
            sa.Column("license_evidence_uri", sa.String(1000)),
            sa.Column("commercial_reuse_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("embedding_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("retrieval_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("rights_status", sa.String(16), nullable=False, server_default="proposed"),
            sa.Column("rights_reviewed_at", sa.DateTime(timezone=True)),
            sa.Column("next_review_at", sa.DateTime(timezone=True)),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("rights_status IN ('proposed','approved','rejected')", name="ck_knowledge_source_rights_status"),
            sa.CheckConstraint(
                "rights_status != 'approved' OR (license_identifier IS NOT NULL "
                "AND license_evidence_uri IS NOT NULL AND commercial_reuse_allowed "
                "AND embedding_allowed AND retrieval_allowed AND rights_reviewed_at IS NOT NULL "
                "AND translation_rights_status IN ('approved','not_applicable') "
                "AND (translation_rights_status != 'approved' OR translation_rights_evidence_uri IS NOT NULL))",
                name="ck_knowledge_source_approved_rights_complete",
            ),
            sa.CheckConstraint(
                "translation_rights_status IN ('unknown','approved','not_applicable','rejected')",
                name="ck_knowledge_translation_rights_status",
            ),
        )
        op.create_table(
            "knowledge_documents",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("source_id", sa.Uuid(), sa.ForeignKey("knowledge_sources.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("external_key", sa.String(300), nullable=False),
            sa.Column("title", sa.String(500), nullable=False),
            sa.Column("language", sa.String(12), nullable=False),
            sa.Column("category", sa.String(48), nullable=False),
            sa.Column("content_type", sa.String(32), nullable=False),
            sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
            sa.Column("active_revision_id", sa.Uuid()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("category IN ('romance_communication','playful_banter','deep_connection','literature_cultural_history','creative_fiction','everyday_interests','consent_relationship_education','multilingual_cultural_references')", name="ck_knowledge_document_category"),
            sa.CheckConstraint("content_type IN ('factual_reference','editorial_style_example','fictional_material')", name="ck_knowledge_document_content_type"),
            sa.CheckConstraint("language IN ('en','hi','hinglish','gu','mul')", name="ck_knowledge_document_language"),
            sa.CheckConstraint("status IN ('draft','published','depublished','removed')", name="ck_knowledge_document_status"),
            sa.UniqueConstraint("source_id", "external_key", name="uq_knowledge_document_source_key"),
        )
        op.create_index("ix_knowledge_documents_source_id", "knowledge_documents", ["source_id"])
        op.create_table(
            "knowledge_document_revisions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("document_id", sa.Uuid(), sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("revision_number", sa.Integer(), nullable=False),
            sa.Column("content_sha256", sa.String(64), nullable=False),
            sa.Column("body_text", sa.Text(), nullable=False),
            sa.Column("extractor_version", sa.String(64), nullable=False),
            sa.Column("chunker_version", sa.String(64), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("revision_number > 0", name="ck_knowledge_revision_positive_number"),
            sa.CheckConstraint("length(content_sha256) = 64", name="ck_knowledge_revision_sha256_length"),
            sa.UniqueConstraint("document_id", "revision_number", name="uq_knowledge_revision_number"),
            sa.UniqueConstraint("document_id", "content_sha256", name="uq_knowledge_revision_checksum"),
            sa.UniqueConstraint("id", "document_id", name="uq_knowledge_revision_scope"),
        )
        op.create_foreign_key(
            "fk_knowledge_document_active_revision",
            "knowledge_documents",
            "knowledge_document_revisions",
            ["active_revision_id", "id"],
            ["id", "document_id"],
            deferrable=True,
            initially="DEFERRED",
        )
        op.create_table(
            "knowledge_chunks",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("revision_id", sa.Uuid(), sa.ForeignKey("knowledge_document_revisions.id", ondelete="CASCADE"), nullable=False),
            sa.Column("ordinal", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("content_sha256", sa.String(64), nullable=False),
            sa.Column("search_vector", sa.dialects.postgresql.TSVECTOR(), sa.Computed("to_tsvector('simple', content)", persisted=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("ordinal >= 0", name="ck_knowledge_chunk_nonnegative_ordinal"),
            sa.UniqueConstraint("revision_id", "ordinal", name="uq_knowledge_chunk_ordinal"),
            sa.UniqueConstraint("revision_id", "content_sha256", name="uq_knowledge_chunk_checksum"),
        )
        op.create_index("ix_knowledge_chunk_text_search", "knowledge_chunks", ["search_vector"], postgresql_using="gin")
        op.create_index("ix_knowledge_chunk_revision", "knowledge_chunks", ["revision_id", "ordinal"])
        op.create_table(
            "knowledge_embedding_model_versions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("version", sa.String(100), nullable=False),
            sa.Column("provider", sa.String(80), nullable=False),
            sa.Column("model_name", sa.String(160), nullable=False),
            sa.Column("model_revision", sa.String(96), nullable=False),
            sa.Column("artifact_sha256", sa.String(64)),
            sa.Column("preprocessing_fingerprint", sa.String(64), nullable=False),
            sa.Column("fingerprint_sha256", sa.String(64), nullable=False),
            sa.Column("dimensions", sa.SmallInteger(), nullable=False, server_default="1024"),
            sa.Column("normalization", sa.String(8), nullable=False, server_default="l2"),
            sa.Column("status", sa.String(12), nullable=False, server_default="candidate"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("dimensions = 1024", name="ck_knowledge_embedding_dimensions"),
            sa.CheckConstraint("normalization = 'l2'", name="ck_knowledge_embedding_normalization"),
            sa.CheckConstraint("status IN ('candidate','active','retired','test_only')", name="ck_knowledge_embedding_status"),
            sa.UniqueConstraint("version", name="uq_knowledge_embedding_version"),
            sa.UniqueConstraint("fingerprint_sha256", name="uq_knowledge_embedding_fingerprint"),
        )
        op.create_table(
            "knowledge_chunk_embeddings",
            sa.Column("chunk_id", sa.Uuid(), sa.ForeignKey("knowledge_chunks.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("embedding_version_id", sa.Uuid(), sa.ForeignKey("knowledge_embedding_model_versions.id", ondelete="RESTRICT"), primary_key=True),
            sa.Column("embedding", Vector(1024), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("chunk_id", "embedding_version_id", name="uq_knowledge_chunk_embedding_version"),
        )
        op.create_index("ix_knowledge_embedding_version", "knowledge_chunk_embeddings", ["embedding_version_id"])
        op.create_table(
            "knowledge_ingestion_jobs",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("idempotency_key", sa.String(96), nullable=False),
            sa.Column("document_id", sa.Uuid(), sa.ForeignKey("knowledge_documents.id", ondelete="SET NULL")),
            sa.Column("revision_id", sa.Uuid(), sa.ForeignKey("knowledge_document_revisions.id", ondelete="SET NULL")),
            sa.Column("stage", sa.String(32), nullable=False),
            sa.Column("status", sa.String(12), nullable=False, server_default="queued"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("safe_error_code", sa.String(64)),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("status IN ('queued','running','failed','completed')", name="ck_knowledge_job_status"),
            sa.CheckConstraint("attempts >= 0 AND attempts <= 5", name="ck_knowledge_job_attempts"),
            sa.UniqueConstraint("idempotency_key", name="uq_knowledge_job_idempotency"),
        )
        op.create_table(
            "knowledge_review_events",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("source_id", sa.Uuid(), sa.ForeignKey("knowledge_sources.id", ondelete="SET NULL")),
            sa.Column("document_id", sa.Uuid(), sa.ForeignKey("knowledge_documents.id", ondelete="SET NULL")),
            sa.Column("revision_id", sa.Uuid(), sa.ForeignKey("knowledge_document_revisions.id", ondelete="SET NULL")),
            sa.Column("event_type", sa.String(32), nullable=False),
            sa.Column("reviewer_key", sa.String(120), nullable=False),
            sa.Column("note_code", sa.String(80), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("event_type IN ('rights_approved','rights_rejected','editorial_approved','published','depublished','removed')", name="ck_knowledge_review_event_type"),
        )
        op.create_index("ix_knowledge_review_document_created", "knowledge_review_events", ["document_id", "created_at"])

        # Revisions, chunks, and vectors are append-only. Document state and the
        # active revision pointer may change through reviewed service commands.
        connection.execute(sa.text("""
            CREATE FUNCTION shanaya_reject_knowledge_update() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN
              RAISE EXCEPTION 'knowledge revisions are immutable' USING ERRCODE = '55000';
            END $$
        """))
        for table in ("knowledge_document_revisions", "knowledge_chunks", "knowledge_chunk_embeddings", "knowledge_embedding_model_versions"):
            if table == "knowledge_embedding_model_versions":
                continue
            connection.execute(sa.text(
                f"CREATE TRIGGER reject_update_{table} BEFORE UPDATE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION shanaya_reject_knowledge_update()"
            ))

        # Review history is append-only. Permit only FK nullification performed
        # by ON DELETE SET NULL when a source/document/revision is removed.
        connection.execute(sa.text("""
            CREATE FUNCTION shanaya_protect_knowledge_review_event() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN
              IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'knowledge review events are append-only' USING ERRCODE = '55000';
              END IF;
              IF NEW.event_type IS DISTINCT FROM OLD.event_type
                 OR NEW.reviewer_key IS DISTINCT FROM OLD.reviewer_key
                 OR NEW.note_code IS DISTINCT FROM OLD.note_code
                 OR NEW.created_at IS DISTINCT FROM OLD.created_at
                 OR (NEW.source_id IS DISTINCT FROM OLD.source_id AND NEW.source_id IS NOT NULL)
                 OR (NEW.document_id IS DISTINCT FROM OLD.document_id AND NEW.document_id IS NOT NULL)
                 OR (NEW.revision_id IS DISTINCT FROM OLD.revision_id AND NEW.revision_id IS NOT NULL) THEN
                RAISE EXCEPTION 'knowledge review events are append-only' USING ERRCODE = '55000';
              END IF;
              RETURN NEW;
            END $$
        """))
        connection.execute(sa.text(
            "CREATE TRIGGER protect_knowledge_review_events BEFORE UPDATE OR DELETE ON "
            "knowledge_review_events FOR EACH ROW "
            "EXECUTE FUNCTION shanaya_protect_knowledge_review_event()"
        ))

        connection.execute(sa.text("""
            CREATE FUNCTION shanaya_protect_embedding_identity() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN
              IF NEW.version IS DISTINCT FROM OLD.version
                 OR NEW.provider IS DISTINCT FROM OLD.provider
                 OR NEW.model_name IS DISTINCT FROM OLD.model_name
                 OR NEW.model_revision IS DISTINCT FROM OLD.model_revision
                 OR NEW.artifact_sha256 IS DISTINCT FROM OLD.artifact_sha256
                 OR NEW.preprocessing_fingerprint IS DISTINCT FROM OLD.preprocessing_fingerprint
                 OR NEW.fingerprint_sha256 IS DISTINCT FROM OLD.fingerprint_sha256
                 OR NEW.dimensions IS DISTINCT FROM OLD.dimensions
                 OR NEW.normalization IS DISTINCT FROM OLD.normalization THEN
                RAISE EXCEPTION 'embedding version identity is immutable' USING ERRCODE = '55000';
              END IF;
              RETURN NEW;
            END $$
        """))
        connection.execute(sa.text(
            "CREATE TRIGGER protect_embedding_identity BEFORE UPDATE ON "
            "knowledge_embedding_model_versions FOR EACH ROW "
            "EXECUTE FUNCTION shanaya_protect_embedding_identity()"
        ))

        # This security-barrier view is the API role's only knowledge read path.
        # It makes publication, active revision, source rights and embedding
        # activation eligibility structural, rather than caller conventions.
        connection.execute(sa.text("""
            CREATE VIEW knowledge_published_chunks WITH (security_barrier = true) AS
            SELECT c.id AS chunk_id, c.content AS chunk_content, c.content_sha256 AS chunk_sha256,
                   d.id AS document_id, d.title AS document_title, d.language, d.category,
                   d.content_type, s.id AS source_id, s.title AS source_title,
                   s.author_or_publisher, s.provenance_uri, s.original_edition, s.translator,
                   em.embedding_version_id, mv.version AS embedding_version,
                   em.embedding, c.search_vector
            FROM knowledge_chunks c
            JOIN knowledge_document_revisions r ON r.id = c.revision_id
            JOIN knowledge_documents d ON d.id = r.document_id
            JOIN knowledge_sources s ON s.id = d.source_id
            JOIN knowledge_chunk_embeddings em ON em.chunk_id = c.id
            JOIN knowledge_embedding_model_versions mv ON mv.id = em.embedding_version_id
            WHERE d.status = 'published'
              AND d.active_revision_id = r.id
              AND s.rights_status = 'approved'
              AND s.commercial_reuse_allowed IS TRUE
              AND s.embedding_allowed IS TRUE
              AND s.retrieval_allowed IS TRUE
              AND s.rights_reviewed_at IS NOT NULL
              AND mv.status = 'active'
        """))

        connection.execute(sa.text("RESET ROLE"))
    except Exception:
        # The transaction is rolled back on failure; connection teardown also
        # clears role state. Keep this best-effort reset for successful SQL paths.
        raise

    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    connection.execute(sa.text(
        f'GRANT SELECT ON public."knowledge_published_chunks" TO {quoted_app_role}'
    ))
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text(f"SET ROLE {quoted_app_role}"))


def downgrade():
    connection = op.get_bind()
    app_role, _ = _role_names()
    quoted_app_role = connection.dialect.identifier_preparer.quote(app_role)
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text(f"REVOKE SELECT ON public.knowledge_published_chunks FROM {quoted_app_role}"))
    connection.execute(sa.text("DROP VIEW knowledge_published_chunks"))
    op.drop_constraint(
        "fk_knowledge_document_active_revision", "knowledge_documents", type_="foreignkey"
    )
    for table in (
        "knowledge_review_events", "knowledge_ingestion_jobs", "knowledge_chunk_embeddings",
        "knowledge_chunks", "knowledge_document_revisions", "knowledge_documents",
        "knowledge_embedding_model_versions", "knowledge_sources",
    ):
        op.drop_table(table)
    connection.execute(sa.text("DROP FUNCTION IF EXISTS shanaya_reject_knowledge_update()"))
    connection.execute(sa.text("DROP FUNCTION IF EXISTS shanaya_protect_embedding_identity()"))
    connection.execute(sa.text("DROP FUNCTION IF EXISTS shanaya_protect_knowledge_review_event()"))
    connection.execute(sa.text("DROP EXTENSION IF EXISTS vector"))
    connection.execute(sa.text(f"SET ROLE {quoted_app_role}"))
