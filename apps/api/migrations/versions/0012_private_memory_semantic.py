"""Add encrypted, owner-scoped semantic vectors for manual private notes.

Revision ID: 0012_private_memory_semantic
Revises: 0011_private_memory_vault

Vectors are encrypted application values. They are intentionally not stored in
pgvector or made globally searchable. The feature remains disabled by default.
"""
from alembic import op
import sqlalchemy as sa

revision = "0012_private_memory_semantic"
down_revision = "0011_private_memory_vault"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user_preferences", sa.Column(
        "private_memory_semantic_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("user_preferences", sa.Column(
        "private_memory_semantic_consent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("user_preferences", sa.Column(
        "private_memory_semantic_consent_version", sa.String(40), nullable=True))
    op.create_check_constraint(
        "ck_private_memory_semantic_consent_pair", "user_preferences",
        "(private_memory_semantic_enabled = false AND private_memory_semantic_consent_at IS NULL AND private_memory_semantic_consent_version IS NULL) OR "
        "(private_memory_semantic_enabled = true AND private_memory_semantic_consent_at IS NOT NULL AND private_memory_semantic_consent_version IS NOT NULL)")
    op.create_unique_constraint(
        "uq_private_memory_id_owner", "private_memories", ["id", "owner_id"]
    )
    op.create_table(
        "private_memory_embeddings",
        sa.Column("memory_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("embedding_version", sa.String(80), nullable=False),
        sa.Column("embedding_fingerprint", sa.String(64), nullable=False),
        sa.Column("encrypted_vector", sa.Text(), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False, server_default="1024"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "dimensions = 1024", name="ck_private_memory_embedding_dimensions"
        ),
        sa.CheckConstraint(
            "length(embedding_fingerprint) = 64",
            name="ck_private_memory_embedding_fingerprint",
        ),
        sa.ForeignKeyConstraint(
            ["memory_id", "owner_id"],
            ["private_memories.id", "private_memories.owner_id"],
            ondelete="CASCADE",
            name="fk_private_memory_embedding_owner_memory",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("memory_id"),
    )
    op.create_index(
        "ix_private_memory_embeddings_owner", "private_memory_embeddings", ["owner_id"]
    )


def downgrade():
    op.drop_index(
        "ix_private_memory_embeddings_owner", table_name="private_memory_embeddings"
    )
    op.drop_table("private_memory_embeddings")
    op.drop_constraint(
        "uq_private_memory_id_owner", "private_memories", type_="unique"
    )
    op.drop_constraint("ck_private_memory_semantic_consent_pair", "user_preferences", type_="check")
    op.drop_column("user_preferences", "private_memory_semantic_consent_version")
    op.drop_column("user_preferences", "private_memory_semantic_consent_at")
    op.drop_column("user_preferences", "private_memory_semantic_enabled")
