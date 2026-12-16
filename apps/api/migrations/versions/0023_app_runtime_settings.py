"""Add app_runtime_settings table for Admin-managed runtime config and encrypted API keys.

Revision ID: 0023_app_runtime_settings
Revises: 0022_seo_page_configs
"""

from __future__ import annotations

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0023_app_runtime_settings"
down_revision = "0022_seo_page_configs"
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

    if not connection.scalar(sa.text("SELECT to_regclass('public.app_runtime_settings')")):
        op.create_table(
            "app_runtime_settings",
            sa.Column("key", sa.VARCHAR(80), primary_key=True),
            sa.Column("category", sa.VARCHAR(40), nullable=False),
            sa.Column("value_json", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("encrypted_value", sa.TEXT(), nullable=True),
            sa.Column("is_secret", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
            sa.Column(
                "updated_by_admin_id",
                sa.Uuid(),
                sa.ForeignKey("admin_users.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        op.create_index("ix_app_runtime_settings_category", "app_runtime_settings", ["category"])


def downgrade():
    op.execute(sa.text("DROP TABLE IF EXISTS app_runtime_settings"))
