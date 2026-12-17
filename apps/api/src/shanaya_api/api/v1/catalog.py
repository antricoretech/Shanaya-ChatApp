import mimetypes
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import delete, select

from shanaya_api.auth.sessions import authenticated, current_identity, lock_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (CatalogMedia, Conversation, MediaFavorite, MediaUnlock, Release,
                                   ReleaseInterest, ReleaseReminder, utcnow)
from shanaya_api.discover_feed import load_discover_posts, save_discover_posts, upload_dir
from shanaya_api.membership.plans import effective_plan
from shanaya_api.membership.service import ensure_subscription
from shanaya_api.schemas.catalog import (GeneratedChatPhotoOutput, HomeOutput, InterestInput, InterestOutput,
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
        favorite_ids = set((await db.scalars(select(MediaFavorite.media_id).where(MediaFavorite.owner_id == identity.user_id))).all())
        unlocked_ids = set((await db.scalars(select(MediaUnlock.media_id).where(MediaUnlock.owner_id == identity.user_id))).all())
        if favorites:
            rows = [item for item in rows if item.id in favorite_ids]
        return [media_output(item, item.id in favorite_ids, item.id in unlocked_ids) for item in rows]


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


@router.get("/media/{media_id}/asset", name="media_asset")
async def media_asset(media_id: UUID, request: Request, variant: str = Query(default="preview", pattern="^(preview|full)$"), identity=Depends(current_identity)):
    async with request.app.state.resources.sessions() as db:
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
                catalog = request.app.state.plan_catalog
                plan, required = effective_plan(subscription, catalog), catalog.by_label.get(item.required_plan)
                if required is None or catalog.plans.index(plan) < catalog.plans.index(required):
                    raise ApiError(403, "entitlement_required", "This Moment requires an eligible active membership.")
                raise ApiError(403, "unlock_required", "Unlock this Moment with an available account entitlement first.")
        key = item.preview_asset_key if variant == "preview" else item.full_asset_key
        path = asset_path(request, key)
        guessed, _ = mimetypes.guess_type(path.name)
        media_type = guessed or item.content_type or "application/octet-stream"
        headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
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


@router.get("/discover/feed")
async def get_discover_feed(request: Request):
    """Return published Discover Reels, Carousels, and Photos."""
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = [p for p in load_discover_posts(media_root) if p.get("status", "published") == "published"]
    return {"items": posts}


@router.get("/discover/media/{filename}")
async def get_discover_media_file(filename: str, request: Request):
    """Serve an uploaded Discover reel, image, or audio file."""
    safe_name = Path(filename).name
    if safe_name != filename:
        raise ApiError(400, "invalid_filename", "Invalid filename.")
    root = upload_dir(request.app.state.settings.media_storage_dir.resolve()).resolve()
    target = (root / safe_name).resolve()
    if root not in target.parents or not target.is_file():
        raise ApiError(404, "not_found", "Discover media file not found.")
    return FileResponse(target)


@router.post("/discover/feed/{post_id}/like")
async def toggle_discover_like(post_id: str, request: Request, identity=Depends(authenticated)):
    """Increment like count on a Discover post."""
    media_root = request.app.state.settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    for post in posts:
        if post.get("id") == post_id:
            post["likes"] = int(post.get("likes", 0)) + 1
            save_discover_posts(media_root, posts)
            return {"id": post_id, "likes": post["likes"]}
    raise ApiError(404, "not_found", "Discover post not found.")


@router.get("/releases", response_model=ReleasePage)
async def list_releases(request: Request, category: str | None = Query(default=None, max_length=60),
                        search: str | None = Query(default=None, max_length=80), identity=Depends(current_identity)):
    query = select(Release).where(Release.status.in_(("scheduled", "published")))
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
        releases = (await db.scalars(select(Release).where(Release.status.in_(("scheduled", "published")),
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
