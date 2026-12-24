"""Additive Access & Monetization Control Center tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0039_monetization_control_center"
down_revision = "0038_promotions_offerwall_popups"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "monetization_campaigns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("preset", sa.String(length=32), server_default="custom", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="draft", nullable=False),
        sa.Column("duration_type", sa.String(length=24), server_default="fixed_window", nullable=False),
        sa.Column("registration_window_hours", sa.Integer(), nullable=True),
        sa.Column("audience_type", sa.String(length=32), server_default="all_authenticated", nullable=False),
        sa.Column("audience_cutoff_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("allowed_user_ids", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("timezone_name", sa.String(length=64), server_default="Asia/Kolkata", nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("policy_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("promo_offer_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["promo_offer_id"], ["promotional_offers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_monetization_campaigns_status"), "monetization_campaigns", ["status"], unique=False)
    op.create_index(op.f("ix_monetization_campaigns_starts_at"), "monetization_campaigns", ["starts_at"], unique=False)
    op.create_index(op.f("ix_monetization_campaigns_ends_at"), "monetization_campaigns", ["ends_at"], unique=False)

    op.create_table(
        "monetization_feature_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("feature_key", sa.String(length=40), nullable=False),
        sa.Column("access_mode", sa.String(length=24), server_default="original", nullable=False),
        sa.Column("quota_limit", sa.Integer(), nullable=True),
        sa.Column("quota_period", sa.String(length=24), server_default="campaign_lifetime", nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["monetization_campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "feature_key", name="uq_monetization_campaign_feature"),
    )
    op.create_index(op.f("ix_monetization_feature_rules_campaign_id"), "monetization_feature_rules", ["campaign_id"], unique=False)

    op.create_table(
        "monetization_usages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("feature_key", sa.String(length=40), nullable=False),
        sa.Column("quota_window", sa.String(length=32), nullable=False),
        sa.Column("consumed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reserved_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["monetization_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "user_id", "feature_key", "quota_window", name="uq_monetization_usage_window"),
    )
    op.create_index(op.f("ix_monetization_usages_campaign_id"), "monetization_usages", ["campaign_id"], unique=False)
    op.create_index(op.f("ix_monetization_usages_user_id"), "monetization_usages", ["user_id"], unique=False)

    op.create_table(
        "monetization_access_grants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("feature_key", sa.String(length=40), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
        sa.Column("quota_window", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["monetization_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "user_id", "feature_key", "resource_id", name="uq_monetization_access_grant"),
    )
    op.create_index(op.f("ix_monetization_access_grants_campaign_id"), "monetization_access_grants", ["campaign_id"], unique=False)
    op.create_index(op.f("ix_monetization_access_grants_user_id"), "monetization_access_grants", ["user_id"], unique=False)
    op.create_index(op.f("ix_monetization_access_grants_resource_id"), "monetization_access_grants", ["resource_id"], unique=False)
    op.create_index(op.f("ix_monetization_access_grants_expires_at"), "monetization_access_grants", ["expires_at"], unique=False)

    op.create_table(
        "monetization_reservations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("feature_key", sa.String(length=40), nullable=False),
        sa.Column("quota_window", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("generation_id", sa.Uuid(), nullable=True),
        sa.Column("access_mode", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="reserved", nullable=False),
        sa.Column("credits_waived", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["monetization_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index(op.f("ix_monetization_reservations_campaign_id"), "monetization_reservations", ["campaign_id"], unique=False)
    op.create_index(op.f("ix_monetization_reservations_user_id"), "monetization_reservations", ["user_id"], unique=False)
    op.create_index(op.f("ix_monetization_reservations_idempotency_key"), "monetization_reservations", ["idempotency_key"], unique=True)
    op.create_index(op.f("ix_monetization_reservations_generation_id"), "monetization_reservations", ["generation_id"], unique=False)
    op.create_index(op.f("ix_monetization_reservations_status"), "monetization_reservations", ["status"], unique=False)


def downgrade() -> None:
    op.drop_table("monetization_reservations")
    op.drop_table("monetization_access_grants")
    op.drop_table("monetization_usages")
    op.drop_table("monetization_feature_rules")
    op.drop_table("monetization_campaigns")
