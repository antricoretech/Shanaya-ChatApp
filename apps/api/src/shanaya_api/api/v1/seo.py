"""Public read-only SEO configuration endpoints for Next.js SSR metadata and on-page SEO."""
from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import SeoPageConfig
from shanaya_api.seo_defaults import DEFAULT_SEO_CONFIGS, SEO_ROUTE_ORDER

router = APIRouter(prefix="/seo", tags=["seo"])


def serialize_seo_row(row: SeoPageConfig | None, route_key: str) -> dict:
    base = dict(DEFAULT_SEO_CONFIGS.get(route_key, DEFAULT_SEO_CONFIGS["home"]))
    if row is None:
        return base
    return {
        "route_key": row.route_key,
        "meta_title": row.meta_title,
        "meta_description": row.meta_description,
        "keywords": list(row.keywords or []),
        "og_title": row.og_title,
        "og_description": row.og_description,
        "og_image_url": row.og_image_url,
        "canonical_path": row.canonical_path,
        "robots_index": bool(row.robots_index),
        "robots_follow": bool(row.robots_follow),
        "h1_title": row.h1_title,
        "seo_summary": row.seo_summary,
        "editorial_content": row.editorial_content,
        "tags": list(row.tags or []),
        "faq_items": list(row.faq_items or []),
        "schema_type": row.schema_type or "WebPage",
        "extra_meta": dict(row.extra_meta or {}),
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("")
async def get_all_seo_configs(request: Request):
    """Return all route SEO configs plus global SEO settings."""
    rows_by_key: dict[str, SeoPageConfig] = {}
    try:
        async with request.app.state.resources.sessions() as session:
            rows = (await session.scalars(select(SeoPageConfig))).all()
            rows_by_key = {row.route_key: row for row in rows}
    except Exception:
        rows_by_key = {}

    keys = list(dict.fromkeys([*SEO_ROUTE_ORDER, *rows_by_key.keys()]))
    items = [serialize_seo_row(rows_by_key.get(key), key) for key in keys]
    return {"items": items, "by_route": {item["route_key"]: item for item in items}}


@router.get("/{route_key}")
async def get_seo_config(request: Request, route_key: str):
    """Return SEO config for a single route_key (e.g., global, home, chat, discover, moments, membership)."""
    key = route_key.strip().lower()
    if key not in DEFAULT_SEO_CONFIGS:
        raise ApiError(404, "seo_route_not_found", f"Unknown SEO route '{route_key}'.")

    row: SeoPageConfig | None = None
    try:
        async with request.app.state.resources.sessions() as session:
            row = await session.get(SeoPageConfig, key)
    except Exception:
        row = None

    return serialize_seo_row(row, key)
