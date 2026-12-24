"""Add llm_provider_events table for multi-provider usage, quota, and failover telemetry."""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0033_llm_provider_telemetry"
down_revision = "0032_auth_otp_email_system"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "llm_provider_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.String(length=64), nullable=False),
        sa.Column("account_label", sa.String(length=120), nullable=False),
        sa.Column("provider", sa.String(length=48), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("is_failover", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("failover_from_id", sa.String(length=64), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rate_limit_requests_limit", sa.Integer(), nullable=True),
        sa.Column("rate_limit_requests_remaining", sa.Integer(), nullable=True),
        sa.Column("rate_limit_requests_reset", sa.String(length=64), nullable=True),
        sa.Column("rate_limit_tokens_limit", sa.Integer(), nullable=True),
        sa.Column("rate_limit_tokens_remaining", sa.Integer(), nullable=True),
        sa.Column("rate_limit_tokens_reset", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=400), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_llm_provider_events_account_id", "llm_provider_events", ["account_id"])
    op.create_index("ix_llm_provider_events_provider", "llm_provider_events", ["provider"])
    op.create_index("ix_llm_provider_events_outcome", "llm_provider_events", ["outcome"])
    op.create_index("ix_llm_provider_events_is_failover", "llm_provider_events", ["is_failover"])
    op.create_index("ix_llm_provider_events_created_at", "llm_provider_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_llm_provider_events_created_at", table_name="llm_provider_events")
    op.drop_index("ix_llm_provider_events_is_failover", table_name="llm_provider_events")
    op.drop_index("ix_llm_provider_events_outcome", table_name="llm_provider_events")
    op.drop_index("ix_llm_provider_events_provider", table_name="llm_provider_events")
    op.drop_index("ix_llm_provider_events_account_id", table_name="llm_provider_events")
    op.drop_table("llm_provider_events")
