"""Add referral system, promo campaigns, promo redemptions, and daily check-ins.

Revision ID: 0031_referrals_and_campaigns
Revises: 0030_anti_abuse_telemetry
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0031_referrals_and_campaigns"
down_revision = "0030_anti_abuse_telemetry"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("referral_code", sa.String(length=24), nullable=True))
    op.add_column("users", sa.Column("referred_by_id", sa.Uuid(), nullable=True))
    op.create_unique_constraint("uq_users_referral_code", "users", ["referral_code"])
    op.create_foreign_key(
        "fk_users_referred_by_id",
        "users",
        "users",
        ["referred_by_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_users_referred_by_id", "users", ["referred_by_id"], unique=False)

    op.create_table(
        "referrals",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("referrer_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("referred_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("referral_code", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending_verification"),
        sa.Column("inviter_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invitee_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("milestone_bonus_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("hold_reason", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rewarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("referred_user_id", name="uq_referrals_referred_user_id"),
    )
    op.create_index("ix_referrals_referrer_id", "referrals", ["referrer_id"], unique=False)
    op.create_index("ix_referrals_status", "referrals", ["status"], unique=False)
    op.create_index("ix_referrals_rewarded_at", "referrals", ["rewarded_at"], unique=False)

    op.create_table(
        "promo_campaigns",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("festival_tag", sa.String(length=40), nullable=True),
        sa.Column("campaign_type", sa.String(length=24), nullable=False, server_default="claim_credits"),
        sa.Column("bonus_credits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bonus_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("audience", sa.String(length=24), nullable=False, server_default="all"),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_redemptions", sa.Integer(), nullable=True),
        sa.Column("redemptions_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("per_user_limit", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("code", name="uq_promo_campaigns_code"),
    )

    op.create_table(
        "promo_redemptions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("campaign_id", sa.Uuid(), sa.ForeignKey("promo_campaigns.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("credits_granted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_promo_redemptions_campaign_id", "promo_redemptions", ["campaign_id"], unique=False)
    op.create_index("ix_promo_redemptions_user_id", "promo_redemptions", ["user_id"], unique=False)

    op.create_table(
        "daily_checkins",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("current_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("longest_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_checkin_ist_date", sa.String(length=10), nullable=True),
        sa.Column("grace_used_month", sa.String(length=7), nullable=True),
        sa.Column("total_checkins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("daily_checkins")
    op.drop_index("ix_promo_redemptions_user_id", table_name="promo_redemptions")
    op.drop_index("ix_promo_redemptions_campaign_id", table_name="promo_redemptions")
    op.drop_table("promo_redemptions")
    op.drop_table("promo_campaigns")
    op.drop_index("ix_referrals_rewarded_at", table_name="referrals")
    op.drop_index("ix_referrals_status", table_name="referrals")
    op.drop_index("ix_referrals_referrer_id", table_name="referrals")
    op.drop_table("referrals")
    op.drop_index("ix_users_referred_by_id", table_name="users")
    op.drop_constraint("fk_users_referred_by_id", "users", type_="foreignkey")
    op.drop_constraint("uq_users_referral_code", "users", type_="unique")
    op.drop_column("users", "referred_by_id")
    op.drop_column("users", "referral_code")
