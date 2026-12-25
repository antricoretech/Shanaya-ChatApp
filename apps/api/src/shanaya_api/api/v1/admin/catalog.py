"""Admin membership plans, moments media, and discover releases endpoints."""
from __future__ import annotations

import hashlib
import json
import mimetypes
import re
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import case, delete, func, select

from shanaya_api.api.v1.catalog import _get_or_create_webp_thumb
from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (CatalogMedia, DiscoverUserInteraction, MomentCollection,
                                   MomentCollectionItem, Release, utcnow)
from shanaya_api.discover_feed import (
    ALLOWED_AUDIO_EXTS,
    ALLOWED_IMAGE_EXTS,
    ALLOWED_VIDEO_EXTS,
    load_discover_posts,
    new_post_id,
    now_iso,
    parse_iso_datetime,
    save_discover_posts,
    upload_dir,
    validate_media_magic_bytes,
)
from shanaya_api.schemas.admin import (
    AdminMediaCreateInput,
    AdminPlanUpdateInput,
    AdminReleaseCreateInput,
)

router = APIRouter()

_VALID_PLANS = {"Free", "Premium", "Premium Plus"}
_VALID_STATUSES = {"draft", "published", "archived"}
_VALID_RELEASE_STATUSES = {"draft", "scheduled", "published", "archived"}
_DISCOVER_VALID_STATUSES = {"draft", "scheduled", "published", "archived"}


def _build_svg(title: str, color_start: str, color_end: str) -> bytes:
    safe = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1000">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{color_start}"/>'
        f'<stop offset="100%" stop-color="{color_end}"/>'
        f'</linearGradient></defs><rect width="100%" height="100%" fill="url(#g)"/>'
        f'<text x="50%" y="50%" fill="#fff" font-size="24" text-anchor="middle">{safe}</text></svg>'
    ).encode("utf-8")


