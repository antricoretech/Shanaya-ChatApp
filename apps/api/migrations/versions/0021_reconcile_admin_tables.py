"""Reconcile missing Admin V1 tables (admin_users, admin_sessions, admin_audit_logs).

Revision ID: 0021_reconcile_admin_tables
Revises: 0020_expand_knowledge_langs
"""

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0021_reconcile_admin_tables"
down_revision = "0020_expand_knowledge_langs"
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

    if not connection.scalar(sa.text("SELECT to_regclass('public.admin_users')")):
        op.create_table(
            "admin_users",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("email", sa.VARCHAR(320), nullable=False, unique=True),
            sa.Column("email_normalized", sa.VARCHAR(320), nullable=False),
            sa.Column("display_name", sa.VARCHAR(80), nullable=False),
            sa.Column("password_hash", sa.TEXT(), nullable=False),
            sa.Column("role", sa.VARCHAR(30), nullable=False),
            sa.Column("status", sa.VARCHAR(25), nullable=False, server_default="active"),
            sa.Column("mfa_secret", sa.TEXT(), nullable=True),
            sa.Column("mfa_enabled", sa.BOOLEAN(), nullable=False, server_default=sa.text("false")),
            sa.Column("mfa_recovery_codes", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
            sa.Column("failed_login_attempts", sa.INTEGER(), nullable=False, server_default=sa.text("0")),
            sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "role IN ('super_admin', 'content_editor', 'support_operator', 'auditor')",
                name="ck_admin_user_role",
            ),
            sa.CheckConstraint(
                "status IN ('active', 'suspended', 'pending_mfa')",
                name="ck_admin_user_status",
            ),
        )
        op.create_index("ix_admin_users_email_normalized", "admin_users", ["email_normalized"], unique=True)

    if not connection.scalar(sa.text("SELECT to_regclass('public.admin_sessions')")):
        op.create_table(
            "admin_sessions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("admin_user_id", sa.Uuid(), sa.ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("session_token_hash", sa.VARCHAR(64), nullable=False, unique=True),
            sa.Column("role", sa.VARCHAR(30), nullable=False),
            sa.Column("csrf_token", sa.VARCHAR(64), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ip_address", sa.VARCHAR(45), nullable=True),
            sa.Column("user_agent", sa.VARCHAR(255), nullable=True),
        )
        op.create_index("ix_admin_sessions_token_hash", "admin_sessions", ["session_token_hash"])
        op.create_index("ix_admin_sessions_user_id", "admin_sessions", ["admin_user_id"])

    if not connection.scalar(sa.text("SELECT to_regclass('public.admin_audit_logs')")):
        op.create_table(
            "admin_audit_logs",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("admin_user_id", sa.Uuid(), sa.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("admin_email", sa.VARCHAR(320), nullable=False),
            sa.Column("role", sa.VARCHAR(30), nullable=False),
            sa.Column("action", sa.VARCHAR(80), nullable=False),
            sa.Column("resource_type", sa.VARCHAR(50), nullable=False),
            sa.Column("resource_id", sa.VARCHAR(120), nullable=True),
            sa.Column("details", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("ip_address", sa.VARCHAR(45), nullable=True),
            sa.Column("user_agent", sa.VARCHAR(255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_admin_audit_logs_user_id", "admin_audit_logs", ["admin_user_id"])
        op.create_index("ix_admin_audit_logs_created_at", "admin_audit_logs", ["created_at"])
        op.create_index("ix_admin_audit_logs_action", "admin_audit_logs", ["action"])


def downgrade():
    pass
