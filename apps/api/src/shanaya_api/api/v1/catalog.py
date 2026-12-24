import mimetypes
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from shanaya_api.auth.sessions import authenticated, current_identity, lock_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (CatalogMedia, ContentPack, ContentPackItem, Conversation, DiscoverUserInteraction, MediaFavorite, MediaUnlock,
                                   MomentCollection, MomentCollectionItem, Release, ReleaseInterest, ReleaseReminder, utcnow)
from shanaya_api.monetization.policy import (
    check_or_grant_resource_access,
    get_promo_granted_resource_ids,
)
from shanaya_api.discover_feed import is_post_visible_to_public, load_discover_posts, upload_dir
from shanaya_api.membership.plans import effective_plan
from shanaya_api.membership.service import ensure_subscription
from shanaya_api.schemas.catalog import (DiscoverFeedPage, DiscoverInteractionOutput, DiscoverPostOutput,
                                         GeneratedChatPhotoOutput, HomeOutput, InterestInput, InterestOutput,
                                         MomentCollectionDetailOutput, MomentCollectionOutput, MomentsPageOutput,
                                         RecentConversationOutput, MediaOutput, ReminderOutput, ReleaseOutput, ReleasePage)

router = APIRouter(tags=["Catalog and releases"])


def media_image_url(identifier: UUID) -> str:
    return f"/api/v1/media/{identifier}/asset?variant=preview"


def media_output(value, favorite=False, unlocked=False):
    return MediaOutput(id=value.id, title=value.title, kind=value.kind, collection=value.collection,
                       required_plan=value.required_plan, credit_price=getattr(value, "credit_price", 0),
                       category=value.category,
                       description=value.description, duration=value.duration,
                       image_url=media_image_url(value.id), is_favorite=favorite,
                       is_unlocked=unlocked, synthetic=value.synthetic)


def release_output(value, reminded=False):
    return ReleaseOutput(id=value.id, title=value.title, kind=value.kind, category=value.category,
                         release_at=value.release_at, required_plan=value.required_plan,
                         description=value.description,
                         image_url=f"/api/v1/releases/{value.id}/asset" if value.hero_asset_key else None,
                         reminded=reminded, synthetic=value.synthetic)


def asset_path(request: Request, key: str) -> Path:
    root = request.app.state.settings.media_storage_dir.resolve()
    path = (root / key).resolve()
    if root not in path.parents or not path.is_file():
        raise ApiError(404, "not_found", "Asset not found.")
    return path


@router.get("/media/public", response_model=list[MediaOutput])
async def list_public_media(request: Request, kind: str | None = Query(default=None, pattern="^(photo|video)$"),
                            category: str | None = Query(default=None, max_length=60), search: str | None = Query(default=None, max_length=80)):
    query = select(CatalogMedia).where(CatalogMedia.status == "published")
    if kind:
        query = query.where(CatalogMedia.kind == kind)
    if category:
        query = query.where(CatalogMedia.category == category)
    if search:
        query = query.where((CatalogMedia.title.ilike(f"%{search}%")) | (CatalogMedia.collection.ilike(f"%{search}%")))
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(query.order_by(CatalogMedia.created_at.desc(), CatalogMedia.id).limit(100))).all()
        return [media_output(item, False, False) for item in rows]


@router.get("/media", response_model=list[MediaOutput])
async def list_media(request: Request, kind: str | None = Query(default=None, pattern="^(photo|video)$"),
                     category: str | None = Query(default=None, max_length=60), search: str | None = Query(default=None, max_length=80),
                     favorites: bool = False, identity=Depends(authenticated)):
    query = select(CatalogMedia).where(CatalogMedia.status == "published")
    if kind:
        query = query.where(CatalogMedia.kind == kind)
    if category:
        query = query.where(CatalogMedia.category == category)
    if search:
        query = query.where((CatalogMedia.title.ilike(f"%{search}%")) | (CatalogMedia.collection.ilike(f"%{search}%")))
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(query.order_by(CatalogMedia.created_at.desc(), CatalogMedia.id).limit(100))).all()
        favs, unlocked_ids = await _viewer_media_flags(db, identity.user_id)
        if favorites:
            rows = [item for item in rows if item.id in favs]
        return [media_output(item, item.id in favs, item.id in unlocked_ids) for item in rows]


