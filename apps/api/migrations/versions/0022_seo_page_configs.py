"""Add seo_page_configs table for Admin-managed SEO metadata, tags, content, and FAQs.

Revision ID: 0022_seo_page_configs
Revises: 0021_reconcile_admin_tables
"""

from __future__ import annotations

import json
from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from shanaya_api.seo_defaults import DEFAULT_SEO_CONFIGS

revision = "0022_seo_page_configs"
down_revision = "0021_reconcile_admin_tables"
branch_labels = None
depends_on = None


def _app_role(connection):
    role = context.get_context().config.attributes.get("knowledge_application_role")
    if role and isinstance(role, str):
        return connection.dialect.identifier_preparer.quote(role)
    return None


def upgrade():
    connection = op.get_bind()
    app_role = _app_role(connection)

    connection.execute(sa.text("RESET ROLE"))
    if app_role:
        connection.execute(sa.text(f"SET ROLE {app_role}"))

    if not connection.scalar(sa.text("SELECT to_regclass('public.seo_page_configs')")):
        op.create_table(
            "seo_page_configs",
            sa.Column("route_key", sa.VARCHAR(64), primary_key=True),
            sa.Column("meta_title", sa.VARCHAR(160), nullable=False),
            sa.Column("meta_description", sa.VARCHAR(320), nullable=False),
            sa.Column("keywords", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
            sa.Column("og_title", sa.VARCHAR(160), nullable=True),
            sa.Column("og_description", sa.VARCHAR(320), nullable=True),
            sa.Column("og_image_url", sa.VARCHAR(512), nullable=True),
            sa.Column("canonical_path", sa.VARCHAR(255), nullable=True),
            sa.Column("robots_index", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("robots_follow", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("h1_title", sa.VARCHAR(200), nullable=True),
            sa.Column("seo_summary", sa.TEXT(), nullable=True),
            sa.Column("editorial_content", sa.TEXT(), nullable=True),
            sa.Column("tags", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
            sa.Column("faq_items", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
            sa.Column("schema_type", sa.VARCHAR(40), nullable=False, server_default=sa.text("'WebPage'")),
            sa.Column("extra_meta", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
            sa.Column(
                "updated_by_admin_id",
                sa.Uuid(),
                sa.ForeignKey("admin_users.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )

    for key, cfg in DEFAULT_SEO_CONFIGS.items():
        connection.execute(
            sa.text(
                """
                INSERT INTO seo_page_configs (
                    route_key, meta_title, meta_description, keywords,
                    og_title, og_description, og_image_url, canonical_path,
                    robots_index, robots_follow, h1_title, seo_summary,
                    editorial_content, tags, faq_items, schema_type, extra_meta
                ) VALUES (
                    :route_key, :meta_title, :meta_description, CAST(:keywords AS jsonb),
                    :og_title, :og_description, :og_image_url, :canonical_path,
                    :robots_index, :robots_follow, :h1_title, :seo_summary,
                    :editorial_content, CAST(:tags AS jsonb), CAST(:faq_items AS jsonb),
                    :schema_type, CAST(:extra_meta AS jsonb)
                )
                ON CONFLICT (route_key) DO NOTHING
                """
            ),
            {
                "route_key": key,
                "meta_title": cfg["meta_title"],
                "meta_description": cfg["meta_description"],
                "keywords": json.dumps(cfg.get("keywords", [])),
                "og_title": cfg.get("og_title"),
                "og_description": cfg.get("og_description"),
                "og_image_url": cfg.get("og_image_url"),
                "canonical_path": cfg.get("canonical_path"),
                "robots_index": bool(cfg.get("robots_index", True)),
                "robots_follow": bool(cfg.get("robots_follow", True)),
                "h1_title": cfg.get("h1_title"),
                "seo_summary": cfg.get("seo_summary"),
                "editorial_content": cfg.get("editorial_content"),
                "tags": json.dumps(cfg.get("tags", [])),
                "faq_items": json.dumps(cfg.get("faq_items", [])),
                "schema_type": cfg.get("schema_type", "WebPage"),
                "extra_meta": json.dumps(cfg.get("extra_meta", {})),
            },
        )


def downgrade():
    op.execute(sa.text("DROP TABLE IF EXISTS seo_page_configs"))
