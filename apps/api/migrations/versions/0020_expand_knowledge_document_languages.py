"""Expand knowledge_documents.language constraint for additional Indian and global languages.

Revision ID: 0020_expand_knowledge_document_languages
Revises: 0019_expand_user_languages
"""

from alembic import context, op
import sqlalchemy as sa

revision = "0020_expand_knowledge_langs"
down_revision = "0019_expand_user_languages"
branch_labels = None
depends_on = None

_OLD_LANGS = "('en','hi','hi-Latn','hinglish','gu','gu-Latn','mul')"
_NEW_LANGS = (
    "('en','hi','hi-Latn','hinglish','gu','gu-Latn',"
    "'mr','pa','bn','ta','te','ur','es','fr','de','pt','ar','mul')"
)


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
    connection.execute(sa.text(f"""
        ALTER TABLE knowledge_documents
        DROP CONSTRAINT ck_knowledge_document_language,
        ADD CONSTRAINT ck_knowledge_document_language
        CHECK (language IN {_NEW_LANGS});
    """))
    connection.execute(sa.text("RESET ROLE"))
    if app_role:
        connection.execute(sa.text(f"SET ROLE {app_role}"))


def downgrade():
    connection = op.get_bind()
    app_role = _app_role(connection)
    connection.execute(sa.text("RESET ROLE"))
    connection.execute(sa.text("SET ROLE shanaya_knowledge_owner"))
    connection.execute(sa.text(
        f"UPDATE knowledge_documents SET language = 'mul' WHERE language NOT IN {_OLD_LANGS};"
    ))
    connection.execute(sa.text(f"""
        ALTER TABLE knowledge_documents
        DROP CONSTRAINT ck_knowledge_document_language,
        ADD CONSTRAINT ck_knowledge_document_language
        CHECK (language IN {_OLD_LANGS});
    """))
    connection.execute(sa.text("RESET ROLE"))
    if app_role:
        connection.execute(sa.text(f"SET ROLE {app_role}"))
