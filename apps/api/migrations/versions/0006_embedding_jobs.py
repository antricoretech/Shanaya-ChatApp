"""Versioned embedding identities and fenced asynchronous ingestion jobs.

Revision ID: 0006_embedding_jobs
Revises: 0005_knowledge_governance
"""

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006_embedding_jobs"
down_revision = "0005_knowledge_governance"
branch_labels = None
depends_on = None


def _app_role():
    role = context.get_context().config.attributes.get("knowledge_application_role")
    if not role or not isinstance(role, str):
        raise RuntimeError("Configured application database role is required for knowledge migration")
    return role


def upgrade():
    connection = op.get_bind()
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    op.add_column("knowledge_embedding_model_versions", sa.Column("artifact_hashes", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column("knowledge_embedding_model_versions", sa.Column("tokenizer_version", sa.String(100), nullable=False, server_default="unrecorded"))
    op.add_column("knowledge_embedding_model_versions", sa.Column("library_versions", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column("knowledge_embedding_model_versions", sa.Column("query_format", sa.String(500), nullable=False, server_default="unrecorded"))
    op.add_column("knowledge_embedding_model_versions", sa.Column("document_format", sa.String(500), nullable=False, server_default="unrecorded"))
    op.add_column("knowledge_embedding_model_versions", sa.Column("pooling", sa.String(100), nullable=False, server_default="unrecorded"))
    op.add_column("knowledge_embedding_model_versions", sa.Column("similarity_metric", sa.String(30), nullable=False, server_default="cosine"))
    op.add_column("knowledge_embedding_model_versions", sa.Column("runtime_config", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column("knowledge_embedding_model_versions", sa.Column("status_before_task0061", sa.String(12), nullable=True))
    op.create_check_constraint(
        "ck_knowledge_embedding_similarity", "knowledge_embedding_model_versions",
        "similarity_metric = 'cosine'",
    )

    op.drop_constraint("ck_knowledge_embedding_status", "knowledge_embedding_model_versions", type_="check")
    # A pre-migration version cannot meet the new identity requirements. Keep
    # its rows for rollback/audit, but make it ineligible for production use.
    connection.execute(sa.text("""
        UPDATE knowledge_embedding_model_versions
        SET status_before_task0061=status
    """))
    connection.execute(sa.text("UPDATE knowledge_embedding_model_versions SET status='test_only' WHERE status='active'"))
    op.create_check_constraint(
        "ck_knowledge_embedding_status", "knowledge_embedding_model_versions",
        "status IN ('candidate','active','retired','test_only')",
    )
    op.create_index(
        "uq_knowledge_embedding_single_active", "knowledge_embedding_model_versions",
        ["status"], unique=True, postgresql_where=sa.text("status = 'active'"),
    )
    connection.execute(sa.text("""
        CREATE OR REPLACE FUNCTION shanaya_protect_embedding_identity() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN
          IF NEW.version IS DISTINCT FROM OLD.version
             OR NEW.provider IS DISTINCT FROM OLD.provider
             OR NEW.model_name IS DISTINCT FROM OLD.model_name
             OR NEW.model_revision IS DISTINCT FROM OLD.model_revision
             OR NEW.artifact_sha256 IS DISTINCT FROM OLD.artifact_sha256
             OR NEW.artifact_hashes IS DISTINCT FROM OLD.artifact_hashes
             OR NEW.tokenizer_version IS DISTINCT FROM OLD.tokenizer_version
             OR NEW.library_versions IS DISTINCT FROM OLD.library_versions
             OR NEW.query_format IS DISTINCT FROM OLD.query_format
             OR NEW.document_format IS DISTINCT FROM OLD.document_format
             OR NEW.pooling IS DISTINCT FROM OLD.pooling
             OR NEW.similarity_metric IS DISTINCT FROM OLD.similarity_metric
             OR NEW.runtime_config IS DISTINCT FROM OLD.runtime_config
             OR NEW.preprocessing_fingerprint IS DISTINCT FROM OLD.preprocessing_fingerprint
             OR NEW.fingerprint_sha256 IS DISTINCT FROM OLD.fingerprint_sha256
             OR NEW.dimensions IS DISTINCT FROM OLD.dimensions
             OR NEW.normalization IS DISTINCT FROM OLD.normalization THEN
            RAISE EXCEPTION 'embedding version identity is immutable' USING ERRCODE = '55000';
          END IF;
          RETURN NEW;
        END $$
    """))

    op.drop_constraint("ck_knowledge_job_status", "knowledge_ingestion_jobs", type_="check")
    op.create_check_constraint(
        "ck_knowledge_job_status", "knowledge_ingestion_jobs",
        "status IN ('queued','running','failed','completed','cancelled')",
    )
    op.add_column("knowledge_ingestion_jobs", sa.Column(
        "embedding_version_id", sa.Uuid(),
        sa.ForeignKey("knowledge_embedding_model_versions.id", ondelete="RESTRICT"), nullable=True,
    ))
    op.add_column("knowledge_ingestion_jobs", sa.Column("worker_id", sa.String(120), nullable=True))
    op.add_column("knowledge_ingestion_jobs", sa.Column("lease_token", sa.Uuid(), nullable=True))
    op.add_column("knowledge_ingestion_jobs", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("knowledge_ingestion_jobs", sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True))
    connection.execute(sa.text("""
        UPDATE knowledge_ingestion_jobs
        SET status='failed', safe_error_code='legacy_job_missing_embedding_identity', updated_at=now()
        WHERE status IN ('queued','running')
    """))
    op.create_check_constraint(
        "ck_knowledge_job_fence", "knowledge_ingestion_jobs",
        "(status != 'running') OR (worker_id IS NOT NULL AND lease_token IS NOT NULL AND lease_expires_at IS NOT NULL AND embedding_version_id IS NOT NULL)",
    )
    op.create_index(
        "ix_knowledge_job_claim", "knowledge_ingestion_jobs",
        ["stage", "status", "lease_expires_at", "created_at"],
    )
    connection.execute(sa.text("""
        CREATE VIEW knowledge_active_embedding_versions WITH (security_barrier = true) AS
        SELECT version, fingerprint_sha256, dimensions, normalization, similarity_metric
        FROM knowledge_embedding_model_versions
        WHERE status='active'
    """))
    role = connection.dialect.identifier_preparer.quote(_app_role())
    connection.execute(sa.text(f'GRANT SELECT ON public."knowledge_active_embedding_versions" TO {role}'))
    role = connection.dialect.identifier_preparer.quote(_app_role())
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text(f"SET ROLE {role}"))


def downgrade():
    connection = op.get_bind()
    role = connection.dialect.identifier_preparer.quote(_app_role())
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    connection.execute(sa.text(f'REVOKE SELECT ON public."knowledge_active_embedding_versions" FROM {role}'))
    connection.execute(sa.text("DROP VIEW knowledge_active_embedding_versions"))
    op.drop_index("uq_knowledge_embedding_single_active", table_name="knowledge_embedding_model_versions")
    op.drop_index("ix_knowledge_job_claim", table_name="knowledge_ingestion_jobs")
    op.drop_constraint("ck_knowledge_job_fence", "knowledge_ingestion_jobs", type_="check")
    op.drop_column("knowledge_ingestion_jobs", "cancel_requested_at")
    op.drop_column("knowledge_ingestion_jobs", "lease_expires_at")
    op.drop_column("knowledge_ingestion_jobs", "lease_token")
    op.drop_column("knowledge_ingestion_jobs", "worker_id")
    op.drop_column("knowledge_ingestion_jobs", "embedding_version_id")
    op.drop_constraint("ck_knowledge_job_status", "knowledge_ingestion_jobs", type_="check")
    op.create_check_constraint(
        "ck_knowledge_job_status", "knowledge_ingestion_jobs",
        "status IN ('queued','running','failed','completed')",
    )
    connection.execute(sa.text("""
        CREATE OR REPLACE FUNCTION shanaya_protect_embedding_identity() RETURNS trigger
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
    op.drop_constraint("ck_knowledge_embedding_status", "knowledge_embedding_model_versions", type_="check")
    connection.execute(sa.text("UPDATE knowledge_embedding_model_versions SET status='test_only'"))
    connection.execute(sa.text("""
        UPDATE knowledge_embedding_model_versions
        SET status=status_before_task0061
        WHERE status_before_task0061 IS NOT NULL
    """))
    # Versions registered under the new identity rules cannot remain in the
    # older schema's status set. Keep them as inactive candidates on rollback.
    connection.execute(sa.text("""
        UPDATE knowledge_embedding_model_versions
        SET status='candidate'
        WHERE status_before_task0061 IS NULL
    """))
    op.create_check_constraint(
        "ck_knowledge_embedding_status", "knowledge_embedding_model_versions",
        "status IN ('candidate','active','retired')",
    )
    op.drop_column("knowledge_embedding_model_versions", "status_before_task0061")
    op.drop_column("knowledge_embedding_model_versions", "runtime_config")
    op.drop_constraint("ck_knowledge_embedding_similarity", "knowledge_embedding_model_versions", type_="check")
    op.drop_column("knowledge_embedding_model_versions", "similarity_metric")
    op.drop_column("knowledge_embedding_model_versions", "pooling")
    op.drop_column("knowledge_embedding_model_versions", "document_format")
    op.drop_column("knowledge_embedding_model_versions", "query_format")
    op.drop_column("knowledge_embedding_model_versions", "library_versions")
    op.drop_column("knowledge_embedding_model_versions", "tokenizer_version")
    op.drop_column("knowledge_embedding_model_versions", "artifact_hashes")
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text(f"SET ROLE {role}"))