@router.get("/media/generated", response_model=list[GeneratedChatPhotoOutput])
async def list_generated_chat_photos(request: Request, identity=Depends(authenticated)):
    """Return all PixVerse/chat-generated photos belonging to the authenticated user's conversations."""
    media_root = request.app.state.settings.media_storage_dir.resolve() / "generated"
    if not media_root.is_dir():
        return []
    async with request.app.state.resources.sessions() as db:
        convs = (await db.execute(
            select(Conversation.id, Conversation.title)
            .where(Conversation.owner_id == identity.user_id, Conversation.archived_at.is_(None))
            .order_by(Conversation.updated_at.desc())
            .limit(100)
        )).all()
    items: list[GeneratedChatPhotoOutput] = []
    allowed_exts = {".jpg", ".jpeg", ".png", ".webp", ".svg"}
    for conv_id, conv_title in convs:
        conv_dir = media_root / str(conv_id)
        if not conv_dir.is_dir():
            continue
        for entry in conv_dir.iterdir():
            if entry.is_file() and entry.suffix.lower() in allowed_exts:
                stat = entry.stat()
                items.append(
                    GeneratedChatPhotoOutput(
                        conversation_id=conv_id,
                        conversation_title=conv_title,
                        filename=entry.name,
                        image_url=f"/api/v1/conversations/{conv_id}/generated-images/{entry.name}",
                        created_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                    )
                )
    items.sort(key=lambda item: item.created_at, reverse=True)
    return items[:120]


def _get_or_create_webp_thumb(media_root: Path, cache_key: str, source_path: Path) -> Path:
    """Return a cached 480px WebP thumbnail for image assets, falling back to source_path."""
    if source_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        return source_path
    thumb_dir = media_root.resolve() / "_thumbs"
    thumb_path = (thumb_dir / f"{cache_key}.webp").resolve()
    if thumb_dir not in thumb_path.parents:
        return source_path
    if not thumb_path.is_file() or thumb_path.stat().st_mtime < source_path.stat().st_mtime:
        thumb_dir.mkdir(parents=True, exist_ok=True)
        try:
            from PIL import Image, ImageOps
            with Image.open(source_path) as img:
                img = ImageOps.exif_transpose(img).convert("RGB")
                img.thumbnail((480, 960), Image.Resampling.LANCZOS)
                img.save(thumb_path, format="WEBP", quality=80, method=4)
        except Exception:
            thumb_path.unlink(missing_ok=True)
            import shutil
            import subprocess
            ffmpeg_bin = shutil.which("ffmpeg")
            if ffmpeg_bin:
                try:
                    subprocess.run(
                        [ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(source_path), "-vf", "scale='min(480,iw)':-2", "-q:v", "4", str(thumb_path)],
                        timeout=8,
                        check=True,
                    )
                except Exception:
                    thumb_path.unlink(missing_ok=True)
    if thumb_path.is_file() and thumb_path.stat().st_size > 0:
        return thumb_path
    return source_path


@router.get("/media/{media_id}/asset", name="media_asset")
async def media_asset(media_id: UUID, request: Request, variant: str = Query(default="preview", pattern="^(preview|full)$"), identity=Depends(current_identity)):
    async with request.app.state.resources.sessions() as db, db.begin():
        item = await db.scalar(select(CatalogMedia).where(CatalogMedia.id == media_id, CatalogMedia.status == "published"))
        if item is None:
            raise ApiError(404, "not_found", "Asset not found.")
        if variant == "full":
            if identity is None or not identity.user_id:
                raise ApiError(401, "authentication_required", "Sign in to view unlocked Moments.")
            subscription = await ensure_subscription(db, identity.user_id)
            unlocked = await db.scalar(select(MediaUnlock.id).where(
                MediaUnlock.owner_id == identity.user_id, MediaUnlock.media_id == item.id))
            if unlocked is None:
                promo_feat = "moments_videos" if item.kind == "video" else "moments_photos"
                promo_ok, _ = await check_or_grant_resource_access(
                    db,
                    identity.user_id,
                    feature_key=promo_feat,
                    resource_id=item.id,
                    consume_if_needed=True,
                )
                if not promo_ok:
                    pack_ids = (
                        await db.scalars(
                            select(ContentPackItem.pack_id)
                            .join(ContentPack, ContentPack.id == ContentPackItem.pack_id)
                            .where(ContentPackItem.media_id == item.id, ContentPack.is_active.is_(True))
                        )
                    ).all()
                    for pid in pack_ids:
                        pack_ok, _ = await check_or_grant_resource_access(
                            db,
                            identity.user_id,
                            feature_key="content_packs",
                            resource_id=pid,
                            consume_if_needed=False,
                        )
                        if pack_ok:
                            promo_ok = True
                            break
                if not promo_ok:
                    catalog = request.app.state.plan_catalog
                    plan, required = effective_plan(subscription, catalog), catalog.by_label.get(item.required_plan)
                    if required is None or catalog.plans.index(plan) < catalog.plans.index(required):
                        raise ApiError(403, "entitlement_required", "This Moment requires an eligible active membership.")
                    raise ApiError(403, "unlock_required", "Unlock this Moment with an available account entitlement first.")
        key = item.preview_asset_key if variant == "preview" else item.full_asset_key
        path = asset_path(request, key)
        if variant == "preview":
            path = _get_or_create_webp_thumb(request.app.state.settings.media_storage_dir, str(item.id), path)
        guessed, _ = mimetypes.guess_type(path.name)
        media_type = guessed or item.content_type or "application/octet-stream"
        cache_control = (
            "public, max-age=3600, stale-while-revalidate=86400"
            if variant == "preview"
            else "private, no-store"
        )
        headers = {"Cache-Control": cache_control, "X-Content-Type-Options": "nosniff"}
        if media_type == "image/svg+xml":
            headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        return FileResponse(path, media_type=media_type, headers=headers)


