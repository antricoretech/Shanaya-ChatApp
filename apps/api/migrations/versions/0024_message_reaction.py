"""Add nullable reaction column to messages table for DB-persisted chat reactions.

Revision ID: 0024_message_reaction
Revises: 0023_app_runtime_settings
"""

from __future__ import annotations

from alembic import context, op
import sqlalchemy as sa

revision = "0024_message_reaction"
down_revision = "0023_app_runtime_settings"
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
    if app_role:
        connection.execute(sa.text(f"SET ROLE {app_role}"))

    cols = {c["name"] for c in sa.inspect(connection).get_columns("messages")}
    if "reaction" not in cols:
        op.add_column("messages", sa.Column("reaction", sa.VARCHAR(16), nullable=True))


def downgrade():
    connection = op.get_bind()
    cols = {c["name"] for c in sa.inspect(connection).get_columns("messages")}
    if "reaction" in cols:
        op.drop_column("messages", "reaction")
