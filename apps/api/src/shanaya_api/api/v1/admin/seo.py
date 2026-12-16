"""Admin SEO & Metadata management endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from shanaya_api.api.v1.seo import serialize_seo_row
from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import SeoPageConfig, utcnow
from shanaya_api.seo_defaults import DEFAULT_SEO_CONFIGS, SEO_ROUTE_ORDER

router = APIRouter()


class FaqItemInput(BaseModel):
    question: str = Field(min_length=3, max_length=240)
    answer: str = Field(min_length=3, max_length=1200)


class AdminSeoUpdateInput(BaseModel):
    meta_title: str = Field(min_length=2, max_length=160)
    meta_description: str = Field(min_length=10, max_length=320)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    og_title: str | None = Field(default=None, max_length=160)
    og_description: str | None = Field(default=None, max_length=320)
    og_image_url: str | None = Field(default=None, max_length=512)
    canonical_path: str | None = Field(default=None, max_length=255)
    robots_index: bool = True
    robots_follow: bool = True
    h1_title: str | None = Field(default=None, max_length=200)
    seo_summary: str | None = Field(default=None, max_length=1000)
    editorial_content: str | None = Field(default=None, max_length=4000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    faq_items: list[FaqItemInput] = Field(default_factory=list, max_length=15)
    schema_type: str = Field(default="WebPage", max_length=40)
    extra_meta: dict[str, Any] = Field(default_factory=dict)


@router.get("/seo")
async def admin_list_seo(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("seo:read")),
):
    async with request.app.state.resources.sessions() as session:
        rows = (await session.scalars(select(SeoPageConfig))).all()
        rows_by_key = {row.route_key: row for row in rows}
    keys = list(dict.fromkeys([*SEO_ROUTE_ORDER, *rows_by_key.keys()]))
    return {"items": [serialize_seo_row(rows_by_key.get(key), key) for key in keys]}


@router.put("/seo/{route_key}")
async def admin_update_seo(
    request: Request,
    route_key: str,
    payload: AdminSeoUpdateInput,
    admin: AdminIdentity = Depends(require_admin("seo:write")),
):
    key = route_key.strip().lower()
    if key not in DEFAULT_SEO_CONFIGS:
        raise ApiError(404, "seo_route_not_found", f"Unsupported SEO route '{route_key}'.")

    clean_keywords = [k.strip() for k in payload.keywords if k.strip()]
    clean_tags = [t.strip() for t in payload.tags if t.strip()]
    clean_faqs = [{"question": f.question.strip(), "answer": f.answer.strip()} for f in payload.faq_items]

    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            row = await session.get(SeoPageConfig, key)
            if row is None:
                row = SeoPageConfig(route_key=key)
                session.add(row)
            row.meta_title = payload.meta_title.strip()
            row.meta_description = payload.meta_description.strip()
            row.keywords = clean_keywords
            row.og_title = payload.og_title.strip() if payload.og_title else None
            row.og_description = payload.og_description.strip() if payload.og_description else None
            row.og_image_url = payload.og_image_url.strip() if payload.og_image_url else None
            row.canonical_path = payload.canonical_path.strip() if payload.canonical_path else None
            row.robots_index = payload.robots_index
            row.robots_follow = payload.robots_follow
            row.h1_title = payload.h1_title.strip() if payload.h1_title else None
            row.seo_summary = payload.seo_summary.strip() if payload.seo_summary else None
            row.editorial_content = payload.editorial_content.strip() if payload.editorial_content else None
            row.tags = clean_tags
            row.faq_items = clean_faqs
            row.schema_type = payload.schema_type.strip() or "WebPage"
            row.extra_meta = payload.extra_meta or {}
            row.updated_at = utcnow()
            row.updated_by_admin_id = admin.admin_id

            await log_admin_action(
                session,
                admin=admin,
                action="seo.config.updated",
                resource_type="seo_page_config",
                resource_id=key,
                details={
                    "meta_title": row.meta_title,
                    "robots_index": row.robots_index,
                    "tags_count": len(clean_tags),
                    "faq_count": len(clean_faqs),
                },
                request=request,
            )
        await session.refresh(row)
        return {"item": serialize_seo_row(row, key)}


@router.post("/seo/{route_key}/reset")
async def admin_reset_seo(
    request: Request,
    route_key: str,
    admin: AdminIdentity = Depends(require_admin("seo:write")),
):
    key = route_key.strip().lower()
    if key not in DEFAULT_SEO_CONFIGS:
        raise ApiError(404, "seo_route_not_found", f"Unsupported SEO route '{route_key}'.")

    defaults = DEFAULT_SEO_CONFIGS[key]
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            row = await session.get(SeoPageConfig, key)
            if row is None:
                row = SeoPageConfig(route_key=key)
                session.add(row)
            row.meta_title = defaults["meta_title"]
            row.meta_description = defaults["meta_description"]
            row.keywords = list(defaults.get("keywords", []))
            row.og_title = defaults.get("og_title")
            row.og_description = defaults.get("og_description")
            row.og_image_url = defaults.get("og_image_url")
            row.canonical_path = defaults.get("canonical_path")
            row.robots_index = bool(defaults.get("robots_index", True))
            row.robots_follow = bool(defaults.get("robots_follow", True))
            row.h1_title = defaults.get("h1_title")
            row.seo_summary = defaults.get("seo_summary")
            row.editorial_content = defaults.get("editorial_content")
            row.tags = list(defaults.get("tags", []))
            row.faq_items = list(defaults.get("faq_items", []))
            row.schema_type = defaults.get("schema_type", "WebPage")
            row.extra_meta = dict(defaults.get("extra_meta", {}))
            row.updated_at = utcnow()
            row.updated_by_admin_id = admin.admin_id

            await log_admin_action(
                session,
                admin=admin,
                action="seo.config.reset",
                resource_type="seo_page_config",
                resource_id=key,
                details={},
                request=request,
            )
        await session.refresh(row)
        return {"item": serialize_seo_row(row, key)}