@router.post("/media/{media_id}/favorite", status_code=204)
async def favorite(media_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        item = await db.scalar(select(CatalogMedia.id).where(CatalogMedia.id == media_id, CatalogMedia.status == "published"))
        if item is None:
            raise ApiError(404, "not_found", "Moment not found.")
        exists = await db.scalar(select(MediaFavorite.id).where(MediaFavorite.owner_id == identity.user_id, MediaFavorite.media_id == media_id))
        if exists is None:
            db.add(MediaFavorite(owner_id=identity.user_id, media_id=media_id))
    return Response(status_code=204)


@router.delete("/media/{media_id}/favorite", status_code=204)
async def unfavorite(media_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        await db.execute(delete(MediaFavorite).where(MediaFavorite.owner_id == identity.user_id, MediaFavorite.media_id == media_id))
    return Response(status_code=204)


def _collection_is_public(col: MomentCollection, now: datetime) -> bool:
    if col.status == "published":
        return True
    if col.status == "scheduled" and col.publish_at is not None:
        return col.publish_at <= now
    return False


async def _viewer_media_flags(db, user_id: UUID | None) -> tuple[set[UUID], set[UUID]]:
    if user_id is None:
        return set(), set()
    favs = set((await db.scalars(select(MediaFavorite.media_id).where(MediaFavorite.owner_id == user_id))).all())
    unlocks = set((await db.scalars(select(MediaUnlock.media_id).where(MediaUnlock.owner_id == user_id))).all())
    unlim_p, grants_p = await get_promo_granted_resource_ids(db, user_id, feature_key="moments_photos")
    unlim_v, grants_v = await get_promo_granted_resource_ids(db, user_id, feature_key="moments_videos")
    unlocks |= grants_p | grants_v
    if unlim_p:
        unlocks |= set((await db.scalars(select(CatalogMedia.id).where(CatalogMedia.status == "published", CatalogMedia.kind == "photo"))).all())
    if unlim_v:
        unlocks |= set((await db.scalars(select(CatalogMedia.id).where(CatalogMedia.status == "published", CatalogMedia.kind == "video"))).all())
    return favs, unlocks


async def _build_collection_outputs(db, collections: list[MomentCollection]) -> list[MomentCollectionOutput]:
    if not collections:
        return []
    col_ids = [c.id for c in collections]
    rows = (
        await db.execute(
            select(MomentCollectionItem.collection_id, CatalogMedia)
            .join(CatalogMedia, CatalogMedia.id == MomentCollectionItem.media_id)
            .where(
                MomentCollectionItem.collection_id.in_(col_ids),
                CatalogMedia.status == "published",
            )
            .order_by(MomentCollectionItem.sort_order.asc(), MomentCollectionItem.created_at.asc())
        )
    ).all()
    items_by_col: dict[UUID, list[CatalogMedia]] = {cid: [] for cid in col_ids}
    for cid, media_row in rows:
        items_by_col.setdefault(cid, []).append(media_row)

    outputs: list[MomentCollectionOutput] = []
    for col in collections:
        col_items = items_by_col.get(col.id, [])
        photo_count = sum(1 for m in col_items if m.kind == "photo")
        video_count = sum(1 for m in col_items if m.kind == "video")
        cover_url: str | None = None
        if col.cover_asset_key:
            cover_url = f"/api/v1/moments/collections/{col.id}/cover"
        elif col.cover_media_id is not None:
            cover_url = media_image_url(col.cover_media_id)
        elif col_items:
            cover_url = media_image_url(col_items[0].id)
        outputs.append(
            MomentCollectionOutput(
                id=col.id,
                slug=col.slug,
                title=col.title,
                description=col.description,
                cover_image_url=cover_url,
                featured=bool(col.featured),
                featured_order=int(col.featured_order),
                sort_order=int(col.sort_order),
                status=col.status,
                publish_at=col.publish_at,
                photo_count=photo_count,
                video_count=video_count,
                total_count=len(col_items),
            )
        )
    return outputs


@router.get("/moments/collections", response_model=list[MomentCollectionOutput])
async def list_moment_collections(
    request: Request,
    featured: bool | None = Query(default=None),
):
    """Return published (and due scheduled) Moment collections ordered for editorial shelves."""
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        query = select(MomentCollection).where(MomentCollection.status.in_(("published", "scheduled")))
        if featured is True:
            query = query.where(MomentCollection.featured.is_(True)).order_by(
                MomentCollection.featured_order.asc(), MomentCollection.sort_order.asc(), MomentCollection.created_at.desc()
            )
        else:
            query = query.order_by(MomentCollection.sort_order.asc(), MomentCollection.created_at.desc())
        cols = [c for c in (await db.scalars(query)).all() if _collection_is_public(c, now)]
        return await _build_collection_outputs(db, cols)


@router.get("/moments/collections/{collection_id}/cover")
async def get_collection_cover(collection_id: UUID, request: Request):
    """Serve a public collection's custom cover asset."""
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        col = await db.scalar(select(MomentCollection).where(MomentCollection.id == collection_id))
        if col is None or not _collection_is_public(col, now) or not col.cover_asset_key:
            raise ApiError(404, "not_found", "Collection cover not found.")
        path = asset_path(request, col.cover_asset_key)
        guessed, _ = mimetypes.guess_type(path.name)
        media_type = guessed or "image/jpeg"
        headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
        if media_type == "image/svg+xml":
            headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        return FileResponse(path, media_type=media_type, headers=headers)


@router.get("/moments/collections/{slug_or_id}", response_model=MomentCollectionDetailOutput)
async def get_moment_collection_detail(
    slug_or_id: str,
    request: Request,
    identity=Depends(current_identity),
):
    """Return a single public Moment collection and its ordered published media."""
    now = utcnow()
    parsed_uuid: UUID | None = None
    try:
        parsed_uuid = UUID(slug_or_id)
    except ValueError:
        parsed_uuid = None

    async with request.app.state.resources.sessions() as db:
        if parsed_uuid is not None:
            col = await db.scalar(select(MomentCollection).where(MomentCollection.id == parsed_uuid))
        else:
            col = await db.scalar(select(MomentCollection).where(MomentCollection.slug == slug_or_id))
        if col is None or not _collection_is_public(col, now):
            raise ApiError(404, "not_found", "Collection not found.")
        media_rows = (
            await db.scalars(
                select(CatalogMedia)
                .join(MomentCollectionItem, MomentCollectionItem.media_id == CatalogMedia.id)
                .where(
                    MomentCollectionItem.collection_id == col.id,
                    CatalogMedia.status == "published",
                )
                .order_by(MomentCollectionItem.sort_order.asc(), MomentCollectionItem.created_at.asc())
            )
        ).all()
        favs, unlocks = await _viewer_media_flags(db, identity.user_id if identity else None)
        col_out = (await _build_collection_outputs(db, [col]))[0]
        return MomentCollectionDetailOutput(
            collection=col_out,
            items=[media_output(m, m.id in favs, m.id in unlocks) for m in media_rows],
        )


@router.get("/moments/search", response_model=MomentsPageOutput)
async def search_moments(
    request: Request,
    q: str | None = Query(default=None, max_length=100),
    kind: str | None = Query(default=None, pattern="^(photo|video)$"),
    sort: str = Query(default="latest", pattern="^(latest|oldest|title)$"),
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
    identity=Depends(current_identity),
):
    """Search published Moments with sorting and pagination."""
    query = select(CatalogMedia).where(CatalogMedia.status == "published")
    if kind:
        query = query.where(CatalogMedia.kind == kind)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.where(
            (CatalogMedia.title.ilike(term))
            | (CatalogMedia.collection.ilike(term))
            | (CatalogMedia.description.ilike(term))
            | (CatalogMedia.category.ilike(term))
        )
    if sort == "oldest":
        query = query.order_by(CatalogMedia.created_at.asc(), CatalogMedia.id.asc())
    elif sort == "title":
        query = query.order_by(CatalogMedia.title.asc(), CatalogMedia.id.asc())
    else:
        query = query.order_by(CatalogMedia.created_at.desc(), CatalogMedia.id.desc())

    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(query)).all()
        total = len(rows)
        page_rows = rows[cursor : cursor + limit]
        favs, unlocks = await _viewer_media_flags(db, identity.user_id if identity else None)
        next_cursor = str(cursor + limit) if (cursor + limit) < total else None
        return MomentsPageOutput(
            items=[media_output(m, m.id in favs, m.id in unlocks) for m in page_rows],
            total=total,
            next_cursor=next_cursor,
        )


@router.get("/moments/latest", response_model=MomentsPageOutput)
async def list_latest_moments(
    request: Request,
    kind: str | None = Query(default=None, pattern="^(photo|video)$"),
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=24, ge=1, le=100),
    identity=Depends(current_identity),
):
    """Return latest published Moments ordered newest-first."""
    return await search_moments(request, q=None, kind=kind, sort="latest", cursor=cursor, limit=limit, identity=identity)


