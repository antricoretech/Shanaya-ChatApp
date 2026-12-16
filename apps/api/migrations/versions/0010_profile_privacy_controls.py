"""Add profile preferences and private deletion status tracking.

Revision ID: 0010_profile_privacy_controls
Revises: 0009_membership_entitlements
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_profile_privacy_controls"
down_revision = "0009_membership_entitlements"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user_preferences", sa.Column(
        "default_conversation_mode", sa.String(20), nullable=False, server_default="auto"))
    op.add_column("user_preferences", sa.Column(
        "language_preference", sa.String(12), nullable=False, server_default="auto"))
    op.create_check_constraint(
        "ck_user_preferences_mode", "user_preferences",
        "default_conversation_mode IN ('auto','romantic','playful','deep_connection')")
    op.create_check_constraint(
        "ck_user_preferences_language", "user_preferences",
        "language_preference IN ('auto','english','hindi','hinglish','gujarati')")
    op.create_table(
        "account_deletion_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(12), nullable=False, server_default="pending"),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending','completed')", name="ck_account_deletion_status"),
    )
    op.create_index("ix_account_deletion_requests_user_id", "account_deletion_requests", ["user_id"])
    op.create_index("ix_account_deletion_expiry", "account_deletion_requests", ["expires_at"])


def downgrade():
    op.drop_index("ix_account_deletion_expiry", table_name="account_deletion_requests")
    op.drop_index("ix_account_deletion_requests_user_id", table_name="account_deletion_requests")
    op.drop_table("account_deletion_requests")
    op.drop_constraint("ck_user_preferences_language", "user_preferences", type_="check")
    op.drop_constraint("ck_user_preferences_mode", "user_preferences", type_="check")
    op.drop_column("user_preferences", "language_preference")
    op.drop_column("user_preferences", "default_conversation_mode")
