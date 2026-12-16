"""Persist privacy-minimal generation retrieval decisions.

Revision ID: 0007_retrieval_snapshots
Revises: 0006_embedding_jobs
"""

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007_retrieval_snapshots"
down_revision = "0006_embedding_jobs"
branch_labels = None
depends_on = None


def _role():
    role = context.get_context().config.attributes.get("knowledge_application_role")
    if not role or not isinstance(role, str):
        raise RuntimeError("Configured application database role is required for knowledge migration")
    return role


def upgrade():
    connection = op.get_bind()
    op.add_column("generations", sa.Column("retrieval_policy_version", sa.String(40), nullable=True))
    op.add_column("generations", sa.Column("retrieval_snapshot", JSONB(), nullable=True))

    app_role = connection.dialect.identifier_preparer.quote(_role())
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    connection.execute(sa.text("DROP VIEW knowledge_published_chunks"))
    connection.execute(sa.text("""
        CREATE VIEW knowledge_published_chunks WITH (security_barrier = true) AS
        SELECT c.id AS chunk_id, c.revision_id, c.content AS chunk_content,
               c.content_sha256 AS chunk_sha256,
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
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='commercial_use'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='embedding'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='retrieval'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='translation_derivative'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1) IN ('approved','not_applicable')
    """))
    connection.execute(sa.text(
        f'GRANT SELECT ON public."knowledge_published_chunks" TO {app_role}'
    ))
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text(f"SET ROLE {app_role}"))


def downgrade():
    connection = op.get_bind()
    app_role = connection.dialect.identifier_preparer.quote(_role())
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    connection.execute(sa.text(f'REVOKE SELECT ON public."knowledge_published_chunks" FROM {app_role}'))
    connection.execute(sa.text("DROP VIEW knowledge_published_chunks"))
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
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='commercial_use'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='embedding'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='retrieval'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='translation_derivative'
               ORDER BY p.reviewed_at DESC, p.id DESC LIMIT 1) IN ('approved','not_applicable')
    """))
    connection.execute(sa.text(
        f'GRANT SELECT ON public."knowledge_published_chunks" TO {app_role}'
    ))
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text(f"SET ROLE {app_role}"))
    op.drop_column("generations", "retrieval_snapshot")
    op.drop_column("generations", "retrieval_policy_version")
