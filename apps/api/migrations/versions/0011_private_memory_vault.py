"""Add owner-scoped, encrypted user-authored memory records.

Revision ID: 0011_private_memory_vault
Revises: 0010_profile_privacy_controls

No embeddings or chat-retrieval relation is created in this gated phase.
"""
from alembic import op
import sqlalchemy as sa

revision = "0011_private_memory_vault"
down_revision = "0010_profile_privacy_controls"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user_preferences", sa.Column(
        "private_memory_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("user_preferences", sa.Column(
        "private_memory_consent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("user_preferences", sa.Column(
        "private_memory_consent_version", sa.String(40), nullable=True))
    op.create_check_constraint(
        "ck_private_memory_consent_pair", "user_preferences",
        "(private_memory_enabled = false AND private_memory_consent_at IS NULL AND private_memory_consent_version IS NULL) OR "
        "(private_memory_enabled = true AND private_memory_consent_at IS NOT NULL AND private_memory_consent_version IS NOT NULL)")
    op.create_table(
        "private_memories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("encrypted_title", sa.Text(), nullable=False),
        sa.Column("encrypted_content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(16), nullable=False, server_default="other"),
        sa.Column("origin", sa.String(20), nullable=False, server_default="user_authored"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("category IN ('preference','fact','boundary','goal','other')", name="ck_private_memory_category"),
        sa.CheckConstraint("origin = 'user_authored'", name="ck_private_memory_origin"),
    )
    op.create_index("ix_private_memories_owner_id", "private_memories", ["owner_id"])
    op.create_index("ix_private_memories_owner_updated", "private_memories", ["owner_id", "updated_at"])


def downgrade():
    op.drop_index("ix_private_memories_owner_updated", table_name="private_memories")
    op.drop_index("ix_private_memories_owner_id", table_name="private_memories")
    op.drop_table("private_memories")
    op.drop_constraint("ck_private_memory_consent_pair", "user_preferences", type_="check")
    op.drop_column("user_preferences", "private_memory_consent_version")
    op.drop_column("user_preferences", "private_memory_consent_at")
    op.drop_column("user_preferences", "private_memory_enabled")
