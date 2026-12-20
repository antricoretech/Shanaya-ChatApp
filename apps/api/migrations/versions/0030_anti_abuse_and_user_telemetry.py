"""Add anti-abuse user telemetry columns and user_security_events table.

Revision ID: 0030_anti_abuse_telemetry
Revises: 0029_reconcile_v2_indexes
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0030_anti_abuse_telemetry"
down_revision = "0029_reconcile_v2_indexes"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("canonical_email", sa.String(length=320), nullable=True))
    op.add_column("users", sa.Column("signup_ip_hash", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("signup_device_hash", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("last_ip_hash", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("last_device_hash", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("risk_score", sa.Integer(), server_default="0", nullable=False))
    op.add_column("users", sa.Column("bonus_frozen", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("users", sa.Column("abuse_notes", sa.String(length=500), nullable=True))

    op.create_index("ix_users_canonical_email", "users", ["canonical_email"], unique=False)
    op.create_index("ix_users_signup_ip_hash", "users", ["signup_ip_hash"], unique=False)
    op.create_index("ix_users_signup_device_hash", "users", ["signup_device_hash"], unique=False)

    op.create_table(
        "user_security_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("device_hash", sa.String(length=64), nullable=True),
        sa.Column("risk_delta", sa.Integer(), server_default="0", nullable=False),
        sa.Column("details_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_security_events_user_id", "user_security_events", ["user_id"], unique=False)
    op.create_index("ix_user_security_events_event_type", "user_security_events", ["event_type"], unique=False)
    op.create_index("ix_user_security_events_ip_hash", "user_security_events", ["ip_hash"], unique=False)
    op.create_index("ix_user_security_events_device_hash", "user_security_events", ["device_hash"], unique=False)
    op.create_index("ix_user_security_events_created_at", "user_security_events", ["created_at"], unique=False)


def downgrade():
    op.drop_index("ix_user_security_events_created_at", table_name="user_security_events")
    op.drop_index("ix_user_security_events_device_hash", table_name="user_security_events")
    op.drop_index("ix_user_security_events_ip_hash", table_name="user_security_events")
    op.drop_index("ix_user_security_events_event_type", table_name="user_security_events")
    op.drop_index("ix_user_security_events_user_id", table_name="user_security_events")
    op.drop_table("user_security_events")

    op.drop_index("ix_users_signup_device_hash", table_name="users")
    op.drop_index("ix_users_signup_ip_hash", table_name="users")
    op.drop_index("ix_users_canonical_email", table_name="users")

    op.drop_column("users", "abuse_notes")
    op.drop_column("users", "bonus_frozen")
    op.drop_column("users", "risk_score")
    op.drop_column("users", "last_seen_at")
    op.drop_column("users", "last_device_hash")
    op.drop_column("users", "last_ip_hash")
    op.drop_column("users", "signup_device_hash")
    op.drop_column("users", "signup_ip_hash")
    op.drop_column("users", "canonical_email")
