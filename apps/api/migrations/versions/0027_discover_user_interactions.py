"""Add discover_user_interactions table for durable per-user likes and saves.

Revision ID: 0027_discover_user_interactions
Revises: 0026_user_appearance_theme
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0027_discover_user_interactions"
down_revision = "0026_user_appearance_theme"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "discover_user_interactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.String(length=120), nullable=False),
        sa.Column("liked", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("saved", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("liked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "post_id", name="uq_discover_interaction_user_post"),
    )
    op.create_index("ix_discover_user_interactions_user_id", "discover_user_interactions", ["user_id"])
    op.create_index("ix_discover_user_interactions_post_id", "discover_user_interactions", ["post_id"])
    op.create_index("ix_discover_interaction_post_liked", "discover_user_interactions", ["post_id", "liked"])
    op.create_index("ix_discover_interaction_user_saved", "discover_user_interactions", ["user_id", "saved", "saved_at"])


def downgrade():
    op.drop_index("ix_discover_interaction_user_saved", table_name="discover_user_interactions")
    op.drop_index("ix_discover_interaction_post_liked", table_name="discover_user_interactions")
    op.drop_index("ix_discover_user_interactions_post_id", table_name="discover_user_interactions")
    op.drop_index("ix_discover_user_interactions_user_id", table_name="discover_user_interactions")
    op.drop_table("discover_user_interactions")