@router.get("/moments/library/saved", response_model=MomentsPageOutput)
async def list_saved_moments(
    request: Request,
    kind: str | None = Query(default=None, pattern="^(photo|video)$"),
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
    identity=Depends(authenticated),
):
    """Return authenticated user's saved Moments."""
    query = (
        select(CatalogMedia)
        .join(MediaFavorite, MediaFavorite.media_id == CatalogMedia.id)
        .where(MediaFavorite.owner_id == identity.user_id, CatalogMedia.status == "published")
        .order_by(MediaFavorite.created_at.desc(), CatalogMedia.id.desc())
    )
    if kind:
        query = query.where(CatalogMedia.kind == kind)
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(query)).all()
        total = len(rows)
        page_rows = rows[cursor : cursor + limit]
        favs, unlocks = await _viewer_media_flags(db, identity.user_id)
        next_cursor = str(cursor + limit) if (cursor + limit) < total else None
        return MomentsPageOutput(
            items=[media_output(m, m.id in favs, m.id in unlocks) for m in page_rows],
            total=total,
            next_cursor=next_cursor,
        )


@router.get("/moments/library/unlocked", response_model=MomentsPageOutput)
async def list_unlocked_moments(
    request: Request,
    kind: str | None = Query(default=None, pattern="^(photo|video)$"),
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
    identity=Depends(authenticated),
):
    """Return authenticated user's unlocked Moments."""
    query = (
        select(CatalogMedia)
        .join(MediaUnlock, MediaUnlock.media_id == CatalogMedia.id)
        .where(MediaUnlock.owner_id == identity.user_id, CatalogMedia.status == "published")
        .order_by(MediaUnlock.created_at.desc(), CatalogMedia.id.desc())
    )
    if kind:
        query = query.where(CatalogMedia.kind == kind)
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(query)).all()
        total = len(rows)
        page_rows = rows[cursor : cursor + limit]
        favs, unlocks = await _viewer_media_flags(db, identity.user_id)
        next_cursor = str(cursor + limit) if (cursor + limit) < total else None
        return MomentsPageOutput(
            items=[media_output(m, m.id in favs, m.id in unlocks) for m in page_rows],
            total=total,
            next_cursor=next_cursor,
        )


