"""Add local subscriptions, simulator ledger, and media access history.

Revision ID: 0009_membership_entitlements
Revises: 0008_local_catalog
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_membership_entitlements"
down_revision = "0008_local_catalog"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "membership_subscriptions",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("plan_code", sa.String(20), nullable=False, server_default="free"),
        sa.Column("status", sa.String(12), nullable=False, server_default="active"),
        sa.Column("payment_status", sa.String(24), nullable=False, server_default="not_required"),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("plan_code IN ('free','premium','premium_plus')", name="ck_membership_plan"),
        sa.CheckConstraint("status IN ('active','past_due','cancelled','expired')", name="ck_membership_status"),
        sa.CheckConstraint("payment_status IN ('not_required','simulated_success','simulated_failure')", name="ck_membership_payment_status"),
        sa.CheckConstraint("current_period_end > current_period_start", name="ck_membership_period"),
    )
    op.execute("""
        INSERT INTO membership_subscriptions
          (user_id, plan_code, status, payment_status, current_period_start, current_period_end, cancel_at_period_end, updated_at)
        SELECT id, 'free', 'active', 'not_required', now(), now() + interval '30 days', false, now()
        FROM users WHERE status = 'active'
    """)
    op.create_table(
        "membership_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_event_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("from_plan", sa.String(20)),
        sa.Column("to_plan", sa.String(20)),
        sa.Column("payment_status", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "client_event_id", name="uq_membership_event_idempotency"),
        sa.CheckConstraint("event_type IN ('simulated_checkout','simulated_payment_failure','simulated_payment_success','cancel_scheduled','expired')", name="ck_membership_event_type"),
    )
    op.create_index("ix_membership_events_owner_id", "membership_events", ["owner_id"])
    op.create_table(
        "media_unlocks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("media_id", sa.Uuid(), sa.ForeignKey("catalog_media.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_code", sa.String(20), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "media_id", name="uq_media_unlock_owner_item"),
        sa.CheckConstraint("plan_code IN ('free','premium','premium_plus')", name="ck_media_unlock_plan"),
    )
    op.create_index("ix_media_unlocks_owner_id", "media_unlocks", ["owner_id"])
    op.create_index("ix_media_unlocks_media_id", "media_unlocks", ["media_id"])
    op.create_index("ix_media_unlock_owner_period", "media_unlocks", ["owner_id", "period_start", "created_at"])


def downgrade():
    op.drop_index("ix_media_unlock_owner_period", table_name="media_unlocks")
    op.drop_index("ix_media_unlocks_media_id", table_name="media_unlocks")
    op.drop_index("ix_media_unlocks_owner_id", table_name="media_unlocks")
    op.drop_table("media_unlocks")
    op.drop_index("ix_membership_events_owner_id", table_name="membership_events")
    op.drop_table("membership_events")
    op.drop_table("membership_subscriptions")
