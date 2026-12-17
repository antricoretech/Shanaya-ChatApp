"""Add moment_collections and moment_collection_items tables and backfill from catalog_media.

Revision ID: 0028_moment_collections
Revises: 0027_discover_user_interactions
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from uuid import uuid4

from alembic import op
import sqlalchemy as sa

revision = "0028_moment_collections"
down_revision = "0027_discover_user_interactions"
branch_labels = None
depends_on = None


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:90] or "collection"


def upgrade():
    op.create_table(
        "moment_collections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=500), server_default="", nullable=False),
        sa.Column("cover_media_id", sa.Uuid(), nullable=True),
        sa.Column("cover_asset_key", sa.String(length=180), nullable=True),
        sa.Column("featured", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("featured_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="published", nullable=False),
        sa.Column("publish_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('draft','scheduled','published','archived')", name="ck_moment_collection_status"),
        sa.ForeignKeyConstraint(["cover_media_id"], ["catalog_media.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_moment_collections_slug", "moment_collections", ["slug"], unique=True)
    op.create_index("ix_moment_collections_status_order", "moment_collections", ["status", "sort_order", "created_at"])
    op.create_index("ix_moment_collections_featured", "moment_collections", ["featured", "featured_order"])

    op.create_table(
        "moment_collection_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("collection_id", sa.Uuid(), nullable=False),
        sa.Column("media_id", sa.Uuid(), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["moment_collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["media_id"], ["catalog_media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "media_id", name="uq_moment_collection_item"),
    )
    op.create_index("ix_moment_collection_items_collection_id", "moment_collection_items", ["collection_id"])
    op.create_index("ix_moment_collection_items_media_id", "moment_collection_items", ["media_id"])
    op.create_index("ix_moment_collection_items_order", "moment_collection_items", ["collection_id", "sort_order", "created_at"])

    # Backfill structured collections from existing catalog_media.collection strings
    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT id, collection, status, created_at FROM catalog_media ORDER BY created_at ASC, id ASC")
    ).fetchall()

    now = datetime.now(timezone.utc)
    collections_by_title: dict[str, dict] = {}
    used_slugs: set[str] = set()

    for media_id, col_name, media_status, created_at in rows:
        title = (col_name or "").strip() or "Moments"
        if title not in collections_by_title:
            base_slug = _slugify(title)
            slug = base_slug
            suffix = 2
            while slug in used_slugs:
                slug = f"{base_slug[:84]}-{suffix}"
                suffix += 1
            used_slugs.add(slug)
            col_id = uuid4()
            sort_idx = len(collections_by_title)
            collections_by_title[title] = {
                "id": col_id,
                "slug": slug,
                "title": title[:120],
                "cover_media_id": media_id if media_status == "published" else None,
                "featured": sort_idx == 0,
                "featured_order": 0 if sort_idx == 0 else sort_idx,
                "sort_order": sort_idx,
                "items": [],
            }
        entry = collections_by_title[title]
        if entry["cover_media_id"] is None and media_status == "published":
            entry["cover_media_id"] = media_id
        entry["items"].append((media_id, len(entry["items"])))

    for entry in collections_by_title.values():
        conn.execute(
            sa.text(
                """
                INSERT INTO moment_collections
                    (id, slug, title, description, cover_media_id, cover_asset_key, featured, featured_order, sort_order, status, publish_at, created_at, updated_at)
                VALUES
                    (:id, :slug, :title, :description, :cover_media_id, NULL, :featured, :featured_order, :sort_order, 'published', NULL, :now, :now)
                """
            ),
            {
                "id": entry["id"],
                "slug": entry["slug"],
                "title": entry["title"],
                "description": f"Curated {entry['title']} Moments from Shanaya.",
                "cover_media_id": entry["cover_media_id"],
                "featured": entry["featured"],
                "featured_order": entry["featured_order"],
                "sort_order": entry["sort_order"],
                "now": now,
            },
        )
        for media_id, item_order in entry["items"]:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO moment_collection_items
                        (id, collection_id, media_id, sort_order, created_at)
                    VALUES
                        (:id, :collection_id, :media_id, :sort_order, :now)
                    """
                ),
                {
                    "id": uuid4(),
                    "collection_id": entry["id"],
                    "media_id": media_id,
                    "sort_order": item_order,
                    "now": now,
                },
            )


def downgrade():
    op.drop_index("ix_moment_collection_items_order", table_name="moment_collection_items")
    op.drop_index("ix_moment_collection_items_media_id", table_name="moment_collection_items")
    op.drop_index("ix_moment_collection_items_collection_id", table_name="moment_collection_items")
    op.drop_table("moment_collection_items")
    op.drop_index("ix_moment_collections_featured", table_name="moment_collections")
    op.drop_index("ix_moment_collections_status_order", table_name="moment_collections")
    op.drop_index("ix_moment_collections_slug", table_name="moment_collections")
    op.drop_table("moment_collections")
