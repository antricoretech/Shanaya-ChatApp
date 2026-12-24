"""Public & authenticated user-facing Promotional OfferWall, Popup delivery, and Event APIs."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from shanaya_api.auth.rate_limit import enforce_limit
from shanaya_api.auth.sessions import current_identity
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    MembershipSubscription,
    PromotionalOffer,
    PromotionalPopup,
    utcnow,
)
from shanaya_api.promotions.service import (
    audience_matches,
    device_matches,
    effective_offer_status,
    effective_popup_status,
    page_matches,
    record_promotion_event,
)

router = APIRouter(prefix="/promotions", tags=["promotions"])


class PromotionEventInput(BaseModel):
    entity_type: str = Field(..., pattern="^(offer|popup)$")
    entity_id: UUID
    event_type: str = Field(..., pattern="^(impression|click|dismiss)$")
    device_type: str = Field(default="desktop", pattern="^(desktop|mobile|tablet)$")
    page_path: str = Field(default="/", max_length=120)


async def _viewer_context(request: Request) -> tuple[UUID | None, bool, bool, str]:
    identity = await current_identity(request)
    user_id = identity.user_id if identity else None
    is_authenticated = user_id is not None
    is_paid = False
    if user_id is not None:
        async with request.app.state.resources.sessions() as db:
            mem = await db.scalar(select(MembershipSubscription).where(MembershipSubscription.user_id == user_id))
            if mem and mem.plan_code in ("premium", "premium_plus") and mem.status == "active":
                is_paid = True
    viewer_key = str(user_id) if user_id else (request.client.host if request.client else "guest")
    return user_id, is_authenticated, is_paid, viewer_key


@router.get("/offers")
async def list_public_offers(
    request: Request,
    page: str = Query(default="/offers", max_length=120),
):
    settings = request.app.state.settings
    if not getattr(settings, "promotions_offerwall_enabled", True):
        return {"items": [], "enabled": False}
    _, is_authenticated, is_paid, _ = await _viewer_context(request)
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(
            select(PromotionalOffer)
            .where(PromotionalOffer.status.in_(["published", "scheduled"]))
            .order_by(PromotionalOffer.display_order.asc(), PromotionalOffer.priority.asc(), PromotionalOffer.created_at.desc())
        )).all()
        items = []
        for o in rows:
            if effective_offer_status(o, now) != "published":
                continue
            if not audience_matches(o.audience, is_authenticated=is_authenticated, is_paid=is_paid):
                continue
            if page != "/offers" and not page_matches(o.page_targets, page):
                continue
            items.append({
                "id": str(o.id),
                "slug": o.slug,
                "title": o.title,
                "description": o.description,
                "badge_text": o.badge_text,
                "cta_label": o.cta_label,
                "cta_url": o.cta_url,
                "creative_url": f"/api/v1/promotions/media/{o.creative_media_key}" if o.creative_media_key else None,
                "starts_at": o.starts_at.isoformat() if o.starts_at else None,
                "ends_at": o.ends_at.isoformat() if o.ends_at else None,
                "priority": o.priority,
            })
        return {"items": items, "enabled": True}


@router.get("/popups/eligible")
async def get_eligible_popups(
    request: Request,
    page: str = Query(default="/home", max_length=120),
    device: str = Query(default="desktop", pattern="^(desktop|mobile|tablet)$"),
):
    settings = request.app.state.settings
    if not getattr(settings, "promotions_popups_enabled", True):
        return {"items": [], "enabled": False}
    _, is_authenticated, is_paid, _ = await _viewer_context(request)
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(
            select(PromotionalPopup)
            .where(PromotionalPopup.status == "active")
            .order_by(PromotionalPopup.priority.asc(), PromotionalPopup.created_at.desc())
        )).all()
        items = []
        for p in rows:
            if effective_popup_status(p, now) != "active":
                continue
            if not audience_matches(p.audience, is_authenticated=is_authenticated, is_paid=is_paid):
                continue
            if not page_matches(p.page_targets, page):
                continue
            if not device_matches(p.device_target, device):
                continue
            items.append({
                "id": str(p.id),
                "offer_id": str(p.offer_id) if p.offer_id else None,
                "name": p.name,
                "title": p.title,
                "description": p.description,
                "cta_label": p.cta_label,
                "cta_url": p.cta_url,
                "secondary_cta_label": p.secondary_cta_label,
                "secondary_cta_url": p.secondary_cta_url,
                "close_label": p.close_label,
                "desktop_media_url": f"/api/v1/promotions/media/{p.desktop_media_key}" if p.desktop_media_key else None,
                "mobile_media_url": f"/api/v1/promotions/media/{p.mobile_media_key}" if p.mobile_media_key else None,
                "display_trigger": p.display_trigger,
                "delay_seconds": p.delay_seconds,
                "frequency": p.frequency,
                "priority": p.priority,
            })
        return {"items": items, "enabled": True}


@router.post("/events", status_code=202)
async def track_promotion_event(body: PromotionEventInput, request: Request):
    await enforce_limit(request, "promo_event", request.client.host if request.client else "guest", limit=120, window=60)
    _, is_authenticated, _, viewer_key = await _viewer_context(request)
    async with request.app.state.resources.sessions() as db, db.begin():
        await record_promotion_event(
            db,
            entity_type=body.entity_type,
            entity_id=body.entity_id,
            event_type=body.event_type,
            viewer_key=viewer_key,
            is_authenticated=is_authenticated,
            device_type=body.device_type,
            page_path=body.page_path,
        )
    return {"accepted": True}


@router.get("/media/{filename}")
async def serve_promotion_media(filename: str, request: Request):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise ApiError(400, "invalid_filename", "Invalid media filename.")
    media_dir = (request.app.state.settings.media_storage_dir / "promotions").resolve()
    target = (media_dir / filename).resolve()
    if not str(target).startswith(str(media_dir)) or not target.is_file():
        raise ApiError(404, "media_not_found", "Creative image not found.")
    return FileResponse(target)
