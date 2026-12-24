"""Add OTP authentication, pending registrations, password reset authorizations,
email delivery logs, and email template tables.

Revision ID: 0032_auth_otp_email_system
Revises: 0031_referrals_and_campaigns
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0032_auth_otp_email_system"
down_revision = "0031_referrals_and_campaigns"
branch_labels = None
depends_on = None


def upgrade():
    # Update users table for login/security tracking & backward-compatible email verification
    op.drop_constraint("ck_verified_credentials", "users", type_="check")
    op.create_check_constraint(
        "ck_verified_credentials",
        "users",
        "status = 'pending_verification' OR password_hash IS NOT NULL",
    )

    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("last_login_ip_hash", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("last_failed_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("suspended_reason", sa.String(length=500), nullable=True))
    op.add_column("users", sa.Column("registration_completed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column("registration_benefits_granted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    # Mark existing active users as having registration benefits granted so they never get duplicate rewards
    op.execute(
        "UPDATE users SET registration_benefits_granted = true, registration_completed_at = created_at WHERE status = 'active'"
    )

    # Extend sessions table
    op.add_column("sessions", sa.Column("user_agent", sa.String(length=255), nullable=True))
    op.add_column("sessions", sa.Column("ip_hash", sa.String(length=64), nullable=True))
    op.add_column("sessions", sa.Column("remember_me", sa.Boolean(), nullable=False, server_default=sa.text("false")))

    # Extend email_outbox table
    op.alter_column("email_outbox", "user_id", existing_type=sa.Uuid(), nullable=True)
    op.add_column("email_outbox", sa.Column("delivery_log_id", sa.Uuid(), nullable=True))
    op.add_column("email_outbox", sa.Column("email_type", sa.String(length=48), nullable=True))
    op.add_column("email_outbox", sa.Column("dedupe_key", sa.String(length=128), nullable=True))
    op.create_index("ix_email_outbox_dedupe_key", "email_outbox", ["dedupe_key"], unique=False)

    # Pending registrations
    op.create_table(
        "pending_registrations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("email_normalized", sa.String(length=320), nullable=False),
        sa.Column("canonical_email", sa.String(length=320), nullable=True),
        sa.Column("display_name", sa.String(length=60), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("referral_code", sa.String(length=24), nullable=True),
        sa.Column("terms_version", sa.String(length=40), nullable=False),
        sa.Column("privacy_version", sa.String(length=40), nullable=False),
        sa.Column("ai_disclosure_version", sa.String(length=40), nullable=False),
        sa.Column("adult_attested", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("device_hash", sa.String(length=64), nullable=True),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_pending_registrations_email_normalized", "pending_registrations", ["email_normalized"])
    op.create_index("ix_pending_registrations_canonical_email", "pending_registrations", ["canonical_email"])
    op.create_index("ix_pending_registrations_ip_hash", "pending_registrations", ["ip_hash"])
    op.create_index("ix_pending_registrations_device_hash", "pending_registrations", ["device_hash"])
    op.create_index("ix_pending_registrations_session_id", "pending_registrations", ["session_id"])
    op.create_index("ix_pending_registrations_expires_at", "pending_registrations", ["expires_at"])

    # OTP challenges
    op.create_table(
        "otp_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column(
            "pending_registration_id",
            sa.Uuid(),
            sa.ForeignKey("pending_registrations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("email_normalized", sa.String(length=320), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("otp_hash", sa.String(length=128), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("resend_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("failure_reason", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "purpose IN ('register_verify','existing_verify','password_reset','email_change')",
            name="ck_otp_challenge_purpose",
        ),
        sa.CheckConstraint(
            "delivery_status IN ('queued','accepted','failed','expired','rate_limited')",
            name="ck_otp_delivery_status",
        ),
    )
    op.create_index("ix_otp_challenges_user_id", "otp_challenges", ["user_id"])
    op.create_index("ix_otp_challenges_pending_registration_id", "otp_challenges", ["pending_registration_id"])
    op.create_index("ix_otp_challenges_email_normalized", "otp_challenges", ["email_normalized"])
    op.create_index("ix_otp_challenges_purpose", "otp_challenges", ["purpose"])
    op.create_index("ix_otp_challenges_session_id", "otp_challenges", ["session_id"])
    op.create_index("ix_otp_challenges_ip_hash", "otp_challenges", ["ip_hash"])
    op.create_index("ix_otp_challenges_expires_at", "otp_challenges", ["expires_at"])
    op.create_index("ix_otp_challenges_created_at", "otp_challenges", ["created_at"])

    # Password reset authorizations
    op.create_table(
        "password_reset_authorizations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("otp_challenge_id", sa.Uuid(), sa.ForeignKey("otp_challenges.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_digest", sa.String(length=64), nullable=False, unique=True),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_password_reset_authorizations_user_id", "password_reset_authorizations", ["user_id"])
    op.create_index("ix_password_reset_authorizations_session_id", "password_reset_authorizations", ["session_id"])
    op.create_index("ix_password_reset_authorizations_expires_at", "password_reset_authorizations", ["expires_at"])

    # Email delivery logs
    op.create_table(
        "email_delivery_logs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("email_type", sa.String(length=48), nullable=False),
        sa.Column("recipient_email", sa.String(length=320), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("otp_challenge_id", sa.Uuid(), nullable=True),
        sa.Column("outbox_id", sa.Uuid(), nullable=True),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("failure_category", sa.String(length=64), nullable=True),
        sa.Column("failure_reason", sa.String(length=500), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("smtp_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_email_delivery_logs_email_type", "email_delivery_logs", ["email_type"])
    op.create_index("ix_email_delivery_logs_recipient_email", "email_delivery_logs", ["recipient_email"])
    op.create_index("ix_email_delivery_logs_user_id", "email_delivery_logs", ["user_id"])
    op.create_index("ix_email_delivery_logs_otp_challenge_id", "email_delivery_logs", ["otp_challenge_id"])
    op.create_index("ix_email_delivery_logs_outbox_id", "email_delivery_logs", ["outbox_id"])
    op.create_index("ix_email_delivery_logs_status", "email_delivery_logs", ["status"])
    op.create_index("ix_email_delivery_logs_created_at", "email_delivery_logs", ["created_at"])

    # Email templates & versions
    op.create_table(
        "email_templates",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("template_key", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("html_body", sa.Text(), nullable=False),
        sa.Column("text_body", sa.Text(), nullable=False),
        sa.Column("required_placeholders", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "email_template_versions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("template_id", sa.Uuid(), sa.ForeignKey("email_templates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("template_key", sa.String(length=64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("html_body", sa.Text(), nullable=False),
        sa.Column("text_body", sa.Text(), nullable=False),
        sa.Column("edited_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_email_template_versions_template_id", "email_template_versions", ["template_id"])
    op.create_index("ix_email_template_versions_template_key", "email_template_versions", ["template_key"])


def downgrade():
    op.drop_table("email_template_versions")
    op.drop_table("email_templates")
    op.drop_table("email_delivery_logs")
    op.drop_table("password_reset_authorizations")
    op.drop_table("otp_challenges")
    op.drop_table("pending_registrations")

    op.drop_index("ix_email_outbox_dedupe_key", table_name="email_outbox")
    op.drop_column("email_outbox", "dedupe_key")
    op.drop_column("email_outbox", "email_type")
    op.drop_column("email_outbox", "delivery_log_id")
    op.alter_column("email_outbox", "user_id", existing_type=sa.Uuid(), nullable=False)

    op.drop_column("sessions", "remember_me")
    op.drop_column("sessions", "ip_hash")
    op.drop_column("sessions", "user_agent")

    op.drop_column("users", "registration_benefits_granted")
    op.drop_column("users", "registration_completed_at")
    op.drop_column("users", "suspended_reason")
    op.drop_column("users", "suspended_at")
    op.drop_column("users", "password_changed_at")
    op.drop_column("users", "last_failed_login_at")
    op.drop_column("users", "last_login_ip_hash")
    op.drop_column("users", "last_login_at")
    op.drop_constraint("ck_verified_credentials", "users", type_="check")
    op.create_check_constraint(
        "ck_verified_credentials",
        "users",
        "status = 'pending_verification' OR (password_hash IS NOT NULL AND email_verified_at IS NOT NULL)",
    )