def _discover_post_output(
    post: dict,
    likes_count: int,
    liked: bool,
    saved: bool,
) -> DiscoverPostOutput:
    raw_order = post.get("sort_order", 0)
    sort_order = raw_order if isinstance(raw_order, int) and not isinstance(raw_order, bool) else 0
    return DiscoverPostOutput(
        id=str(post["id"]),
        title=str(post.get("title", "")),
        caption=str(post.get("caption", "")),
        kind=str(post.get("kind", "photo")),
        media_urls=[str(u) for u in (post.get("media_urls") or [])],
        poster_url=post.get("poster_url"),
        alt_text=post.get("alt_text"),
        audio_url=post.get("audio_url"),
        audio_label=post.get("audio_label"),
        chat_prompt=post.get("chat_prompt"),
        likes=likes_count,
        liked=liked,
        saved=saved,
        status=str(post.get("status", "published")),
        publish_at=post.get("publish_at"),
        sort_order=sort_order,
        created_at=post.get("created_at"),
    )


async def _load_discover_interaction_maps(
    db, post_ids: list[str], user_id: UUID | None
) -> tuple[dict[str, int], set[str], set[str]]:
    if not post_ids:
        return {}, set(), set()
    counts_rows = (
        await db.execute(
            select(DiscoverUserInteraction.post_id, func.count())
            .where(
                DiscoverUserInteraction.post_id.in_(post_ids),
                DiscoverUserInteraction.liked.is_(True),
            )
            .group_by(DiscoverUserInteraction.post_id)
        )
    ).all()
    likes_map = {str(pid): int(cnt) for pid, cnt in counts_rows}
    viewer_liked: set[str] = set()
    viewer_saved: set[str] = set()
    if user_id is not None:
        viewer_rows = (
            await db.execute(
                select(
                    DiscoverUserInteraction.post_id,
                    DiscoverUserInteraction.liked,
                    DiscoverUserInteraction.saved,
                ).where(
                    DiscoverUserInteraction.user_id == user_id,
                    DiscoverUserInteraction.post_id.in_(post_ids),
                )
            )
        ).all()
        for pid, is_liked, is_saved in viewer_rows:
            if is_liked:
                viewer_liked.add(str(pid))
            if is_saved:
                viewer_saved.add(str(pid))
    return likes_map, viewer_liked, viewer_saved


