"""Additive promotional offerwall, popup management, and analytics tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0038_promotions_offerwall_popups"
down_revision = "0037_response_issues_exports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "promotional_offers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("badge_text", sa.String(length=40), nullable=True),
        sa.Column("cta_label", sa.String(length=60), nullable=False),
        sa.Column("cta_url", sa.String(length=300), nullable=False),
        sa.Column("creative_media_key", sa.String(length=240), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="draft", nullable=False),
        sa.Column("audience", sa.String(length=24), server_default="all", nullable=False),
        sa.Column(
            "page_targets",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[\"*\"]'::jsonb"),
            nullable=False,
        ),
        sa.Column("priority", sa.Integer(), server_default="100", nullable=False),
        sa.Column("display_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_promotional_offers_slug"), "promotional_offers", ["slug"], unique=True)
    op.create_index(op.f("ix_promotional_offers_status"), "promotional_offers", ["status"], unique=False)
    op.create_index(op.f("ix_promotional_offers_starts_at"), "promotional_offers", ["starts_at"], unique=False)
    op.create_index(op.f("ix_promotional_offers_ends_at"), "promotional_offers", ["ends_at"], unique=False)

    op.create_table(
        "promotional_popups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("offer_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("cta_label", sa.String(length=60), nullable=False),
        sa.Column("cta_url", sa.String(length=300), nullable=False),
        sa.Column("secondary_cta_label", sa.String(length=60), nullable=True),
        sa.Column("secondary_cta_url", sa.String(length=300), nullable=True),
        sa.Column("close_label", sa.String(length=40), server_default="Close", nullable=False),
        sa.Column("desktop_media_key", sa.String(length=240), nullable=True),
        sa.Column("mobile_media_key", sa.String(length=240), nullable=True),
        sa.Column(
            "page_targets",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[\"*\"]'::jsonb"),
            nullable=False,
        ),
        sa.Column("audience", sa.String(length=24), server_default="all", nullable=False),
        sa.Column("device_target", sa.String(length=24), server_default="all", nullable=False),
        sa.Column("display_trigger", sa.String(length=24), server_default="on_open", nullable=False),
        sa.Column("delay_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column("frequency", sa.String(length=24), server_default="once_per_campaign", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="draft", nullable=False),
        sa.Column("priority", sa.Integer(), server_default="100", nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["offer_id"], ["promotional_offers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_promotional_popups_offer_id"), "promotional_popups", ["offer_id"], unique=False)
    op.create_index(op.f("ix_promotional_popups_status"), "promotional_popups", ["status"], unique=False)
    op.create_index(op.f("ix_promotional_popups_starts_at"), "promotional_popups", ["starts_at"], unique=False)
    op.create_index(op.f("ix_promotional_popups_ends_at"), "promotional_popups", ["ends_at"], unique=False)

    op.create_table(
        "promotion_analytics_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("entity_type", sa.String(length=16), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=24), nullable=False),
        sa.Column("viewer_key_hash", sa.String(length=64), nullable=False),
        sa.Column("is_authenticated", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("device_type", sa.String(length=16), server_default="desktop", nullable=False),
        sa.Column("page_path", sa.String(length=120), server_default="/", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_promotion_analytics_events_entity_type"), "promotion_analytics_events", ["entity_type"], unique=False)
    op.create_index(op.f("ix_promotion_analytics_events_entity_id"), "promotion_analytics_events", ["entity_id"], unique=False)
    op.create_index(op.f("ix_promotion_analytics_events_event_type"), "promotion_analytics_events", ["event_type"], unique=False)
    op.create_index(op.f("ix_promotion_analytics_events_viewer_key_hash"), "promotion_analytics_events", ["viewer_key_hash"], unique=False)
    op.create_index(op.f("ix_promotion_analytics_events_created_at"), "promotion_analytics_events", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("promotion_analytics_events")
    op.drop_table("promotional_popups")
    op.drop_table("promotional_offers")
