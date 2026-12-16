"""Durable generation attempts and owner-consistent assistant linkage.

Revision ID: 0003_generations
Revises: 0002_accounts_conversations
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_generations"
down_revision = "0002_accounts_conversations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint(
        "uq_message_scope", "messages", ["id", "conversation_id", "owner_id"]
    )
    op.create_table(
        "generations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("user_message_id", sa.Uuid(), nullable=False),
        sa.Column("client_generation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "retry_of_generation_id",
            sa.Uuid(),
            sa.ForeignKey("generations.id", ondelete="SET NULL"),
        ),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("context_version", sa.Integer(), nullable=False),
        sa.Column("selected_mode", sa.String(20), nullable=False),
        sa.Column("effective_style", sa.String(20)),
        sa.Column("persona_version", sa.String(30), nullable=False),
        sa.Column("prompt_version", sa.String(30), nullable=False),
        sa.Column("policy_version", sa.String(30), nullable=False),
        sa.Column("selector_version", sa.String(30), nullable=False),
        sa.Column("profile", postgresql.JSONB(), nullable=False),
        sa.Column(
            "session_id", sa.Uuid(), sa.ForeignKey("sessions.id", ondelete="SET NULL")
        ),
        sa.Column("lease_token", sa.Uuid()),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("error_code", sa.String(40)),
        sa.Column("finish_reason", sa.String(20)),
        sa.Column("usage", postgresql.JSONB()),
        sa.Column("timings", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id", "owner_id"],
            ["conversations.id", "conversations.owner_id"],
            ondelete="CASCADE",
            name="fk_generation_owner",
        ),
        sa.ForeignKeyConstraint(
            ["user_message_id", "conversation_id", "owner_id"],
            ["messages.id", "messages.conversation_id", "messages.owner_id"],
            ondelete="CASCADE",
            name="fk_generation_target",
        ),
        sa.UniqueConstraint(
            "id", "conversation_id", "owner_id", name="uq_generation_scope"
        ),
        sa.UniqueConstraint(
            "owner_id", "client_generation_id", name="uq_generation_retry"
        ),
        sa.CheckConstraint(
            "status IN ('pending','running','cancelling','completed','failed','cancelled')",
            name="ck_generation_status",
        ),
        sa.CheckConstraint("context_version > 0", name="ck_generation_version"),
        sa.CheckConstraint(
            "status != 'running' OR (lease_token IS NOT NULL AND lease_expires_at IS NOT NULL)",
            name="ck_generation_lease",
        ),
    )
    op.create_index(
        "uq_generation_active_conversation",
        "generations",
        ["conversation_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending','running','cancelling')"),
    )
    op.create_index(
        "uq_generation_completed_target",
        "generations",
        ["user_message_id"],
        unique=True,
        postgresql_where=sa.text("status = 'completed'"),
    )
    op.create_index(
        "ix_generation_expiry", "generations", ["status", "lease_expires_at"]
    )
    op.add_column("messages", sa.Column("generation_id", sa.Uuid(), nullable=True))
    op.create_unique_constraint(
        "uq_assistant_generation", "messages", ["generation_id"]
    )
    op.create_foreign_key(
        "fk_assistant_generation",
        "messages",
        "generations",
        ["generation_id", "conversation_id", "owner_id"],
        ["id", "conversation_id", "owner_id"],
        ondelete="CASCADE",
    )
    op.create_check_constraint(
        "ck_generated_assistant",
        "messages",
        "generation_id IS NULL OR role = 'assistant'",
    )


def downgrade():
    op.drop_constraint("ck_generated_assistant", "messages", type_="check")
    op.drop_constraint("fk_assistant_generation", "messages", type_="foreignkey")
    op.drop_constraint("uq_assistant_generation", "messages", type_="unique")
    op.drop_column("messages", "generation_id")
    op.drop_table("generations")
    op.drop_constraint("uq_message_scope", "messages", type_="unique")
