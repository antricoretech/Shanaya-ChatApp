"""Admin membership plans, moments media, and discover releases endpoints."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy import select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import CatalogMedia, Release, utcnow
from shanaya_api.discover_feed import (
    ALLOWED_AUDIO_EXTS,
    ALLOWED_IMAGE_EXTS,
    ALLOWED_VIDEO_EXTS,
    load_discover_posts,
    new_post_id,
    now_iso,
    save_discover_posts,
    upload_dir,
)
from shanaya_api.schemas.admin import (
    AdminMediaCreateInput,
    AdminPlanUpdateInput,
    AdminReleaseCreateInput,
)

router = APIRouter()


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
                "category": m.category,
                "required_plan": m.required_plan,
                "status": m.status,
                "created_at": m.created_at.isoformat(),
            }
            for m in items
        ]


@router.post("/media")
async def create_media_item(
    request: Request,
    payload: AdminMediaCreateInput,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    now = utcnow()
    media_id = uuid4()
    asset_key = f"moments/{media_id}.svg"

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
                "release_at": r.release_at.isoformat(),
                "required_plan": r.required_plan,
                "status": r.status,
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
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1000">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{payload.color_start}"/>'
        f'<stop offset="100%" stop-color="{payload.color_end}"/>'
        f'</linearGradient></defs><rect width="100%" height="100%" fill="url(#g)"/>'
        f'<text x="50%" y="50%" fill="#fff" font-size="24" text-anchor="middle">{payload.title}</text></svg>'
    )
    sha = hashlib.sha256(svg.encode("utf-8")).hexdigest()

    async with request.app.state.resources.sessions() as db, db.begin():
        item = Release(
            id=rel_id,
            title=payload.title,
            kind=payload.kind,
            category=payload.category,
            release_at=payload.release_at,
            required_plan=payload.required_plan,
            status="scheduled",
            content_type="image/svg+xml",
            sha256=sha,
            byte_size=len(svg.encode("utf-8")),
            created_at=now,
        )
        db.add(item)
        await log_admin_action(
            db, admin, "release_create", "release", str(rel_id),
            {"title": payload.title, "release_at": payload.release_at.isoformat()}, request
        )

    return {"status": "scheduled", "id": str(rel_id), "title": payload.title}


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


@router.get("/discover/posts")
async def list_admin_discover_posts(request: Request, admin: AdminIdentity = Depends(require_admin("discover:read"))):
    media_root = request.app.state.settings.media_storage_dir.resolve()
    return load_discover_posts(media_root)


@router.post("/discover/posts")
async def create_admin_discover_post(
    request: Request,
    title: str = Form(...),
    caption: str = Form(""),
    kind: str = Form("photo"),
    audio_label: str = Form("Original audio · Shanaya Mehra"),
    chat_prompt: str = Form(""),
    status: str = Form("published"),
    files: list[UploadFile] = File(default=[]),
    audio_file: UploadFile | None = File(default=None),
    admin: AdminIdentity = Depends(require_admin("discover:write")),
):
    if kind not in {"photo", "reel", "carousel"}:
        raise ApiError(400, "invalid_kind", "Kind must be photo, reel, or carousel.")
    if status not in {"published", "draft", "archived"}:
        raise ApiError(400, "invalid_status", "Status must be published, draft, or archived.")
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
        out_name = f"{uuid4().hex}{ext}"
        (dest / out_name).write_bytes(raw)
        saved_urls.append(f"/api/v1/discover/media/{out_name}")

    saved_audio_url: str | None = None
    if audio_file and audio_file.filename:
        a_ext = Path(audio_file.filename).suffix.lower()
        if a_ext not in ALLOWED_AUDIO_EXTS:
            raise ApiError(400, "unsupported_audio_type", f"Unsupported audio extension '{a_ext}'.")
        a_raw = await audio_file.read()
        if a_raw:
            if len(a_raw) > 20 * 1024 * 1024:
                raise ApiError(400, "invalid_file_size", "Audio file must be under 20 MB.")
            a_name = f"{uuid4().hex}{a_ext}"
            (dest / a_name).write_bytes(a_raw)
            saved_audio_url = f"/api/v1/discover/media/{a_name}"

    post = {
        "id": new_post_id(),
        "title": title.strip(),
        "caption": caption.strip(),
        "kind": kind,
        "media_urls": saved_urls,
        "audio_url": saved_audio_url,
        "audio_label": audio_label.strip() or "Original audio · Shanaya Mehra",
        "chat_prompt": chat_prompt.strip() or f"Tell me about {title.strip()}!",
        "likes": 0,
        "status": status,
        "created_at": now_iso(),
    }

    posts = load_discover_posts(media_root)
    posts.insert(0, post)
    save_discover_posts(media_root, posts)

    async with request.app.state.resources.sessions() as db, db.begin():
        await log_admin_action(
            db, admin, "discover_post_create", "discover_post", post["id"],
            {"title": post["title"], "kind": kind, "files": len(saved_urls), "has_audio": bool(saved_audio_url)},
            request,
        )
    return post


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