async def _set_discover_interaction(
    request: Request,
    identity,
    post_id: str,
    *,
    liked: bool | None = None,
    saved: bool | None = None,
) -> DiscoverInteractionOutput:
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    if not any(p.get("id") == post_id and is_post_visible_to_public(p) for p in posts):
        raise ApiError(404, "not_found", "Discover post not found.")
    now = utcnow()
    insert_values: dict = {
        "user_id": identity.user_id,
        "post_id": post_id,
        "liked": bool(liked) if liked is not None else False,
        "saved": bool(saved) if saved is not None else False,
        "liked_at": now if liked is True else None,
        "saved_at": now if saved is True else None,
        "created_at": now,
        "updated_at": now,
    }
    update_values: dict = {"updated_at": now}
    if liked is not None:
        update_values["liked"] = liked
        update_values["liked_at"] = now if liked else None
    if saved is not None:
        update_values["saved"] = saved
        update_values["saved_at"] = now if saved else None

    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        stmt = (
            pg_insert(DiscoverUserInteraction)
            .values(**insert_values)
            .on_conflict_do_update(
                constraint="uq_discover_interaction_user_post",
                set_=update_values,
            )
        )
        await db.execute(stmt)
        row = await db.scalar(
            select(DiscoverUserInteraction).where(
                DiscoverUserInteraction.user_id == identity.user_id,
                DiscoverUserInteraction.post_id == post_id,
            )
        )
        likes_count = await db.scalar(
            select(func.count()).where(
                DiscoverUserInteraction.post_id == post_id,
                DiscoverUserInteraction.liked.is_(True),
            )
        )
    return DiscoverInteractionOutput(
        id=post_id,
        liked=bool(row.liked) if row else False,
        saved=bool(row.saved) if row else False,
        likes=int(likes_count or 0),
    )


@router.get("/discover/feed", response_model=DiscoverFeedPage)
async def get_discover_feed(
    request: Request,
    kind: str | None = Query(default=None, pattern="^(all|reel|photo|carousel|saved)$"),
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    identity=Depends(current_identity),
):
    """Return published Discover Reels, Carousels, and Photos with durable viewer state."""
    if kind == "saved" and (not identity or not identity.user_id):
        raise ApiError(401, "authentication_required", "Sign in to view saved Discover posts.")
    media_root = request.app.state.settings.media_storage_dir.resolve()
    public_posts = [p for p in load_discover_posts(media_root) if is_post_visible_to_public(p)]
    post_ids = [str(p["id"]) for p in public_posts]
    async with request.app.state.resources.sessions() as db:
        likes_map, viewer_liked, viewer_saved = await _load_discover_interaction_maps(
            db, post_ids, identity.user_id if identity else None
        )
    if kind == "saved":
        filtered = [p for p in public_posts if str(p["id"]) in viewer_saved]
    elif kind in ("reel", "photo", "carousel"):
        filtered = [p for p in public_posts if p.get("kind") == kind]
    else:
        filtered = public_posts
    total = len(filtered)
    page_items = filtered[cursor : cursor + limit]
    next_cursor = str(cursor + limit) if (cursor + limit) < total else None
    return DiscoverFeedPage(
        items=[
            _discover_post_output(
                p,
                likes_map.get(str(p["id"]), 0),
                str(p["id"]) in viewer_liked,
                str(p["id"]) in viewer_saved,
            )
            for p in page_items
        ],
        next_cursor=next_cursor,
        total=total,
    )


@router.get("/discover/saved", response_model=DiscoverFeedPage)
async def get_discover_saved(
    request: Request,
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    identity=Depends(authenticated),
):
    """Return authenticated user's saved Discover posts."""
    media_root = request.app.state.settings.media_storage_dir.resolve()
    public_posts = [p for p in load_discover_posts(media_root) if is_post_visible_to_public(p)]
    post_ids = [str(p["id"]) for p in public_posts]
    async with request.app.state.resources.sessions() as db:
        likes_map, viewer_liked, viewer_saved = await _load_discover_interaction_maps(
            db, post_ids, identity.user_id
        )
    saved_posts = [p for p in public_posts if str(p["id"]) in viewer_saved]
    total = len(saved_posts)
    page_items = saved_posts[cursor : cursor + limit]
    next_cursor = str(cursor + limit) if (cursor + limit) < total else None
    return DiscoverFeedPage(
        items=[
            _discover_post_output(
                p,
                likes_map.get(str(p["id"]), 0),
                str(p["id"]) in viewer_liked,
                True,
            )
            for p in page_items
        ],
        next_cursor=next_cursor,
        total=total,
    )


@router.get("/discover/media/{filename}")
async def get_discover_media_file(
    filename: str,
    request: Request,
    variant: str = Query(default="full", pattern="^(preview|full)$"),
):
    """Serve an uploaded Discover reel, image, poster, or audio file only if publicly published."""
    safe_name = Path(filename).name
    if safe_name != filename:
        raise ApiError(400, "invalid_filename", "Invalid filename.")
    media_root = request.app.state.settings.media_storage_dir.resolve()
    expected_url = f"/api/v1/discover/media/{safe_name}"
    public_posts = [p for p in load_discover_posts(media_root) if is_post_visible_to_public(p)]
    is_public_asset = any(
        expected_url in (p.get("media_urls") or [])
        or p.get("poster_url") == expected_url
        or p.get("audio_url") == expected_url
        for p in public_posts
    )
    if not is_public_asset:
        raise ApiError(404, "not_found", "Discover media file not found.")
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
            "Cache-Control": "public, max-age=3600, stale-while-revalidate=86400",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.put("/discover/feed/{post_id}/like", response_model=DiscoverInteractionOutput)