def _write_asset_bytes(media_root: Path, key: str, raw: bytes) -> None:
    target = (media_root / key).resolve()
    root = media_root.resolve()
    if root not in target.parents:
        raise ApiError(400, "invalid_asset_key", "Invalid asset storage key.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)


def _remove_managed_asset(media_root: Path, key: str | None) -> None:
    if not key:
        return
    root = media_root.resolve()
    target = (root / key).resolve()
    if root in target.parents and target.is_file():
        target.unlink(missing_ok=True)


async def _save_uploaded_asset(
    media_root: Path,
    subdir: str,
    file: UploadFile,
    allowed_exts: set[str],
    max_bytes: int,
) -> tuple[str, str]:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in allowed_exts:
        raise ApiError(400, "unsupported_file_type", f"Unsupported file extension '{ext}'.")
    raw = await file.read()
    if not raw or len(raw) > max_bytes:
        raise ApiError(400, "invalid_file_size", f"File must be non-empty and under {max_bytes // (1024 * 1024)} MB.")
    if not validate_media_magic_bytes(ext, raw):
        raise ApiError(400, "unsupported_file_signature", f"File contents do not match declared '{ext}' format.")
    key = f"{subdir}/{uuid4().hex}{ext}"
    _write_asset_bytes(media_root, key, raw)
    guessed, _ = mimetypes.guess_type(key)
    return key, guessed or "application/octet-stream"


@router.get("/membership/plans")
async def list_plans(request: Request, admin: AdminIdentity = Depends(require_admin("membership:read"))):
    catalog = request.app.state.plan_catalog
    return {
        "simulator_enabled": True,
        "plans": [
            {
                "key": p.code,
                "name": p.label,
                "price_inr": p.price_inr,
                "photos_per_month": p.photos,
                "videos_per_month": p.videos,
                "perks": list(p.features),
            }
            for p in catalog.plans
        ],
    }


@router.put("/membership/plans/{plan_key}")
async def update_plan(
    request: Request,
    plan_key: str,
    payload: AdminPlanUpdateInput,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    cfg_path = request.app.state.settings.membership_plan_config_path
    if not cfg_path or not Path(cfg_path).exists():
        raise ApiError(503, "config_unavailable", "Local plan config file path is not configured.")

    path = Path(cfg_path)
    data = json.loads(path.read_text(encoding="utf-8"))

    plan_entry = next((p for p in data.get("plans", []) if p.get("key") == plan_key), None)
    if not plan_entry:
        raise ApiError(404, "plan_not_found", f"Plan '{plan_key}' not found.")

    plan_entry["price_inr"] = payload.price_inr
    plan_entry["photos_per_month"] = payload.photos
    plan_entry["videos_per_month"] = payload.videos

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    from shanaya_api.membership.plans import load_plan_catalog
    request.app.state.plan_catalog = load_plan_catalog(cfg_path)

    async with request.app.state.resources.sessions() as db, db.begin():
        await log_admin_action(
            db, admin, "plan_update", "membership_plan", plan_key,
            payload.model_dump(), request
        )

    return {"status": "updated", "plan_key": plan_key, "plan": plan_entry}


@router.get("/media")
async def list_media_catalog(request: Request, admin: AdminIdentity = Depends(require_admin("moments:read"))):
    async with request.app.state.resources.sessions() as db:
        items = (await db.execute(
            select(CatalogMedia).order_by(CatalogMedia.created_at.desc())
        )).scalars().all()

        return [
            {
                "id": str(m.id),
                "title": m.title,
                "collection": m.collection,
                "kind": m.kind,
                "category": m.category,
                "description": m.description,
                "duration": m.duration,
                "required_plan": m.required_plan,
                "credit_price": m.credit_price,
                "status": m.status,
                "synthetic": m.synthetic,
                "preview_url": f"/api/v1/admin/media/{m.id}/preview",
                "created_at": m.created_at.isoformat(),
            }
            for m in items
        ]


@router.get("/media/{media_id}/preview")
async def preview_admin_media_item(
    request: Request,
    media_id: UUID,
    variant: str = "preview",
    admin: AdminIdentity = Depends(require_admin("moments:read")),
):
    async with request.app.state.resources.sessions() as db:
        item = await db.scalar(select(CatalogMedia).where(CatalogMedia.id == media_id))
        if not item:
            raise ApiError(404, "media_not_found", "Media record not found.")
        key = item.full_asset_key if variant == "full" else item.preview_asset_key
        media_root = request.app.state.settings.media_storage_dir.resolve()
        target = (media_root / key).resolve()
        if media_root not in target.parents or not target.is_file():
            raise ApiError(404, "not_found", "Asset file not found.")
        guessed, _ = mimetypes.guess_type(target.name)
        return FileResponse(target, media_type=guessed or item.content_type or "application/octet-stream")


@router.post("/media")
async def create_media_item(
    request: Request,
    payload: AdminMediaCreateInput,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    now = utcnow()
    media_id = uuid4()
    asset_key = f"moments/{media_id}.svg"
    media_root = request.app.state.settings.media_storage_dir.resolve()
    _write_asset_bytes(media_root, asset_key, _build_svg(payload.title, payload.color_start, payload.color_end))

    async with request.app.state.resources.sessions() as db, db.begin():
        item = CatalogMedia(
            id=media_id,
            title=payload.title,
            collection=payload.collection,
            kind="photo",
            category=payload.category,
            description=payload.description or payload.title,
            required_plan=payload.required_plan,
            preview_asset_key=asset_key,
            full_asset_key=asset_key,
            content_type="image/svg+xml",
            status="published",
            synthetic=True,
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        await log_admin_action(
            db, admin, "media_create", "catalog_media", str(media_id),
            {"title": payload.title, "collection": payload.collection}, request
        )

    return {"status": "created", "id": str(media_id), "title": payload.title}


class AdminMomentGenerateInput(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    prompt: str = Field(min_length=5, max_length=1000)
    collection: str = Field(default="Shanaya's Looks", max_length=80)
    category: str = Field(default="lifestyle", max_length=60)
    required_plan: str = "Free"
    credit_price: int = Field(default=0, ge=0, le=50000)
    description: str = Field(default="", max_length=500)
    status: str = "published"
    aspect_ratio: str = "3:4"


@router.post("/media/generate")
async def generate_media_item_with_pixverse(
    request: Request,
    payload: AdminMomentGenerateInput,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    """Generate a Moments photo via PixVerse and save it to CatalogMedia."""
    if payload.required_plan not in _VALID_PLANS:
        raise ApiError(400, "invalid_plan", "Required plan must be Free, Premium, or Premium Plus.")
    if payload.status not in _VALID_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be draft, published, or archived.")

    from shanaya_api.discover_daily import generate_pixverse_image_bytes
    from shanaya_api.runtime_settings import build_effective_settings

    async with request.app.state.resources.sessions() as db, db.begin():
        effective, _ = await build_effective_settings(request.app.state.settings, db)
        if not getattr(effective, "ai_gen_moments_enabled", True):
            raise ApiError(403, "ai_generation_disabled", "PixVerse AI generation for Moments is disabled in Admin Settings.")

        raw_bytes, ext, model_used = await generate_pixverse_image_bytes(
            payload.prompt.strip(),
            effective,
            aspect_ratio=payload.aspect_ratio or getattr(effective, "ai_gen_default_aspect_ratio", "3:4"),
        )
        media_root = effective.media_storage_dir.resolve()
        media_id = uuid4()
        asset_key = f"moments/{media_id}{ext}"
        _write_asset_bytes(media_root, asset_key, raw_bytes)
        guessed, _ = mimetypes.guess_type(asset_key)
        now = utcnow()
        item = CatalogMedia(
            id=media_id,
            title=payload.title.strip(),
            collection=payload.collection.strip() or "Shanaya's Looks",
            kind="photo",
            category=payload.category.strip() or "lifestyle",
            description=(payload.description or "").strip() or payload.title.strip(),
            required_plan=payload.required_plan,
            credit_price=max(0, int(payload.credit_price or 0)),
            preview_asset_key=asset_key,
            full_asset_key=asset_key,
            content_type=guessed or "image/jpeg",
            status=payload.status,
            synthetic=False,
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        await log_admin_action(
            db,
            admin,
            "media_ai_generate",
            "catalog_media",
            str(media_id),
            {"title": item.title, "model_used": model_used, "status": item.status},
            request,
        )
    return {
        "status": item.status,
        "id": str(media_id),
        "title": item.title,
        "model_used": model_used,
        "preview_url": f"/api/v1/admin/media/{media_id}/preview",
    }


@router.post("/media/upload")
async def upload_media_item(
    request: Request,
    title: str = Form(...),
    collection: str = Form("Noir Collection"),
    kind: str = Form("photo"),
    category: str = Form("lifestyle"),
    required_plan: str = Form("Free"),
    credit_price: int = Form(0),
    description: str = Form(""),
    duration: str = Form(""),
    status: str = Form("published"),
    file: UploadFile = File(...),
    preview_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    if kind not in {"photo", "video"}:
        raise ApiError(400, "invalid_kind", "Kind must be photo or video.")
    if required_plan not in _VALID_PLANS:
        raise ApiError(400, "invalid_plan", "Required plan must be Free, Premium, or Premium Plus.")
    if status not in _VALID_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be draft, published, or archived.")

    media_root = request.app.state.settings.media_storage_dir.resolve()
    allowed_exts = ALLOWED_VIDEO_EXTS if kind == "video" else ALLOWED_IMAGE_EXTS
    max_bytes = 100 * 1024 * 1024 if kind == "video" else 25 * 1024 * 1024
    full_key, content_type = await _save_uploaded_asset(media_root, "moments", file, allowed_exts, max_bytes)

    if preview_file and preview_file.filename:
        preview_key, _ = await _save_uploaded_asset(media_root, "moments", preview_file, ALLOWED_IMAGE_EXTS, 15 * 1024 * 1024)
    elif kind == "photo":
        preview_key = full_key
    else:
        preview_key = f"moments/{uuid4().hex}-cover.svg"
        _write_asset_bytes(media_root, preview_key, _build_svg(title.strip() or "Video Moment", "#302642", "#9275a8"))

    now = utcnow()
    media_id = uuid4()
    clean_title = title.strip()
    async with request.app.state.resources.sessions() as db, db.begin():
        item = CatalogMedia(
            id=media_id,
            title=clean_title,
            collection=collection.strip() or "Noir Collection",
            kind=kind,
            category=category.strip() or "Moments",
            description=description.strip() or clean_title,
            required_plan=required_plan,
            credit_price=max(0, credit_price),
            preview_asset_key=preview_key,
            full_asset_key=full_key,
            content_type=content_type,
            duration=duration.strip() or None if kind == "video" else None,
            status=status,
            synthetic=False,
            provenance="Admin uploaded media asset",
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        await log_admin_action(
            db, admin, "media_upload", "catalog_media", str(media_id),
            {"title": clean_title, "kind": kind, "required_plan": required_plan, "status": status},
            request,
        )
    return {"status": "created", "id": str(media_id), "title": clean_title}


@router.patch("/media/{media_id}")
async def update_media_item(
    request: Request,
    media_id: UUID,
    title: str | None = Form(default=None),
    collection: str | None = Form(default=None),
    kind: str | None = Form(default=None),
    category: str | None = Form(default=None),
    required_plan: str | None = Form(default=None),
    credit_price: int | None = Form(default=None),
    description: str | None = Form(default=None),
    duration: str | None = Form(default=None),
    status: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    preview_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    async with request.app.state.resources.sessions() as db, db.begin():
        item = await db.scalar(select(CatalogMedia).where(CatalogMedia.id == media_id))
        if not item:
            raise ApiError(404, "media_not_found", "Media record not found.")

        target_kind = kind if kind is not None else item.kind
        if target_kind not in {"photo", "video"}:
            raise ApiError(400, "invalid_kind", "Kind must be photo or video.")
        if required_plan is not None and required_plan not in _VALID_PLANS:
            raise ApiError(400, "invalid_plan", "Required plan must be Free, Premium, or Premium Plus.")
        if status is not None and status not in _VALID_STATUSES:
            raise ApiError(400, "invalid_status", "Status must be draft, published, or archived.")

        if title is not None and title.strip():
            item.title = title.strip()
        if collection is not None and collection.strip():
            item.collection = collection.strip()
        item.kind = target_kind
        if category is not None and category.strip():
            item.category = category.strip()
        if required_plan is not None:
            item.required_plan = required_plan
        if credit_price is not None:
            item.credit_price = max(0, credit_price)
        if description is not None:
            item.description = description.strip() or item.title
        if duration is not None:
            item.duration = duration.strip() or None if target_kind == "video" else None
        if status is not None:
            item.status = status

        if file and file.filename:
            allowed_exts = ALLOWED_VIDEO_EXTS if target_kind == "video" else ALLOWED_IMAGE_EXTS
            max_bytes = 100 * 1024 * 1024 if target_kind == "video" else 25 * 1024 * 1024
            new_full_key, new_ct = await _save_uploaded_asset(media_root, "moments", file, allowed_exts, max_bytes)
            old_full = item.full_asset_key
            item.full_asset_key = new_full_key
            item.content_type = new_ct
            item.synthetic = False
            if target_kind == "photo" and not (preview_file and preview_file.filename):
                if item.preview_asset_key != old_full:
                    _remove_managed_asset(media_root, item.preview_asset_key)
                item.preview_asset_key = new_full_key
            if old_full != new_full_key:
                _remove_managed_asset(media_root, old_full)

        if preview_file and preview_file.filename:
            new_preview_key, _ = await _save_uploaded_asset(media_root, "moments", preview_file, ALLOWED_IMAGE_EXTS, 15 * 1024 * 1024)
            if item.preview_asset_key != item.full_asset_key:
                _remove_managed_asset(media_root, item.preview_asset_key)
            item.preview_asset_key = new_preview_key

        item.updated_at = utcnow()
        await log_admin_action(
            db, admin, "media_update", "catalog_media", str(media_id),
            {"title": item.title, "kind": item.kind, "required_plan": item.required_plan, "status": item.status},
            request,
        )
    return {"status": "updated", "id": str(media_id)}


@router.delete("/media/{media_id}")
async def delete_media_item(
    request: Request,
    media_id: UUID,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    async with request.app.state.resources.sessions() as db, db.begin():
        item = await db.scalar(select(CatalogMedia).where(CatalogMedia.id == media_id))
        if not item:
            raise ApiError(404, "media_not_found", "Media record not found.")
        title = item.title
        preview_key = item.preview_asset_key
        full_key = item.full_asset_key
        await db.delete(item)
        await log_admin_action(db, admin, "media_delete", "catalog_media", str(media_id), {"title": title}, request)
    _remove_managed_asset(media_root, preview_key)
    if full_key != preview_key:
        _remove_managed_asset(media_root, full_key)
    return {"status": "deleted", "id": str(media_id)}


def _slugify_collection(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:90] or "collection"


@router.get("/moments/collections")
async def list_admin_moment_collections(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("moments:read")),
):
    async with request.app.state.resources.sessions() as db:
        cols = (
            await db.scalars(
                select(MomentCollection).order_by(
                    MomentCollection.featured.desc(),
                    MomentCollection.featured_order.asc(),
                    MomentCollection.sort_order.asc(),
                    MomentCollection.created_at.desc(),
                )
            )
        ).all()
        col_ids = [c.id for c in cols]
        items_by_col: dict[UUID, list[tuple[UUID, str, str]]] = {cid: [] for cid in col_ids}
        if col_ids:
            rows = (
                await db.execute(
                    select(MomentCollectionItem.collection_id, CatalogMedia.id, CatalogMedia.kind, CatalogMedia.status)
                    .join(CatalogMedia, CatalogMedia.id == MomentCollectionItem.media_id)
                    .where(MomentCollectionItem.collection_id.in_(col_ids))
                    .order_by(MomentCollectionItem.sort_order.asc(), MomentCollectionItem.created_at.asc())
                )
            ).all()
            for cid, mid, mkind, mstatus in rows:
                items_by_col.setdefault(cid, []).append((mid, mkind, mstatus))
        result = []
        for col in cols:
            entries = items_by_col.get(col.id, [])
            cover_url = None
            if col.cover_asset_key:
                cover_url = f"/api/v1/moments/collections/{col.id}/cover"
            elif col.cover_media_id:
                cover_url = f"/api/v1/media/{col.cover_media_id}/asset?variant=preview"
            elif entries:
                cover_url = f"/api/v1/media/{entries[0][0]}/asset?variant=preview"
            result.append({
                "id": str(col.id),
                "slug": col.slug,
                "title": col.title,
                "description": col.description,
                "cover_media_id": str(col.cover_media_id) if col.cover_media_id else None,
                "cover_image_url": cover_url,
                "featured": bool(col.featured),
                "featured_order": int(col.featured_order),
                "sort_order": int(col.sort_order),
                "status": col.status,
                "publish_at": col.publish_at.isoformat() if col.publish_at else None,
                "media_ids": [str(mid) for mid, _, _ in entries],
                "photo_count": sum(1 for _, k, s in entries if k == "photo" and s == "published"),
                "video_count": sum(1 for _, k, s in entries if k == "video" and s == "published"),
                "total_count": len(entries),
                "created_at": col.created_at.isoformat(),
            })
        return result


@router.post("/moments/collections")
async def create_admin_moment_collection(
    request: Request,
    title: str = Form(...),
    slug: str = Form(""),
    description: str = Form(""),
    cover_media_id: str | None = Form(default=None),
    featured: bool = Form(False),
    featured_order: int = Form(0),
    sort_order: int = Form(0),
    status: str = Form("published"),
    publish_at: str | None = Form(default=None),
    media_ids: str = Form("[]"),
    cover_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    if status not in _VALID_RELEASE_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be draft, scheduled, published, or archived.")
    parsed_publish_at: datetime | None = None
    if publish_at and publish_at.strip():
        parsed_publish_at = parse_iso_datetime(publish_at.strip())
        if parsed_publish_at is None:
            raise ApiError(400, "invalid_publish_at", "publish_at must be a valid ISO-8601 timestamp.")
    elif status == "scheduled":
        raise ApiError(400, "missing_publish_at", "Scheduled collections require a publish_at timestamp.")

    try:
        raw_ids = json.loads(media_ids) if media_ids else []
        ordered_media_ids = [UUID(str(x)) for x in raw_ids]
    except Exception:
        raise ApiError(400, "invalid_media_ids", "media_ids must be a JSON array of media UUIDs.")

    parsed_cover_id: UUID | None = None
    if cover_media_id and cover_media_id.strip():
        try:
            parsed_cover_id = UUID(cover_media_id.strip())
        except ValueError:
            raise ApiError(400, "invalid_cover_media_id", "cover_media_id must be a valid UUID.")

    media_root = request.app.state.settings.media_storage_dir.resolve()
    cover_key: str | None = None
    if cover_file and cover_file.filename:
        cover_key, _ = await _save_uploaded_asset(media_root, "moments", cover_file, ALLOWED_IMAGE_EXTS, 15 * 1024 * 1024)

    async with request.app.state.resources.sessions() as db, db.begin():
        if ordered_media_ids:
            existing = set((await db.scalars(select(CatalogMedia.id).where(CatalogMedia.id.in_(ordered_media_ids)))).all())
            missing = [str(mid) for mid in ordered_media_ids if mid not in existing]
            if missing:
                raise ApiError(400, "invalid_media_ids", f"Unknown media IDs: {', '.join(missing[:5])}")
        if parsed_cover_id is not None:
            exists_cover = await db.scalar(select(CatalogMedia.id).where(CatalogMedia.id == parsed_cover_id))
            if exists_cover is None:
                raise ApiError(400, "invalid_cover_media_id", "Cover media record not found.")

        base_slug = _slugify_collection(slug or title)
        candidate = base_slug
        suffix = 2
        while await db.scalar(select(MomentCollection.id).where(MomentCollection.slug == candidate)) is not None:
            candidate = f"{base_slug[:84]}-{suffix}"
            suffix += 1

        col = MomentCollection(
            slug=candidate,
            title=title.strip()[:120],
            description=description.strip()[:500],
            cover_media_id=parsed_cover_id,
            cover_asset_key=cover_key,
            featured=bool(featured),
            featured_order=int(featured_order),
            sort_order=int(sort_order),
            status=status,
            publish_at=parsed_publish_at,
        )
        db.add(col)
        await db.flush()
        for idx, mid in enumerate(ordered_media_ids):
            db.add(MomentCollectionItem(collection_id=col.id, media_id=mid, sort_order=idx))
        await log_admin_action(
            db, admin, "moment_collection_create", "moment_collection", str(col.id),
            {"title": col.title, "slug": col.slug, "status": col.status, "items": len(ordered_media_ids)},
            request,
        )
    return {"status": "created", "id": str(col.id), "slug": col.slug}


@router.patch("/moments/collections/{collection_id}")
async def update_admin_moment_collection(
    collection_id: UUID,
    request: Request,
    title: str | None = Form(default=None),
    slug: str | None = Form(default=None),
    description: str | None = Form(default=None),
    cover_media_id: str | None = Form(default=None),
    featured: bool | None = Form(default=None),
    featured_order: int | None = Form(default=None),
    sort_order: int | None = Form(default=None),
    status: str | None = Form(default=None),
    publish_at: str | None = Form(default=None),
    media_ids: str | None = Form(default=None),
    cover_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    if status is not None and status not in _VALID_RELEASE_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be draft, scheduled, published, or archived.")
    media_root = request.app.state.settings.media_storage_dir.resolve()
    new_cover_key: str | None = None
    if cover_file and cover_file.filename:
        new_cover_key, _ = await _save_uploaded_asset(media_root, "moments", cover_file, ALLOWED_IMAGE_EXTS, 15 * 1024 * 1024)

    async with request.app.state.resources.sessions() as db, db.begin():
        col = await db.scalar(select(MomentCollection).where(MomentCollection.id == collection_id))
        if col is None:
            raise ApiError(404, "not_found", "Collection not found.")
        if title is not None and title.strip():
            col.title = title.strip()[:120]
        if slug is not None and slug.strip():
            candidate = _slugify_collection(slug)
            conflict = await db.scalar(select(MomentCollection.id).where(MomentCollection.slug == candidate, MomentCollection.id != collection_id))
            if conflict is not None:
                raise ApiError(409, "slug_conflict", "Collection slug already exists.")
            col.slug = candidate
        if description is not None:
            col.description = description.strip()[:500]
        if cover_media_id is not None:
            if cover_media_id.strip() == "":
                col.cover_media_id = None
            else:
                try:
                    cid = UUID(cover_media_id.strip())
                except ValueError:
                    raise ApiError(400, "invalid_cover_media_id", "cover_media_id must be a valid UUID.")
                if await db.scalar(select(CatalogMedia.id).where(CatalogMedia.id == cid)) is None:
                    raise ApiError(400, "invalid_cover_media_id", "Cover media record not found.")
                col.cover_media_id = cid
        if new_cover_key is not None:
            if col.cover_asset_key:
                _remove_managed_asset(media_root, col.cover_asset_key)
            col.cover_asset_key = new_cover_key
        if featured is not None:
            col.featured = bool(featured)
        if featured_order is not None:
            col.featured_order = int(featured_order)
        if sort_order is not None:
            col.sort_order = int(sort_order)
        if publish_at is not None:
            if publish_at.strip() == "":
                col.publish_at = None
            else:
                parsed_dt = parse_iso_datetime(publish_at.strip())
                if parsed_dt is None:
                    raise ApiError(400, "invalid_publish_at", "publish_at must be a valid ISO-8601 timestamp.")
                col.publish_at = parsed_dt
        if status is not None:
            col.status = status
        if col.status == "scheduled" and col.publish_at is None:
            raise ApiError(400, "missing_publish_at", "Scheduled collections require a publish_at timestamp.")

        if media_ids is not None:
            try:
                raw_ids = json.loads(media_ids)
                ordered_media_ids = [UUID(str(x)) for x in raw_ids]
            except Exception:
                raise ApiError(400, "invalid_media_ids", "media_ids must be a JSON array of media UUIDs.")
            if ordered_media_ids:
                existing = set((await db.scalars(select(CatalogMedia.id).where(CatalogMedia.id.in_(ordered_media_ids)))).all())
                missing = [str(mid) for mid in ordered_media_ids if mid not in existing]
                if missing:
                    raise ApiError(400, "invalid_media_ids", f"Unknown media IDs: {', '.join(missing[:5])}")
            await db.execute(delete(MomentCollectionItem).where(MomentCollectionItem.collection_id == col.id))
            for idx, mid in enumerate(ordered_media_ids):
                db.add(MomentCollectionItem(collection_id=col.id, media_id=mid, sort_order=idx))

        col.updated_at = utcnow()
        await log_admin_action(
            db, admin, "moment_collection_update", "moment_collection", str(col.id),
            {"title": col.title, "status": col.status, "featured": col.featured},
            request,
        )
    return {"status": "updated", "id": str(collection_id)}


@router.delete("/moments/collections/{collection_id}")
async def delete_admin_moment_collection(
    collection_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    async with request.app.state.resources.sessions() as db, db.begin():
        col = await db.scalar(select(MomentCollection).where(MomentCollection.id == collection_id))
        if col is None:
            raise ApiError(404, "not_found", "Collection not found.")
        title = col.title
        cover_key = col.cover_asset_key
        await db.delete(col)
        await log_admin_action(db, admin, "moment_collection_delete", "moment_collection", str(collection_id), {"title": title}, request)
    if cover_key:
        _remove_managed_asset(media_root, cover_key)
    return {"status": "deleted", "id": str(collection_id)}

    _remove_managed_asset(media_root, preview_key)
    if full_key != preview_key:
        _remove_managed_asset(media_root, full_key)
    return {"status": "deleted", "id": str(media_id)}


@router.post("/media/{media_id}/publish")
async def publish_media_item(
    request: Request,
    media_id: UUID,
    admin: AdminIdentity = Depends(require_admin("moments:publish")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        media = (await db.execute(select(CatalogMedia).where(CatalogMedia.id == media_id))).scalar_one_or_none()
        if not media:
            raise ApiError(404, "media_not_found", "Media record not found.")

        media.status = "published"
        await log_admin_action(db, admin, "media_publish", "catalog_media", str(media_id), {"title": media.title}, request)

    return {"status": "published", "id": str(media_id)}


@router.post("/media/{media_id}/archive")
async def archive_media_item(
    request: Request,
    media_id: UUID,
    admin: AdminIdentity = Depends(require_admin("moments:archive")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        media = (await db.execute(select(CatalogMedia).where(CatalogMedia.id == media_id))).scalar_one_or_none()
        if not media:
            raise ApiError(404, "media_not_found", "Media record not found.")

        media.status = "archived"
        await log_admin_action(db, admin, "media_archive", "catalog_media", str(media_id), {"title": media.title}, request)

    return {"status": "archived", "id": str(media_id)}


@router.get("/releases")
async def list_releases_catalog(request: Request, admin: AdminIdentity = Depends(require_admin("discover:read"))):
    async with request.app.state.resources.sessions() as db:
        items = (await db.execute(
            select(Release).order_by(Release.release_at.desc())
        )).scalars().all()

        return [
            {
                "id": str(r.id),
                "title": r.title,
                "kind": r.kind,
                "category": r.category,
                "description": r.description,
                "release_at": r.release_at.isoformat(),
                "required_plan": r.required_plan,
                "status": r.status,
                "synthetic": r.synthetic,
                "image_url": f"/api/v1/releases/{r.id}/asset" if r.hero_asset_key else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in items
        ]


@router.post("/releases")
async def create_release_item(
    request: Request,
    payload: AdminReleaseCreateInput,
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    now = utcnow()
    rel_id = uuid4()
    asset_key = f"releases/{rel_id}.svg"
    media_root = request.app.state.settings.media_storage_dir.resolve()
    _write_asset_bytes(media_root, asset_key, _build_svg(payload.title, payload.color_start, payload.color_end))

    async with request.app.state.resources.sessions() as db, db.begin():
        item = Release(
            id=rel_id,
            title=payload.title,
            kind=payload.kind,
            category=payload.category,
            release_at=payload.release_at,
            required_plan=payload.required_plan,
            description=payload.title,
            hero_asset_key=asset_key,
            status="scheduled",
            synthetic=True,
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        await log_admin_action(
            db, admin, "release_create", "release", str(rel_id),
            {"title": payload.title, "release_at": payload.release_at.isoformat()}, request
        )

    return {"status": "scheduled", "id": str(rel_id), "title": payload.title}


@router.post("/releases/upload")
async def upload_release_item(
    request: Request,
    title: str = Form(...),
    kind: str = Form("Photo collection"),
    category: str = Form("Stories"),
    release_at: str = Form(...),
    required_plan: str = Form("Free"),
    description: str = Form(""),
    status: str = Form("scheduled"),
    image_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    if required_plan not in _VALID_PLANS:
        raise ApiError(400, "invalid_plan", "Required plan must be Free, Premium, or Premium Plus.")
    if status not in _VALID_RELEASE_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be draft, scheduled, published, or archived.")
    try:
        parsed_release_at = datetime.fromisoformat(release_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApiError(400, "invalid_release_at", "Invalid release_at timestamp.") from exc

    media_root = request.app.state.settings.media_storage_dir.resolve()
    rel_id = uuid4()
    clean_title = title.strip()
    if image_file and image_file.filename:
        hero_key, _ = await _save_uploaded_asset(media_root, "releases", image_file, ALLOWED_IMAGE_EXTS, 20 * 1024 * 1024)
        is_synthetic = False
    else:
        hero_key = f"releases/{rel_id}.svg"
        _write_asset_bytes(media_root, hero_key, _build_svg(clean_title or "Coming Soon", "#5f3d58", "#c77d96"))
        is_synthetic = True

    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        item = Release(
            id=rel_id,
            title=clean_title,
            kind=kind.strip() or "Photo collection",
            category=category.strip() or "Stories",
            release_at=parsed_release_at,
            required_plan=required_plan,
            description=description.strip() or clean_title,
            hero_asset_key=hero_key,
            status=status,
            synthetic=is_synthetic,
            provenance="Admin uploaded release" if not is_synthetic else "Admin scheduled release",
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        await log_admin_action(
            db, admin, "release_create", "release", str(rel_id),
            {"title": clean_title, "release_at": parsed_release_at.isoformat(), "status": status}, request
        )
    return {"status": status, "id": str(rel_id), "title": clean_title}


@router.patch("/releases/{release_id}")
async def update_release_item(
    request: Request,
    release_id: UUID,
    title: str | None = Form(default=None),
    kind: str | None = Form(default=None),
    category: str | None = Form(default=None),
    release_at: str | None = Form(default=None),
    required_plan: str | None = Form(default=None),
    credit_price: int | None = Form(default=None),
    description: str | None = Form(default=None),
    status: str | None = Form(default=None),
    image_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    async with request.app.state.resources.sessions() as db, db.begin():
        rel = await db.scalar(select(Release).where(Release.id == release_id))
        if not rel:
            raise ApiError(404, "release_not_found", "Release record not found.")
        if required_plan is not None and required_plan not in _VALID_PLANS:
            raise ApiError(400, "invalid_plan", "Required plan must be Free, Premium, or Premium Plus.")
        if status is not None and status not in _VALID_RELEASE_STATUSES:
            raise ApiError(400, "invalid_status", "Status must be draft, scheduled, published, or archived.")
        if release_at is not None and release_at.strip():
            try:
                rel.release_at = datetime.fromisoformat(release_at.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ApiError(400, "invalid_release_at", "Invalid release_at timestamp.") from exc

        if title is not None and title.strip():
            rel.title = title.strip()
        if kind is not None and kind.strip():
            rel.kind = kind.strip()
        if category is not None and category.strip():
            rel.category = category.strip()
        if required_plan is not None:
            rel.required_plan = required_plan
        if description is not None:
            rel.description = description.strip() or rel.title
        if status is not None:
            rel.status = status
        if image_file and image_file.filename:
            new_key, _ = await _save_uploaded_asset(media_root, "releases", image_file, ALLOWED_IMAGE_EXTS, 20 * 1024 * 1024)
            _remove_managed_asset(media_root, rel.hero_asset_key)
            rel.hero_asset_key = new_key
            rel.synthetic = False
        rel.updated_at = utcnow()
        await log_admin_action(
            db, admin, "release_update", "release", str(release_id),
            {"title": rel.title, "status": rel.status}, request
        )
    return {"status": "updated", "id": str(release_id)}


@router.delete("/releases/{release_id}")
async def delete_release_item(
    request: Request,
    release_id: UUID,
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    async with request.app.state.resources.sessions() as db, db.begin():
        rel = await db.scalar(select(Release).where(Release.id == release_id))
        if not rel:
            raise ApiError(404, "release_not_found", "Release record not found.")
        title = rel.title
        hero_key = rel.hero_asset_key
        await db.delete(rel)
        await log_admin_action(db, admin, "release_delete", "release", str(release_id), {"title": title}, request)
    _remove_managed_asset(media_root, hero_key)
    return {"status": "deleted", "id": str(release_id)}


@router.post("/releases/{release_id}/publish")
async def publish_release_item(
    request: Request,
    release_id: UUID,
    admin: AdminIdentity = Depends(require_admin("discover:publish")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        rel = (await db.execute(select(Release).where(Release.id == release_id))).scalar_one_or_none()
        if not rel:
            raise ApiError(404, "release_not_found", "Release record not found.")

        rel.status = "published"
        await log_admin_action(db, admin, "release_publish", "release", str(release_id), {"title": rel.title}, request)

    return {"status": "published", "id": str(release_id)}


@router.post("/releases/{release_id}/archive")
async def archive_release_item(
    request: Request,
    release_id: UUID,
    admin: AdminIdentity = Depends(require_admin("discover:archive")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        rel = (await db.execute(select(Release).where(Release.id == release_id))).scalar_one_or_none()
        if not rel:
            raise ApiError(404, "release_not_found", "Release record not found.")

        rel.status = "archived"
        await log_admin_action(db, admin, "release_archive", "release", str(release_id), {"title": rel.title}, request)

    return {"status": "archived", "id": str(release_id)}


class AdminReleaseGenerateInput(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    prompt: str = Field(min_length=5, max_length=1000)
    kind: str = Field(default="Photo collection", max_length=60)
    category: str = Field(default="Stories", max_length=60)
    release_at: str | None = None
    required_plan: str = "Free"
    description: str = Field(default="", max_length=500)
    status: str = "scheduled"
    aspect_ratio: str = "3:4"


@router.post("/releases/generate")
async def generate_release_with_pixverse(
    request: Request,
    payload: AdminReleaseGenerateInput,
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    """Generate a Release cover image via PixVerse and create the scheduled/published Release."""
    if payload.required_plan not in _VALID_PLANS:
        raise ApiError(400, "invalid_plan", "Required plan must be Free, Premium, or Premium Plus.")
    if payload.status not in _VALID_RELEASE_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be draft, scheduled, published, or archived.")

    from datetime import timedelta
    from shanaya_api.discover_daily import generate_pixverse_image_bytes
    from shanaya_api.runtime_settings import build_effective_settings

    now = utcnow()
    if payload.release_at and payload.release_at.strip():
        try:
            release_dt = datetime.fromisoformat(payload.release_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ApiError(400, "invalid_release_at", "Invalid release_at timestamp.") from exc
    else:
        release_dt = now + timedelta(days=1)

    async with request.app.state.resources.sessions() as db, db.begin():
        effective, _ = await build_effective_settings(request.app.state.settings, db)
        if not getattr(effective, "ai_gen_releases_enabled", True):
            raise ApiError(403, "ai_generation_disabled", "PixVerse AI generation for Releases is disabled in Admin Settings.")

        raw_bytes, ext, model_used = await generate_pixverse_image_bytes(
            payload.prompt.strip(),
            effective,
            aspect_ratio=payload.aspect_ratio or getattr(effective, "ai_gen_default_aspect_ratio", "3:4"),
        )
        media_root = effective.media_storage_dir.resolve()
        rel_id = uuid4()
        hero_key = f"releases/{rel_id}{ext}"
        _write_asset_bytes(media_root, hero_key, raw_bytes)
        rel = Release(
            id=rel_id,
            title=payload.title.strip(),
            kind=payload.kind.strip() or "Photo collection",
            category=payload.category.strip() or "Stories",
            release_at=release_dt,
            required_plan=payload.required_plan,
            description=(payload.description or "").strip() or payload.title.strip(),
            hero_asset_key=hero_key,
            status=payload.status,
            synthetic=False,
            created_at=now,
            updated_at=now,
        )
        db.add(rel)
        await log_admin_action(
            db,
            admin,
            "release_ai_generate",
            "release",
            str(rel_id),
            {"title": rel.title, "model_used": model_used, "status": rel.status},
            request,
        )
    return {"status": rel.status, "id": str(rel_id), "title": rel.title, "model_used": model_used}


class AdminDiscoverConfigInput(BaseModel):
    enabled: bool | None = None
    auto_publish: bool | None = None
    posts_per_day: int | None = Field(default=None, ge=1, le=4)
    interval_hours: int | None = Field(default=None, ge=1, le=12)
    start_time_ist: str | None = Field(default=None, max_length=10)
    ai_gen_discover_enabled: bool | None = None
    ai_gen_moments_enabled: bool | None = None
    ai_gen_releases_enabled: bool | None = None
    ai_gen_default_aspect_ratio: str | None = None


class AdminDiscoverGenerateInput(BaseModel):
    prompt: str | None = Field(default=None, max_length=1000)
    title: str | None = Field(default=None, max_length=90)
    caption: str | None = Field(default=None, max_length=400)
    status: str | None = None
    aspect_ratio: str | None = None


@router.get("/discover/posts")
async def list_admin_discover_posts(request: Request, admin: AdminIdentity = Depends(require_admin("discover:read"))):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    post_ids = [str(p["id"]) for p in posts if p.get("id")]
    metrics: dict[str, tuple[int, int]] = {}
    if post_ids:
        async with request.app.state.resources.sessions() as db:
            rows = (
                await db.execute(
                    select(
                        DiscoverUserInteraction.post_id,
                        func.coalesce(func.sum(case((DiscoverUserInteraction.liked.is_(True), 1), else_=0)), 0),
                        func.coalesce(func.sum(case((DiscoverUserInteraction.saved.is_(True), 1), else_=0)), 0),
                    )
                    .where(DiscoverUserInteraction.post_id.in_(post_ids))
                    .group_by(DiscoverUserInteraction.post_id)
                )
            ).all()
            metrics = {str(pid): (int(likes or 0), int(saves or 0)) for pid, likes, saves in rows}
    enriched = []
    for p in posts:
        pid = str(p.get("id", ""))
        likes_count, saves_count = metrics.get(pid, (0, 0))
        item = dict(p)
        item["likes"] = likes_count
        item["saves"] = saves_count
        enriched.append(item)
    return enriched


@router.get("/discover/daily-status")
async def get_daily_discover_status(request: Request, admin: AdminIdentity = Depends(require_admin("discover:read"))):
    from datetime import datetime
    from shanaya_api.discover_daily import IST, _get_setting_value, compute_daily_ist_slots
    from shanaya_api.runtime_settings import build_effective_settings

    async with request.app.state.resources.sessions() as db:
        effective, _ = await build_effective_settings(request.app.state.settings, db)
        enabled = bool(getattr(effective, "discover_daily_enabled", False))
        auto_publish = bool(getattr(effective, "discover_daily_auto_publish", True))
        posts_per_day = int(getattr(effective, "discover_daily_posts_per_day", 3) or 3)
        interval_hours = int(getattr(effective, "discover_daily_interval_hours", 6) or 6)
        start_time_ist = str(getattr(effective, "discover_daily_start_time_ist", "00:15") or "00:15")
        last_run = await _get_setting_value(db, effective, "discover_daily_last_run_ist", None)
        today_ist = datetime.now(IST).strftime("%Y-%m-%d")
        completed_raw = await _get_setting_value(db, effective, "discover_daily_completed_slots_ist", [])
        completed_today = [
            str(x) for x in (completed_raw if isinstance(completed_raw, list) else [])
            if str(x).startswith(f"{today_ist}#")
        ]
    slots = compute_daily_ist_slots(start_time_ist, posts_per_day, interval_hours)
    slots_ist = [dt.strftime("%H:%M IST") for dt in slots]
    return {
        "enabled": enabled,
        "auto_publish": auto_publish,
        "posts_per_day": posts_per_day,
        "interval_hours": interval_hours,
        "start_time_ist": start_time_ist,
        "slots_ist": slots_ist,
        "completed_slots_today": len(completed_today),
        "image_provider_mode": getattr(effective, "image_provider_mode", "disabled"),
        "pixverse_image_model": getattr(effective, "pixverse_image_model", "seedream-4.0"),
        "ai_gen_discover_enabled": bool(getattr(effective, "ai_gen_discover_enabled", True)),
        "ai_gen_moments_enabled": bool(getattr(effective, "ai_gen_moments_enabled", True)),
        "ai_gen_releases_enabled": bool(getattr(effective, "ai_gen_releases_enabled", True)),
        "ai_gen_default_aspect_ratio": str(getattr(effective, "ai_gen_default_aspect_ratio", "3:4")),
        "schedule_ist": f"{' · '.join(slots_ist)} ({len(slots)}/day, every {interval_hours}h)",
        "last_run_ist": last_run,
    }


@router.put("/discover/daily-config")
async def update_daily_discover_config(
    request: Request,
    payload: AdminDiscoverConfigInput,
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    from shanaya_api.discover_daily import _set_setting_value
    from shanaya_api.runtime_settings import apply_runtime_settings_to_app

    async with request.app.state.resources.sessions() as db, db.begin():
        mapping = {
            "discover_daily_enabled": payload.enabled,
            "discover_daily_auto_publish": payload.auto_publish,
            "discover_daily_posts_per_day": payload.posts_per_day,
            "discover_daily_interval_hours": payload.interval_hours,
            "discover_daily_start_time_ist": payload.start_time_ist.strip() if payload.start_time_ist else None,
            "ai_gen_discover_enabled": payload.ai_gen_discover_enabled,
            "ai_gen_moments_enabled": payload.ai_gen_moments_enabled,
            "ai_gen_releases_enabled": payload.ai_gen_releases_enabled,
            "ai_gen_default_aspect_ratio": payload.ai_gen_default_aspect_ratio,
        }
        updated_keys = []
        for key, value in mapping.items():
            if value is not None:
                await _set_setting_value(db, key, value)
                updated_keys.append(key)
        await apply_runtime_settings_to_app(request.app, db)
        await log_admin_action(
            db,
            admin,
            "discover_daily_config_update",
            "runtime_settings",
            "discover_schedule",
            {"updated_keys": updated_keys},
            request,
        )
    return await get_daily_discover_status(request, admin)


@router.post("/discover/generate-daily")
async def trigger_daily_discover_now(
    request: Request,
    payload: AdminDiscoverGenerateInput | None = Body(default=None),
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    from shanaya_api.discover_daily import generate_and_save_daily_discover_post
    async with request.app.state.resources.sessions() as db, db.begin():
        post = await generate_and_save_daily_discover_post(
            db,
            request.app.state.settings,
            force_status=payload.status if payload and payload.status in _VALID_STATUSES else None,
            custom_prompt=payload.prompt if payload else None,
            custom_title=payload.title if payload else None,
            custom_caption=payload.caption if payload else None,
            aspect_ratio=payload.aspect_ratio if payload else None,
        )
        await log_admin_action(
            db,
            admin,
            "discover_daily_generate",
            "discover_post",
            post["id"],
            {"title": post["title"], "provider_used": post.get("provider_used"), "status": post.get("status")},
            request,
        )
    return post


class AdminMomentDailyConfigInput(BaseModel):
    enabled: bool | None = None
    schedule_time_ist: str | None = Field(default=None, max_length=10)
    interval_days: int | None = Field(default=None, ge=1, le=14)


class AdminMomentDailyGenerateInput(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    prompt: str | None = Field(default=None, max_length=1000)
    collection: str | None = Field(default=None, max_length=80)
    required_plan: str | None = Field(default=None, max_length=30)
    aspect_ratio: str | None = Field(default=None, max_length=10)


@router.get("/moments/daily-status")
async def get_daily_moments_status(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("moments:read")),
):
    from shanaya_api.discover_daily import IST, _get_setting_value
    from shanaya_api.moments_daily import ensure_upcoming_moment_releases
    from shanaya_api.runtime_settings import build_effective_settings

    async with request.app.state.resources.sessions() as db, db.begin():
        effective, _ = await build_effective_settings(request.app.state.settings, db)
        enabled = bool(getattr(effective, "moment_daily_enabled", True))
        schedule_time_ist = str(getattr(effective, "moment_schedule_time_ist", "09:00") or "09:00")
        interval_days = int(getattr(effective, "moment_schedule_interval_days", 1) or 1)
        last_run = await _get_setting_value(db, effective, "moment_daily_last_run_ist", None)
        upcoming = await ensure_upcoming_moment_releases(db, effective, count=15) if enabled else list(
            (
                await db.scalars(
                    select(Release)
                    .where(Release.status == "scheduled", Release.release_at >= utcnow())
                    .order_by(Release.release_at.asc(), Release.id.asc())
                    .limit(15)
                )
            ).all()
        )
        return {
            "enabled": enabled,
            "schedule_time_ist": schedule_time_ist,
            "interval_days": interval_days,
            "last_run_ist": last_run,
            "upcoming_releases": [
                {
                    "id": str(rel.id),
                    "title": rel.title,
                    "category": rel.category,
                    "required_plan": rel.required_plan,
                    "release_at": rel.release_at.isoformat(),
                    "release_ist": rel.release_at.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST"),
                }
                for rel in upcoming
            ],
        }


@router.put("/moments/daily-config")
async def update_daily_moments_config(
    request: Request,
    payload: AdminMomentDailyConfigInput,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    from shanaya_api.discover_daily import _set_setting_value
    from shanaya_api.runtime_settings import apply_runtime_settings_to_app

    async with request.app.state.resources.sessions() as db, db.begin():
        mapping = {
            "moment_daily_enabled": payload.enabled,
            "moment_schedule_time_ist": payload.schedule_time_ist.strip() if payload.schedule_time_ist else None,
            "moment_schedule_interval_days": payload.interval_days,
        }
        updated_keys = []
        for key, value in mapping.items():
            if value is not None:
                await _set_setting_value(db, key, value)
                updated_keys.append(key)
        await apply_runtime_settings_to_app(request.app, db)
        await log_admin_action(
            db,
            admin,
            "moment_daily_config_update",
            "runtime_settings",
            "moments_schedule",
            {"updated_keys": updated_keys},
            request,
        )
    return await get_daily_moments_status(request, admin)


@router.post("/moments/generate-now")
async def trigger_daily_moment_now(
    request: Request,
    payload: AdminMomentDailyGenerateInput | None = Body(default=None),
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    from shanaya_api.moments_daily import generate_and_publish_moment_drop

    async with request.app.state.resources.sessions() as db, db.begin():
        next_scheduled = (
            await db.scalar(
                select(Release)
                .where(Release.status == "scheduled")
                .order_by(Release.release_at.asc(), Release.id.asc())
                .limit(1)
            )
        )
        result = await generate_and_publish_moment_drop(
            db,
            request.app.state.settings,
            release=next_scheduled if not (payload and (payload.title or payload.prompt)) else None,
            custom_title=payload.title if payload else None,
            custom_prompt=payload.prompt if payload else None,
            required_plan=payload.required_plan if payload else None,
            collection_name=payload.collection if payload else None,
            aspect_ratio=payload.aspect_ratio if payload else None,
        )
        await log_admin_action(
            db,
            admin,
            "moment_daily_generate",
            "catalog_media",
            result["media_id"],
            {
                "title": result["title"],
                "provider_used": result.get("provider_used"),
                "release_id": result.get("release_id"),
            },
            request,
        )
    return result


@router.post("/discover/posts")
async def create_admin_discover_post(
    request: Request,
    title: str = Form(...),
    caption: str = Form(""),
    kind: str = Form("photo"),
    audio_label: str = Form("Original audio · Shanaya Mehra"),
    chat_prompt: str = Form(""),
    status: str = Form("published"),
    publish_at: str | None = Form(default=None),
    alt_text: str | None = Form(default=None),
    sort_order: int = Form(0),
    files: list[UploadFile] = File(default=[]),
    poster_file: UploadFile | None = File(default=None),
    audio_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    if kind not in {"photo", "reel", "carousel"}:
        raise ApiError(400, "invalid_kind", "Kind must be photo, reel, or carousel.")
    if status not in _DISCOVER_VALID_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be published, scheduled, draft, or archived.")
    normalized_publish_at: str | None = None
    if publish_at and publish_at.strip():
        parsed_dt = parse_iso_datetime(publish_at.strip())
        if parsed_dt is None:
            raise ApiError(400, "invalid_publish_at", "publish_at must be a valid ISO-8601 timestamp.")
        normalized_publish_at = parsed_dt.isoformat()
    elif status == "scheduled":
        raise ApiError(400, "missing_publish_at", "Scheduled posts require a valid publish_at timestamp.")
    if not files:
        raise ApiError(400, "missing_media", "Upload at least one image or video file.")
    if kind == "carousel" and len(files) < 2:
        raise ApiError(400, "carousel_requires_multiple", "Carousel posts require at least 2 images.")

    media_root = request.app.state.settings.media_storage_dir.resolve()
    dest = upload_dir(media_root)
    saved_urls: list[str] = []

    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        allowed = ALLOWED_VIDEO_EXTS if kind == "reel" else ALLOWED_IMAGE_EXTS
        if ext not in allowed:
            raise ApiError(400, "unsupported_file_type", f"Unsupported file extension '{ext}' for {kind}.")
        raw = await f.read()
        if not raw or len(raw) > 50 * 1024 * 1024:
            raise ApiError(400, "invalid_file_size", "Each file must be non-empty and under 50 MB.")
        if not validate_media_magic_bytes(ext, raw):
            raise ApiError(400, "unsupported_file_signature", f"File contents do not match declared '{ext}' format.")
        out_name = f"{uuid4().hex}{ext}"
        (dest / out_name).write_bytes(raw)
        saved_urls.append(f"/api/v1/discover/media/{out_name}")

    saved_poster_url: str | None = None
    if poster_file and poster_file.filename:
        p_ext = Path(poster_file.filename).suffix.lower()
        if p_ext not in ALLOWED_IMAGE_EXTS:
            raise ApiError(400, "unsupported_poster_type", f"Unsupported poster image extension '{p_ext}'.")
        p_raw = await poster_file.read()
        if p_raw:
            if len(p_raw) > 15 * 1024 * 1024:
                raise ApiError(400, "invalid_file_size", "Poster image must be under 15 MB.")
            if not validate_media_magic_bytes(p_ext, p_raw):
                raise ApiError(400, "unsupported_file_signature", f"Poster contents do not match '{p_ext}' format.")
            p_name = f"{uuid4().hex}{p_ext}"
            (dest / p_name).write_bytes(p_raw)
            saved_poster_url = f"/api/v1/discover/media/{p_name}"

    saved_audio_url: str | None = None
    if audio_file and audio_file.filename:
        a_ext = Path(audio_file.filename).suffix.lower()
        if a_ext not in ALLOWED_AUDIO_EXTS:
            raise ApiError(400, "unsupported_audio_type", f"Unsupported audio extension '{a_ext}'.")
        a_raw = await audio_file.read()
        if a_raw:
            if len(a_raw) > 20 * 1024 * 1024:
                raise ApiError(400, "invalid_file_size", "Audio file must be under 20 MB.")
            if not validate_media_magic_bytes(a_ext, a_raw):
                raise ApiError(400, "unsupported_file_signature", f"Audio contents do not match '{a_ext}' format.")
            a_name = f"{uuid4().hex}{a_ext}"
            (dest / a_name).write_bytes(a_raw)
            saved_audio_url = f"/api/v1/discover/media/{a_name}"

    post = {
        "id": new_post_id(),
        "title": title.strip(),
        "caption": caption.strip(),
        "kind": kind,
        "media_urls": saved_urls,
        "poster_url": saved_poster_url,
        "alt_text": alt_text.strip() if alt_text and alt_text.strip() else None,
        "audio_url": saved_audio_url,
        "audio_label": audio_label.strip() or "Original audio · Shanaya Mehra",
        "chat_prompt": chat_prompt.strip() or f"Tell me about {title.strip()}!",
        "likes": 0,
        "saves": 0,
        "status": status,
        "publish_at": normalized_publish_at,
        "sort_order": int(sort_order),
        "created_at": now_iso(),
    }

    posts = load_discover_posts(media_root)
    posts.insert(0, post)
    save_discover_posts(media_root, posts)

    async with request.app.state.resources.sessions() as db, db.begin():
        await log_admin_action(
            db, admin, "discover_post_create", "discover_post", post["id"],
            {"title": post["title"], "kind": kind, "status": status, "files": len(saved_urls), "has_audio": bool(saved_audio_url)},
            request,
        )
    return post


@router.patch("/discover/posts/{post_id}")
async def update_admin_discover_post(
    post_id: str,
    request: Request,
    title: str | None = Form(default=None),
    caption: str | None = Form(default=None),
    kind: str | None = Form(default=None),
    audio_label: str | None = Form(default=None),
    chat_prompt: str | None = Form(default=None),
    status: str | None = Form(default=None),
    publish_at: str | None = Form(default=None),
    alt_text: str | None = Form(default=None),
    sort_order: int | None = Form(default=None),
    files: list[UploadFile] = File(default=[]),
    poster_file: UploadFile | None = File(default=None),
    audio_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    target = next((p for p in posts if p.get("id") == post_id), None)
    if not target:
        raise ApiError(404, "not_found", "Discover post not found.")

    next_kind = kind if kind is not None else target.get("kind", "photo")
    if next_kind not in {"photo", "reel", "carousel"}:
        raise ApiError(400, "invalid_kind", "Kind must be photo, reel, or carousel.")
    if status is not None and status not in _DISCOVER_VALID_STATUSES:
        raise ApiError(400, "invalid_status", "Status must be published, scheduled, draft, or archived.")
    if publish_at is not None:
        if publish_at.strip() == "":
            target["publish_at"] = None
        else:
            parsed_dt = parse_iso_datetime(publish_at.strip())
            if parsed_dt is None:
                raise ApiError(400, "invalid_publish_at", "publish_at must be a valid ISO-8601 timestamp.")
            target["publish_at"] = parsed_dt.isoformat()
    if (status == "scheduled" or (status is None and target.get("status") == "scheduled")) and not target.get("publish_at"):
        raise ApiError(400, "missing_publish_at", "Scheduled posts require a valid publish_at timestamp.")

    valid_files = [f for f in files if f and f.filename]
    if valid_files:
        if next_kind == "carousel" and len(valid_files) < 2:
            raise ApiError(400, "carousel_requires_multiple", "Carousel posts require at least 2 images.")
        dest = upload_dir(media_root)
        saved_urls: list[str] = []
        allowed = ALLOWED_VIDEO_EXTS if next_kind == "reel" else ALLOWED_IMAGE_EXTS
        for f in valid_files:
            ext = Path(f.filename or "").suffix.lower()
            if ext not in allowed:
                raise ApiError(400, "unsupported_file_type", f"Unsupported file extension '{ext}' for {next_kind}.")
            raw = await f.read()
            if not raw or len(raw) > 50 * 1024 * 1024:
                raise ApiError(400, "invalid_file_size", "Each file must be non-empty and under 50 MB.")
            if not validate_media_magic_bytes(ext, raw):
                raise ApiError(400, "unsupported_file_signature", f"File contents do not match declared '{ext}' format.")
            out_name = f"{uuid4().hex}{ext}"
            (dest / out_name).write_bytes(raw)
            saved_urls.append(f"/api/v1/discover/media/{out_name}")
        target["media_urls"] = saved_urls

    if poster_file and poster_file.filename:
        p_ext = Path(poster_file.filename).suffix.lower()
        if p_ext not in ALLOWED_IMAGE_EXTS:
            raise ApiError(400, "unsupported_poster_type", f"Unsupported poster image extension '{p_ext}'.")
        p_raw = await poster_file.read()
        if p_raw:
            if len(p_raw) > 15 * 1024 * 1024:
                raise ApiError(400, "invalid_file_size", "Poster image must be under 15 MB.")
            dest = upload_dir(media_root)
            p_name = f"{uuid4().hex}{p_ext}"
            (dest / p_name).write_bytes(p_raw)
            target["poster_url"] = f"/api/v1/discover/media/{p_name}"

    if audio_file and audio_file.filename:
        a_ext = Path(audio_file.filename).suffix.lower()
        if a_ext not in ALLOWED_AUDIO_EXTS:
            raise ApiError(400, "unsupported_audio_type", f"Unsupported audio extension '{a_ext}'.")
        a_raw = await audio_file.read()
        if a_raw:
            if len(a_raw) > 20 * 1024 * 1024:
                raise ApiError(400, "invalid_file_size", "Audio file must be under 20 MB.")
            dest = upload_dir(media_root)
            a_name = f"{uuid4().hex}{a_ext}"
            (dest / a_name).write_bytes(a_raw)
            target["audio_url"] = f"/api/v1/discover/media/{a_name}"

    if title is not None and title.strip():
        target["title"] = title.strip()
    if caption is not None:
        target["caption"] = caption.strip()
    target["kind"] = next_kind
    if alt_text is not None:
        target["alt_text"] = alt_text.strip() or None
    if sort_order is not None:
        target["sort_order"] = int(sort_order)
    if audio_label is not None:
        target["audio_label"] = audio_label.strip() or "Original audio · Shanaya Mehra"
    if chat_prompt is not None:
        target["chat_prompt"] = chat_prompt.strip() or f"Tell me about {target['title']}!"
    if status is not None:
        target["status"] = status

    save_discover_posts(media_root, posts)
    async with request.app.state.resources.sessions() as db, db.begin():
        await log_admin_action(
            db, admin, "discover_post_update", "discover_post", post_id,
            {"title": target.get("title"), "kind": target.get("kind"), "status": target.get("status")},
            request,
        )
    return target


@router.post("/discover/posts/{post_id}/publish")
async def publish_admin_discover_post(post_id: str, request: Request, admin: AdminIdentity = Depends(require_admin("discover:publish"))):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    for p in posts:
        if p.get("id") == post_id:
            p["status"] = "published"
            save_discover_posts(media_root, posts)
            async with request.app.state.resources.sessions() as db, db.begin():
                await log_admin_action(db, admin, "discover_post_publish", "discover_post", post_id, {"title": p.get("title")}, request)
            return {"status": "published", "id": post_id}
    raise ApiError(404, "not_found", "Discover post not found.")


@router.post("/discover/posts/{post_id}/archive")
async def archive_admin_discover_post(post_id: str, request: Request, admin: AdminIdentity = Depends(require_admin("discover:archive"))):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    for p in posts:
        if p.get("id") == post_id:
            p["status"] = "archived"
            save_discover_posts(media_root, posts)
            async with request.app.state.resources.sessions() as db, db.begin():
                await log_admin_action(db, admin, "discover_post_archive", "discover_post", post_id, {"title": p.get("title")}, request)
            return {"status": "archived", "id": post_id}
    raise ApiError(404, "not_found", "Discover post not found.")


@router.delete("/discover/posts/{post_id}")
async def delete_admin_discover_post(post_id: str, request: Request, admin: AdminIdentity = Depends(require_admin("discover:write"))):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    filtered = [p for p in posts if p.get("id") != post_id]
    if len(filtered) == len(posts):
        raise ApiError(404, "not_found", "Discover post not found.")
    save_discover_posts(media_root, filtered)
    async with request.app.state.resources.sessions() as db, db.begin():
        await log_admin_action(db, admin, "discover_post_delete", "discover_post", post_id, {}, request)
    return {"status": "deleted", "id": post_id}


@router.get("/discover/media/{filename}")
async def preview_admin_discover_media_file(
    filename: str,
    request: Request,
    variant: str = Query(default="full", pattern="^(preview|full)$"),
    admin: AdminIdentity = Depends(require_admin("discover:read")),
):
    """Serve any Discover media file (including draft/scheduled/archived) to authenticated admins, bypassing public prelaunch gate."""
    safe_name = Path(filename).name
    if safe_name != filename:
        raise ApiError(400, "invalid_filename", "Invalid filename.")
    media_root = request.app.state.settings.media_storage_dir.resolve()
    root = upload_dir(media_root).resolve()
    target = (root / safe_name).resolve()
    if root not in target.parents or not target.is_file():
        raise ApiError(404, "not_found", "Discover media file not found.")
    if variant == "preview":
        target = _get_or_create_webp_thumb(media_root, f"discover_{Path(safe_name).stem}", target)
    guessed, _ = mimetypes.guess_type(target.name)
    return FileResponse(
        target,
        media_type=guessed or "application/octet-stream",
        headers={
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )
