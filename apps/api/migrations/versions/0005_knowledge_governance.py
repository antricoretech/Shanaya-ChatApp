"""Granular source permissions and revision-scoped editorial metadata.

Revision ID: 0005_knowledge_governance
Revises: 0004_knowledge_base
"""

from alembic import context, op
import sqlalchemy as sa

revision = "0005_knowledge_governance"
down_revision = "0004_knowledge_base"
branch_labels = None
depends_on = None


def _role_names():
    config = context.get_context().config
    app_role = config.attributes.get("knowledge_application_role")
    if not app_role or not isinstance(app_role, str):
        raise RuntimeError("Configured application database role is required for knowledge migration")
    return app_role


def upgrade():
    connection = op.get_bind()
    app_role = _role_names()
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    try:
        op.drop_constraint("uq_knowledge_revision_checksum", "knowledge_document_revisions", type_="unique")
        for name, type_ in (
            ("title", sa.String(500)),
            ("language", sa.String(12)),
            ("category", sa.String(48)),
            ("content_type", sa.String(32)),
        ):
            op.add_column("knowledge_document_revisions", sa.Column(name, type_, nullable=True))

        # The existing immutability trigger is temporarily removed only while
        # initializing immutable metadata snapshots for pre-existing revisions.
        connection.execute(sa.text(
            "DROP TRIGGER reject_update_knowledge_document_revisions ON knowledge_document_revisions"
        ))
        connection.execute(sa.text("""
            UPDATE knowledge_document_revisions r
            SET title = d.title, language = d.language,
                category = d.category, content_type = d.content_type
            FROM knowledge_documents d
            WHERE d.id = r.document_id
        """))
        for name in ("title", "language", "category", "content_type"):
            op.alter_column("knowledge_document_revisions", name, nullable=False)
        connection.execute(sa.text(
            "CREATE TRIGGER reject_update_knowledge_document_revisions "
            "BEFORE UPDATE ON knowledge_document_revisions "
            "FOR EACH ROW EXECUTE FUNCTION shanaya_reject_knowledge_update()"
        ))

        op.create_table(
            "knowledge_source_permission_reviews",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("source_id", sa.Uuid(), sa.ForeignKey("knowledge_sources.id", ondelete="CASCADE"), nullable=False),
            sa.Column("permission_code", sa.String(32), nullable=False),
            sa.Column("decision", sa.String(20), nullable=False),
            sa.Column("evidence_uri", sa.String(1000), nullable=False),
            sa.Column("reviewer_key", sa.String(120), nullable=False),
            sa.Column("note_code", sa.String(80), nullable=False),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "permission_code IN ('commercial_use','embedding','retrieval','translation_derivative')",
                name="ck_knowledge_permission_code",
            ),
            sa.CheckConstraint(
                "decision IN ('approved','rejected','not_applicable')",
                name="ck_knowledge_permission_decision",
            ),
            sa.CheckConstraint(
                "(permission_code = 'translation_derivative') OR decision != 'not_applicable'",
                name="ck_knowledge_permission_not_applicable",
            ),
            sa.UniqueConstraint("id", "source_id", name="uq_knowledge_permission_review_scope"),
        )
        op.create_index(
            "ix_knowledge_permission_latest",
            "knowledge_source_permission_reviews",
            ["source_id", "permission_code", "reviewed_at", "id"],
        )
        connection.execute(sa.text("""
            CREATE FUNCTION shanaya_protect_source_permission_review() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN
              RAISE EXCEPTION 'source permission reviews are append-only' USING ERRCODE = '55000';
            END $$
        """))
        connection.execute(sa.text(
            "CREATE TRIGGER protect_source_permission_review BEFORE UPDATE OR DELETE "
            "ON knowledge_source_permission_reviews FOR EACH ROW "
            "EXECUTE FUNCTION shanaya_protect_source_permission_review()"
        ))

        # Legacy approvals do not migrate into the granular decision history.
        # Their existing rights_status and flags cannot satisfy the new view.
        connection.execute(sa.text("""
            CREATE OR REPLACE VIEW knowledge_published_chunks WITH (security_barrier = true) AS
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
        quoted_app_role = connection.dialect.identifier_preparer.quote(app_role)
        connection.execute(sa.text(f'GRANT SELECT ON public."knowledge_published_chunks" TO {quoted_app_role}'))
        connection.execute(sa.text("RESET ROLE"))
        connection.execute(sa.text(f"SET ROLE {quoted_app_role}"))
    except Exception:
        raise


def downgrade():
    connection = op.get_bind()
    app_role = _role_names()
    quoted_app_role = connection.dialect.identifier_preparer.quote(app_role)
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    connection.execute(sa.text(f'REVOKE SELECT ON public."knowledge_published_chunks" FROM {quoted_app_role}'))
    connection.execute(sa.text("""
        CREATE OR REPLACE VIEW knowledge_published_chunks WITH (security_barrier = true) AS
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
        WHERE d.status = 'published' AND d.active_revision_id = r.id
          AND s.rights_status = 'approved' AND s.commercial_reuse_allowed IS TRUE
          AND s.embedding_allowed IS TRUE AND s.retrieval_allowed IS TRUE
          AND s.rights_reviewed_at IS NOT NULL AND mv.status = 'active'
    """))
    connection.execute(sa.text(f'GRANT SELECT ON public."knowledge_published_chunks" TO {quoted_app_role}'))
    connection.execute(sa.text("DROP TRIGGER protect_source_permission_review ON knowledge_source_permission_reviews"))
    connection.execute(sa.text("DROP FUNCTION shanaya_protect_source_permission_review()"))
    op.drop_table("knowledge_source_permission_reviews")
    for name in ("title", "language", "category", "content_type"):
        op.drop_column("knowledge_document_revisions", name)
    op.create_unique_constraint(
        "uq_knowledge_revision_checksum", "knowledge_document_revisions", ["document_id", "content_sha256"]
    )
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text(f"SET ROLE {quoted_app_role}"))
