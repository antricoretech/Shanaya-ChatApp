"""Add response_issues and conversation_exports tables.

Revision ID: 0037_response_issues_exports
Revises: 0036_intelligent_memory
Create Date: 2026-12-24 18:15:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0037_response_issues_exports"
down_revision = "0036_intelligent_memory"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "response_issues",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("signature", sa.String(length=64), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("generation_id", sa.Uuid(), nullable=True),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=16), server_default="medium", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="open", nullable=False),
        sa.Column("provider", sa.String(length=48), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("conversation_mode", sa.String(length=24), nullable=True),
        sa.Column("occurrence_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("user_snippet", sa.String(length=300), nullable=True),
        sa.Column("assistant_snippet", sa.String(length=300), nullable=True),
        sa.Column("investigation_note", sa.Text(), nullable=True),
        sa.Column("resolution_ref", sa.String(length=200), nullable=True),
        sa.Column("resolved_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("signature", name="uq_response_issues_signature"),
    )
    op.create_index("ix_response_issues_owner_id", "response_issues", ["owner_id"], unique=False)
    op.create_index("ix_response_issues_conversation_id", "response_issues", ["conversation_id"], unique=False)
    op.create_index("ix_response_issues_category", "response_issues", ["category"], unique=False)
    op.create_index("ix_response_issues_severity", "response_issues", ["severity"], unique=False)
    op.create_index("ix_response_issues_status", "response_issues", ["status"], unique=False)
    op.create_index("ix_response_issues_last_seen_at", "response_issues", ["last_seen_at"], unique=False)

    op.create_table(
        "conversation_exports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("redacted", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("flagged_message_id", sa.Uuid(), nullable=True),
        sa.Column("investigation_note", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_conversation_exports_conversation_id", "conversation_exports", ["conversation_id"], unique=False)
    op.create_index("ix_conversation_exports_expires_at", "conversation_exports", ["expires_at"], unique=False)


def downgrade() -> None:
    op.drop_table("conversation_exports")
    op.drop_table("response_issues")