async def like_discover_post(post_id: str, request: Request, identity=Depends(mutation)):
    """Idempotently like a Discover post for the authenticated user."""
    return await _set_discover_interaction(request, identity, post_id, liked=True)


@router.delete("/discover/feed/{post_id}/like", response_model=DiscoverInteractionOutput)
async def unlike_discover_post(post_id: str, request: Request, identity=Depends(mutation)):
    """Idempotently unlike a Discover post for the authenticated user."""
    return await _set_discover_interaction(request, identity, post_id, liked=False)


@router.post("/discover/feed/{post_id}/like", response_model=DiscoverInteractionOutput)
async def toggle_discover_like(post_id: str, request: Request, identity=Depends(mutation)):
    """Compatibility alias: idempotently like a Discover post without duplicate increments."""
    return await _set_discover_interaction(request, identity, post_id, liked=True)


@router.put("/discover/feed/{post_id}/save", response_model=DiscoverInteractionOutput)
async def save_discover_post(post_id: str, request: Request, identity=Depends(mutation)):
    """Idempotently save a Discover post for the authenticated user."""
    return await _set_discover_interaction(request, identity, post_id, saved=True)


@router.delete("/discover/feed/{post_id}/save", response_model=DiscoverInteractionOutput)
async def unsave_discover_post(post_id: str, request: Request, identity=Depends(mutation)):
    """Idempotently unsave a Discover post for the authenticated user."""
    return await _set_discover_interaction(request, identity, post_id, saved=False)


@router.get("/releases", response_model=ReleasePage)
async def list_releases(request: Request, category: str | None = Query(default=None, max_length=60),
                        search: str | None = Query(default=None, max_length=80),
                        upcoming_only: bool = Query(default=False), identity=Depends(current_identity)):
    query = select(Release).where(
        Release.status == "scheduled" if upcoming_only else Release.status.in_(("scheduled", "published"))
    )
    if upcoming_only:
        query = query.where(Release.release_at >= utcnow())
    if category:
        query = query.where(Release.category == category)
    if search:
        query = query.where((Release.title.ilike(f"%{search}%")) | (Release.description.ilike(f"%{search}%")))
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(query.order_by(Release.release_at, Release.id).limit(100))).all()
        reminded: set[UUID] = set()
        if identity and identity.user_id:
            reminded = set((await db.scalars(select(ReleaseReminder.release_id).where(
                ReleaseReminder.owner_id == identity.user_id, ReleaseReminder.status.in_(("pending", "queued", "sent"))))).all())
        return ReleasePage(items=[release_output(item, item.id in reminded) for item in rows])


