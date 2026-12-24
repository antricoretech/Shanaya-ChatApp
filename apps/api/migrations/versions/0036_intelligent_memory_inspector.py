"""Add intelligent memory lifecycle fields and AI Inspector telemetry tables.

Revision ID: 0036_intelligent_memory
Revises: 0035_backfill_image_events
Create Date: 2026-12-24 18:00:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0036_intelligent_memory"
down_revision = "0035_backfill_image_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "private_memories",
        sa.Column("memory_type", sa.String(length=20), server_default="long_term", nullable=False),
    )
    op.add_column(
        "private_memories",
        sa.Column("source_conversation_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "private_memories",
        sa.Column("importance", sa.Float(), server_default="0.7", nullable=False),
    )
    op.add_column(
        "private_memories",
        sa.Column("event_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "private_memories",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "private_memories",
        sa.Column("last_recalled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "private_memories",
        sa.Column("recall_count", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_foreign_key(
        "fk_private_memories_source_conv",
        "private_memories",
        "conversations",
        ["source_conversation_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_private_memories_source_conversation_id", "private_memories", ["source_conversation_id"], unique=False)
    op.create_index("ix_private_memories_expires_at", "private_memories", ["expires_at"], unique=False)

    op.create_table(
        "memory_extraction_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("job_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("extracted_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("updated_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("memory_type", sa.String(length=20), server_default="long_term", nullable=False),
        sa.Column("summary", sa.String(length=240), nullable=True),
        sa.Column("error_message", sa.String(length=400), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_memory_extraction_logs_owner_id", "memory_extraction_logs", ["owner_id"], unique=False)
    op.create_index("ix_memory_extraction_logs_conversation_id", "memory_extraction_logs", ["conversation_id"], unique=False)
    op.create_index("ix_memory_extraction_logs_job_id", "memory_extraction_logs", ["job_id"], unique=False)
    op.create_index("ix_memory_extraction_logs_status", "memory_extraction_logs", ["status"], unique=False)
    op.create_index("ix_memory_extraction_logs_created_at", "memory_extraction_logs", ["created_at"], unique=False)

    op.create_table(
        "memory_retrieval_diagnostics",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("generation_id", sa.Uuid(), nullable=True),
        sa.Column("strategy", sa.String(length=32), nullable=False),
        sa.Column("candidate_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("selected_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("selected_memory_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("degraded_reason", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_memory_retrieval_diagnostics_owner_id", "memory_retrieval_diagnostics", ["owner_id"], unique=False)
    op.create_index("ix_memory_retrieval_diagnostics_conversation_id", "memory_retrieval_diagnostics", ["conversation_id"], unique=False)
    op.create_index("ix_memory_retrieval_diagnostics_generation_id", "memory_retrieval_diagnostics", ["generation_id"], unique=False)
    op.create_index("ix_memory_retrieval_diagnostics_strategy", "memory_retrieval_diagnostics", ["strategy"], unique=False)
    op.create_index("ix_memory_retrieval_diagnostics_created_at", "memory_retrieval_diagnostics", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("memory_retrieval_diagnostics")
    op.drop_table("memory_extraction_logs")
    op.drop_index("ix_private_memories_expires_at", table_name="private_memories")
    op.drop_index("ix_private_memories_source_conversation_id", table_name="private_memories")
    op.drop_constraint("fk_private_memories_source_conv", "private_memories", type_="foreignkey")
    op.drop_column("private_memories", "recall_count")
    op.drop_column("private_memories", "last_recalled_at")
    op.drop_column("private_memories", "expires_at")
    op.drop_column("private_memories", "event_at")
    op.drop_column("private_memories", "importance")
    op.drop_column("private_memories", "source_conversation_id")
    op.drop_column("private_memories", "memory_type")
