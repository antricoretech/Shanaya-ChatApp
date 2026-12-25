"""Additive Launch Management configuration table."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0040_launch_management"
down_revision = "0039_monetization_control_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "launch_configs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("config_key", sa.String(length=32), server_default="default", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="draft", nullable=False),
        sa.Column("launch_datetime_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("display_timezone", sa.String(length=64), server_default="Asia/Kolkata", nullable=False),
        sa.Column("headline", sa.String(length=200), nullable=False),
        sa.Column("subtitle", sa.String(length=280), nullable=False),
        sa.Column("secondary_text", sa.String(length=280), nullable=False),
        sa.Column("countdown_enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("automatic_launch_enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("automatic_redirect_enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("text_alignment", sa.String(length=16), server_default="center", nullable=False),
        sa.Column("overlay_opacity", sa.Float(), server_default="0.45", nullable=False),
        sa.Column("image_storage_key", sa.String(length=240), nullable=True),
        sa.Column("image_metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("focal_point_x", sa.Float(), server_default="50.0", nullable=False),
        sa.Column("focal_point_y", sa.Float(), server_default="50.0", nullable=False),
        sa.Column("draft_config", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("draft_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("published_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_by", sa.String(length=160), nullable=True),
        sa.Column("launch_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("emergency_closed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("emergency_reason", sa.String(length=280), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.String(length=160), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("config_key"),
    )
    op.create_index(op.f("ix_launch_configs_status"), "launch_configs", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_launch_configs_status"), table_name="launch_configs")
    op.drop_table("launch_configs")
