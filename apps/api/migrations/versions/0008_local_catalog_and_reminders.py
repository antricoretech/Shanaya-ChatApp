"""Add authenticated local media catalog and durable release reminders.

Revision ID: 0008_local_catalog
Revises: 0007_retrieval_snapshots
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_local_catalog"
down_revision = "0007_retrieval_snapshots"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "catalog_media",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("collection", sa.String(80), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("required_plan", sa.String(20), nullable=False, server_default="Free"),
        sa.Column("category", sa.String(60), nullable=False, server_default="Moments"),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("preview_asset_key", sa.String(180), nullable=False),
        sa.Column("full_asset_key", sa.String(180), nullable=False),
        sa.Column("content_type", sa.String(80), nullable=False, server_default="image/svg+xml"),
        sa.Column("duration", sa.String(20)),
        sa.Column("status", sa.String(12), nullable=False, server_default="draft"),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("provenance", sa.String(300), nullable=False, server_default="Original synthetic local-development illustration"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('photo','video')", name="ck_catalog_media_kind"),
        sa.CheckConstraint("required_plan IN ('Free','Premium','Premium Plus')", name="ck_catalog_media_plan"),
        sa.CheckConstraint("status IN ('draft','published','archived')", name="ck_catalog_media_status"),
    )
    op.create_index("ix_catalog_media_published", "catalog_media", ["status", "created_at", "id"], unique=False)
    op.create_table(
        "media_favorites",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("media_id", sa.Uuid(), sa.ForeignKey("catalog_media.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "media_id", name="uq_media_favorite_owner_item"),
    )
    op.create_index("ix_media_favorites_owner_id", "media_favorites", ["owner_id"])
    op.create_index("ix_media_favorites_media_id", "media_favorites", ["media_id"])
    op.create_table(
        "releases",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(60), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("release_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("required_plan", sa.String(20), nullable=False, server_default="Free"),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("hero_asset_key", sa.String(180)),
        sa.Column("status", sa.String(12), nullable=False, server_default="draft"),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("provenance", sa.String(300), nullable=False, server_default="Original synthetic local-development announcement"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("required_plan IN ('Free','Premium','Premium Plus')", name="ck_release_plan"),
        sa.CheckConstraint("status IN ('draft','scheduled','published','archived')", name="ck_release_status"),
    )
    op.create_index("ix_releases_release_at", "releases", ["release_at"])
    op.create_index("ix_releases_public_schedule", "releases", ["status", "release_at", "id"])
    op.create_table(
        "release_interests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "category", name="uq_release_interest_owner_category"),
    )
    op.create_index("ix_release_interests_owner_id", "release_interests", ["owner_id"])
    op.create_table(
        "release_reminders",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("release_id", sa.Uuid(), sa.ForeignKey("releases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "release_id", name="uq_release_reminder_owner_release"),
        sa.CheckConstraint("status IN ('pending','queued','sent','failed')", name="ck_release_reminder_status"),
        sa.CheckConstraint("attempts >= 0", name="ck_release_reminder_attempts"),
    )
    op.create_index("ix_release_reminders_owner_id", "release_reminders", ["owner_id"])
    op.create_index("ix_release_reminders_release_id", "release_reminders", ["release_id"])
    op.create_index("ix_release_reminders_due_at", "release_reminders", ["due_at"])
    op.create_index("ix_release_reminders_due", "release_reminders", ["status", "due_at"])
    op.add_column("email_outbox", sa.Column("reminder_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_email_outbox_reminder", "email_outbox", "release_reminders", ["reminder_id"], ["id"], ondelete="CASCADE")
    op.create_index("uq_email_outbox_reminder", "email_outbox", ["reminder_id"], unique=True, postgresql_where=sa.text("reminder_id IS NOT NULL"))


def downgrade():
    op.drop_index("uq_email_outbox_reminder", table_name="email_outbox")
    op.drop_constraint("fk_email_outbox_reminder", "email_outbox", type_="foreignkey")
    op.drop_column("email_outbox", "reminder_id")
    op.drop_table("release_reminders")
    op.drop_table("release_interests")
    op.drop_table("releases")
    op.drop_table("media_favorites")
    op.drop_table("catalog_media")
