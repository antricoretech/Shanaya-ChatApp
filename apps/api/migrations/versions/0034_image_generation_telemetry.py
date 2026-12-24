"""Add image_generation_events telemetry table.

Revision ID: 0034_image_generation_telemetry
Revises: 0033_llm_provider_telemetry
Create Date: 2026-12-24 16:30:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0034_image_generation_telemetry"
down_revision = "0033_llm_provider_telemetry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "image_generation_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("source", sa.String(length=24), server_default="chat", nullable=False),
        sa.Column("provider", sa.String(length=32), server_default="pixverse", nullable=False),
        sa.Column("model_requested", sa.String(length=64), server_default="seedream-4.0", nullable=False),
        sa.Column("model_used", sa.String(length=64), nullable=True),
        sa.Column("aspect_ratio", sa.String(length=16), server_default="3:4", nullable=False),
        sa.Column("relax_mode", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("credits_charged", sa.Integer(), server_default="0", nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("queue_wait_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_message", sa.String(length=400), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_image_generation_events_user_id", "image_generation_events", ["user_id"], unique=False)
    op.create_index("ix_image_generation_events_conversation_id", "image_generation_events", ["conversation_id"], unique=False)
    op.create_index("ix_image_generation_events_source", "image_generation_events", ["source"], unique=False)
    op.create_index("ix_image_generation_events_provider", "image_generation_events", ["provider"], unique=False)
    op.create_index("ix_image_generation_events_status", "image_generation_events", ["status"], unique=False)
    op.create_index("ix_image_generation_events_created_at", "image_generation_events", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_image_generation_events_created_at", table_name="image_generation_events")
    op.drop_index("ix_image_generation_events_status", table_name="image_generation_events")
    op.drop_index("ix_image_generation_events_provider", table_name="image_generation_events")
    op.drop_index("ix_image_generation_events_source", table_name="image_generation_events")
    op.drop_index("ix_image_generation_events_conversation_id", table_name="image_generation_events")
    op.drop_index("ix_image_generation_events_user_id", table_name="image_generation_events")
    op.drop_table("image_generation_events")
