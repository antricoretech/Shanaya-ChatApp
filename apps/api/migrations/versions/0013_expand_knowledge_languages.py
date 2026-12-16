"""Expand knowledge document languages to include Romanized variants (hi-Latn, gu-Latn).

Revision ID: 0013_expand_knowledge_languages
Revises: 0012_private_memory_semantic
"""

from alembic import context, op
import sqlalchemy as sa

revision = "0013_expand_knowledge_languages"
down_revision = "0012_private_memory_semantic"
branch_labels = None
depends_on = None


def _app_role(connection):
    role = context.get_context().config.attributes.get("knowledge_application_role")
    if role and isinstance(role, str):
        return connection.dialect.identifier_preparer.quote(role)
    return None


def upgrade():
    connection = op.get_bind()
    app_role = _app_role(connection)
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    connection.execute(sa.text("""
        ALTER TABLE knowledge_documents
        DROP CONSTRAINT ck_knowledge_document_language,
        ADD CONSTRAINT ck_knowledge_document_language
        CHECK (language IN ('en', 'hi', 'hi-Latn', 'hinglish', 'gu', 'gu-Latn', 'mul'));
    """))
    connection.execute(sa.text("RESET ROLE"))
    if app_role:
        connection.execute(sa.text(f"SET ROLE {app_role}"))


def downgrade():
    connection = op.get_bind()
    app_role = _app_role(connection)
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    # Non-destructive safety check:
    # Refuse downgrade if any Romanized variant documents exist in the table.
    count = connection.execute(sa.text("""
        SELECT count(*) FROM knowledge_documents WHERE language IN ('hi-Latn', 'gu-Latn')
    """)).scalar()
    if count and count > 0:
        raise RuntimeError(
            f"Refusing downgrade: {count} document(s) have Romanized language codes ('hi-Latn', 'gu-Latn'). "
            "Archive or remove these variants manually before downgrade to prevent data loss."
        )
    connection.execute(sa.text("""
        ALTER TABLE knowledge_documents
        DROP CONSTRAINT ck_knowledge_document_language,
        ADD CONSTRAINT ck_knowledge_document_language
        CHECK (language IN ('en', 'hi', 'hinglish', 'gu', 'mul'));
    """))
    connection.execute(sa.text("RESET ROLE"))
    if app_role:
        connection.execute(sa.text(f"SET ROLE {app_role}"))
