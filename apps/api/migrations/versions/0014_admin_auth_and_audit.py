"""Create admin_users, admin_sessions, and admin_audit_logs tables for Shanaya Admin V1.

Revision ID: 0014_admin_auth_and_audit
Revises: 0013_expand_knowledge_languages
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0014_admin_auth_and_audit"
down_revision = "0013_expand_knowledge_languages"
branch_labels = None
depends_on = None


def upgrade():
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
    op.drop_index("ix_admin_audit_logs_action", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_logs_created_at", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_logs_user_id", table_name="admin_audit_logs")
    op.drop_table("admin_audit_logs")

    op.drop_index("ix_admin_sessions_user_id", table_name="admin_sessions")
    op.drop_index("ix_admin_sessions_token_hash", table_name="admin_sessions")
    op.drop_table("admin_sessions")

    op.drop_index("ix_admin_users_email_normalized", table_name="admin_users")
    op.drop_table("admin_users")