@router.get("/releases/interests", response_model=InterestOutput)
async def get_interests(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        values = (await db.scalars(select(ReleaseInterest.category).where(ReleaseInterest.owner_id == identity.user_id).order_by(ReleaseInterest.category))).all()
        return InterestOutput(categories=list(values))


@router.put("/releases/interests", response_model=InterestOutput)
async def put_interests(body: InterestInput, request: Request, identity=Depends(mutation)):
    categories = sorted(set(value.strip() for value in body.categories if value.strip()))
    if any(len(value) > 60 for value in categories):
        raise ApiError(422, "validation_error", "Interest category is too long.")
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        await db.execute(delete(ReleaseInterest).where(ReleaseInterest.owner_id == identity.user_id))
        db.add_all([ReleaseInterest(owner_id=identity.user_id, category=value) for value in categories])
    return InterestOutput(categories=categories)


@router.get("/releases/reminders", response_model=list[ReminderOutput])
async def list_reminders(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.execute(select(ReleaseReminder, Release.title).join(Release, Release.id == ReleaseReminder.release_id)
                                 .where(ReleaseReminder.owner_id == identity.user_id).order_by(ReleaseReminder.due_at))).all()
        return [ReminderOutput(id=reminder.id, release_id=reminder.release_id, release_title=title,
                               due_at=reminder.due_at, status=reminder.status) for reminder, title in rows]


@router.post("/releases/{release_id}/reminder", response_model=ReminderOutput, status_code=201)
async def create_reminder(release_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, request.app.state.settings)
        from shanaya_api.db.models import UserPreferences
        preferences = await db.get(UserPreferences, user.id)
        if preferences is None:
            preferences = UserPreferences(user_id=user.id, release_notifications=True)
            db.add(preferences)
        else:
            preferences.release_notifications = True
        release = await db.scalar(select(Release).where(Release.id == release_id, Release.status.in_(("scheduled", "published"))).with_for_update())
        if release is None:
            raise ApiError(404, "not_found", "Release not found.")
        existing = await db.scalar(select(ReleaseReminder).where(ReleaseReminder.owner_id == user.id, ReleaseReminder.release_id == release.id).with_for_update())
        if existing:
            if existing.status == "failed":
                existing.status, existing.attempts = "pending", 0
                existing.due_at = max(utcnow(), release.release_at - timedelta(hours=1))
            reminder = existing
        else:
            reminder = ReleaseReminder(owner_id=user.id, release_id=release.id,
                                       due_at=max(utcnow(), release.release_at - timedelta(hours=1)))
            db.add(reminder)
        await db.flush()
        return ReminderOutput(id=reminder.id, release_id=release.id, release_title=release.title,
                              due_at=reminder.due_at, status=reminder.status)


@router.delete("/releases/{release_id}/reminder", status_code=204)
async def delete_reminder(release_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        await db.execute(delete(ReleaseReminder).where(ReleaseReminder.owner_id == identity.user_id,
                                                       ReleaseReminder.release_id == release_id))
    return Response(status_code=204)


@router.get("/dashboard", response_model=HomeOutput)
async def dashboard(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        conversations = (await db.scalars(select(Conversation).where(Conversation.owner_id == identity.user_id,
            Conversation.archived_at.is_(None)).order_by(Conversation.updated_at.desc()).limit(5))).all()
        releases = (await db.scalars(select(Release).where(Release.status == "scheduled",
            Release.release_at >= utcnow()).order_by(Release.release_at).limit(3))).all()
        media = (await db.scalars(select(CatalogMedia).where(CatalogMedia.status == "published")
                                  .order_by(CatalogMedia.created_at.desc()).limit(3))).all()
        unlocked_ids = set((await db.scalars(select(MediaUnlock.media_id).where(
            MediaUnlock.owner_id == identity.user_id))).all())
        return HomeOutput(recent_conversations=[RecentConversationOutput(id=item.id, title=item.title, updated_at=item.updated_at) for item in conversations],
                          upcoming_releases=[release_output(item) for item in releases],
                          featured_media=[media_output(item, unlocked=item.id in unlocked_ids) for item in media])


@router.get("/releases/{release_id}/asset")
async def release_asset(release_id: UUID, request: Request):
    async with request.app.state.resources.sessions() as db:
        item = await db.scalar(select(Release).where(Release.id == release_id,
                                                     Release.status.in_(("scheduled", "published"))))
        if item is None or not item.hero_asset_key:
            raise ApiError(404, "not_found", "Asset not found.")
        path = asset_path(request, item.hero_asset_key)
        guessed, _ = mimetypes.guess_type(path.name)
        media_type = guessed or "image/svg+xml"
        headers = {"Cache-Control": "public, max-age=60", "X-Content-Type-Options": "nosniff"}
        if media_type == "image/svg+xml":
            headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        return FileResponse(path, media_type=media_type, headers=headers)


@router.get("/chat/welcome-prompt")
async def get_chat_welcome_prompt(request: Request):
    from datetime import datetime, timezone
    from fastapi.responses import JSONResponse
    from sqlalchemy import or_
    from shanaya_api.chat_welcome import get_hourly_welcome_prompt
    from shanaya_api.discover_feed import load_discover_posts

    # Existing Moments before 2026-12-19 00:00 IST are all eligible; from today onwards only Free Moments
    moment_free_cutoff_utc = datetime(2026, 12, 18, 18, 30, 0, tzinfo=timezone.utc)

    payload = get_hourly_welcome_prompt()
    discover_imgs: list[str] = []
    moment_imgs: list[str] = []

    try:
        for post in load_discover_posts(request.app.state.settings.media_storage_dir):
            if post.get("status", "published") != "published":
                continue
            urls = post.get("media_urls") or []
            candidate = urls[0] if urls and post.get("kind", "photo") == "photo" else post.get("poster_url")
            if candidate:
                candidate_str = str(candidate)
                if candidate_str.startswith("/api/v1/discover/media/") and "?" not in candidate_str:
                    candidate_str = f"{candidate_str}?variant=preview"
                if candidate_str not in discover_imgs:
                    discover_imgs.append(candidate_str)
            if len(discover_imgs) >= 36:
                break
    except Exception:
        pass

    try:
        async with request.app.state.resources.sessions() as db:
            rows = (
                await db.scalars(
                    select(CatalogMedia.id)
                    .where(
                        CatalogMedia.status == "published",
                        CatalogMedia.kind == "photo",
                        or_(
                            CatalogMedia.created_at < moment_free_cutoff_utc,
                            CatalogMedia.required_plan == "Free",
                        ),
                    )
                    .order_by(CatalogMedia.created_at.desc())
                    .limit(36)
                )
            ).all()
            moment_imgs = [f"/api/v1/media/{mid}/asset?variant=preview" for mid in rows]
    except Exception:
        pass

    # Interleave latest Discover and eligible Moments photos
    collage: list[str] = []
    for idx in range(max(len(discover_imgs), len(moment_imgs))):
        if idx < len(discover_imgs):
            collage.append(discover_imgs[idx])
        if idx < len(moment_imgs):
            collage.append(moment_imgs[idx])
        if len(collage) >= 48:
            break

    payload["collage_images"] = collage[:48]
    return JSONResponse(
        content=payload,
        headers={"Cache-Control": "no-store"},
    )
