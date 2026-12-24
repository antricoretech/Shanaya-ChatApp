"""Admin APIs for Promotional OfferWall, Popup Management, Creative Upload, and Analytics."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    AdminAuditLog,
    PromotionalOffer,
    PromotionalPopup,
    PromotionAnalyticsEvent,
    utcnow,
)
from shanaya_api.promotions.service import (
    effective_offer_status,
    effective_popup_status,
    normalize_slug,
    save_promotion_creative,
    summarize_entity_analytics,
    validate_cta_url,
    validate_schedule,
)

router = APIRouter(prefix="/promotions", tags=["admin-promotions"])


class OfferCreateInput(BaseModel):
    slug: str | None = Field(default=None, max_length=80)
    title: str = Field(..., min_length=2, max_length=140)
    description: str = Field(..., min_length=2, max_length=2000)
    badge_text: str | None = Field(default=None, max_length=40)
    cta_label: str = Field(default="Explore", min_length=1, max_length=60)
    cta_url: str = Field(default="/home", max_length=300)
    creative_media_key: str | None = Field(default=None, max_length=240)
    status: str = Field(default="draft", pattern="^(draft|scheduled|published|paused|archived)$")
    audience: str = Field(default="all", pattern="^(all|guest|authenticated|free|paid)$")
    page_targets: list[str] = Field(default_factory=lambda: ["*"])
    priority: int = Field(default=100, ge=1, le=9999)
    display_order: int = Field(default=0, ge=0, le=9999)
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class OfferUpdateInput(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, min_length=2, max_length=2000)
    badge_text: str | None = Field(default=None, max_length=40)
    cta_label: str | None = Field(default=None, min_length=1, max_length=60)
    cta_url: str | None = Field(default=None, max_length=300)
    creative_media_key: str | None = Field(default=None, max_length=240)
    status: str | None = Field(default=None, pattern="^(draft|scheduled|published|paused|archived)$")
    audience: str | None = Field(default=None, pattern="^(all|guest|authenticated|free|paid)$")
    page_targets: list[str] | None = None
    priority: int | None = Field(default=None, ge=1, le=9999)
    display_order: int | None = Field(default=None, ge=0, le=9999)
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class PopupCreateInput(BaseModel):
    offer_id: UUID | None = None
    name: str = Field(..., min_length=2, max_length=140)
    title: str = Field(..., min_length=2, max_length=140)
    description: str = Field(..., min_length=2, max_length=2000)
    cta_label: str = Field(default="Explore", min_length=1, max_length=60)
    cta_url: str = Field(default="/home", max_length=300)
    secondary_cta_label: str | None = Field(default=None, max_length=60)
    secondary_cta_url: str | None = Field(default=None, max_length=300)
    close_label: str = Field(default="Close", min_length=1, max_length=40)
    desktop_media_key: str | None = Field(default=None, max_length=240)
    mobile_media_key: str | None = Field(default=None, max_length=240)
    page_targets: list[str] = Field(default_factory=lambda: ["*"])
    audience: str = Field(default="all", pattern="^(all|guest|authenticated|free|paid)$")
    device_target: str = Field(default="all", pattern="^(all|desktop|mobile|tablet)$")
    display_trigger: str = Field(default="on_open", pattern="^(on_open|after_delay|on_navigation)$")
    delay_seconds: int = Field(default=0, ge=0, le=120)
    frequency: str = Field(default="once_per_campaign", pattern="^(once_per_campaign|once_per_session|daily|every_visit)$")
    status: str = Field(default="draft", pattern="^(draft|active|paused|expired)$")
    priority: int = Field(default=100, ge=1, le=9999)
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class PopupUpdateInput(BaseModel):
    offer_id: UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=140)
    title: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, min_length=2, max_length=2000)
    cta_label: str | None = Field(default=None, min_length=1, max_length=60)
    cta_url: str | None = Field(default=None, max_length=300)
    secondary_cta_label: str | None = Field(default=None, max_length=60)
    secondary_cta_url: str | None = Field(default=None, max_length=300)
    close_label: str | None = Field(default=None, min_length=1, max_length=40)
    desktop_media_key: str | None = Field(default=None, max_length=240)
    mobile_media_key: str | None = Field(default=None, max_length=240)
    page_targets: list[str] | None = None
    audience: str | None = Field(default=None, pattern="^(all|guest|authenticated|free|paid)$")
    device_target: str | None = Field(default=None, pattern="^(all|desktop|mobile|tablet)$")
    display_trigger: str | None = Field(default=None, pattern="^(on_open|after_delay|on_navigation)$")
    delay_seconds: int | None = Field(default=None, ge=0, le=120)
    frequency: str | None = Field(default=None, pattern="^(once_per_campaign|once_per_session|daily|every_visit)$")
    status: str | None = Field(default=None, pattern="^(draft|active|paused|expired)$")
    priority: int | None = Field(default=None, ge=1, le=9999)
    starts_at: datetime | None = None
    ends_at: datetime | None = None


def _media_url(key: str | None) -> str | None:
    return f"/api/v1/promotions/media/{key}" if key else None


def _serialize_offer(o: PromotionalOffer, analytics: dict[str, Any] | None = None) -> dict[str, Any]:
    now = utcnow()
    return {
        "id": str(o.id),
        "slug": o.slug,
        "title": o.title,
        "description": o.description,
        "badge_text": o.badge_text,
        "cta_label": o.cta_label,
        "cta_url": o.cta_url,
        "creative_media_key": o.creative_media_key,
        "creative_url": _media_url(o.creative_media_key),
        "status": o.status,
        "effective_status": effective_offer_status(o, now),
        "audience": o.audience,
        "page_targets": o.page_targets or ["*"],
        "priority": o.priority,
        "display_order": o.display_order,
        "starts_at": o.starts_at.isoformat() if o.starts_at else None,
        "ends_at": o.ends_at.isoformat() if o.ends_at else None,
        "created_at": o.created_at.isoformat(),
        "updated_at": o.updated_at.isoformat(),
        "analytics": analytics or {"impressions": 0, "unique_viewers": 0, "clicks": 0, "dismissals": 0, "ctr_percent": 0.0},
    }


def _serialize_popup(p: PromotionalPopup, analytics: dict[str, Any] | None = None) -> dict[str, Any]:
    now = utcnow()
    return {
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
        "desktop_media_key": p.desktop_media_key,
        "desktop_media_url": _media_url(p.desktop_media_key),
        "mobile_media_key": p.mobile_media_key,
        "mobile_media_url": _media_url(p.mobile_media_key),
        "page_targets": p.page_targets or ["*"],
        "audience": p.audience,
        "device_target": p.device_target,
        "display_trigger": p.display_trigger,
        "delay_seconds": p.delay_seconds,
        "frequency": p.frequency,
        "status": p.status,
        "effective_status": effective_popup_status(p, now),
        "priority": p.priority,
        "starts_at": p.starts_at.isoformat() if p.starts_at else None,
        "ends_at": p.ends_at.isoformat() if p.ends_at else None,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
        "analytics": analytics or {"impressions": 0, "unique_viewers": 0, "clicks": 0, "dismissals": 0, "ctr_percent": 0.0},
    }


@router.post("/media/upload")
async def upload_promotion_creative(
    request: Request,
    file: UploadFile = File(...),
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    media_root = request.app.state.settings.media_storage_dir
    key, content_type = await save_promotion_creative(media_root, file)
    async with request.app.state.resources.sessions() as db, db.begin():
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.media_uploaded",
            resource_type="promotion_media",
            resource_id=key,
            details={"content_type": content_type},
            request=request,
        )
    return {"media_key": key, "media_url": _media_url(key), "content_type": content_type}


@router.get("/offers")
async def list_admin_offers(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:read")),
):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(
            select(PromotionalOffer).order_by(PromotionalOffer.display_order.asc(), PromotionalOffer.priority.asc(), PromotionalOffer.created_at.desc())
        )).all()
        stats = await summarize_entity_analytics(db, "offer", [r.id for r in rows])
        audit_rows = (await db.scalars(
            select(AdminAuditLog)
            .where(AdminAuditLog.resource_type.in_(["promotional_offer", "promotion_media"]))
            .order_by(AdminAuditLog.created_at.desc())
            .limit(30)
        )).all()
        return {
            "items": [_serialize_offer(r, stats.get(r.id)) for r in rows],
            "audit_logs": [
                {
                    "id": str(a.id),
                    "admin_email": a.admin_email,
                    "action": a.action,
                    "resource_id": a.resource_id,
                    "details": a.details,
                    "created_at": a.created_at.isoformat(),
                }
                for a in audit_rows
            ],
        }


@router.post("/offers")
async def create_admin_offer(
    body: OfferCreateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    cta_url = validate_cta_url(body.cta_url)
    validate_schedule(body.starts_at, body.ends_at)
    slug = normalize_slug(body.slug or body.title)
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        existing = await db.scalar(select(PromotionalOffer).where(PromotionalOffer.slug == slug))
        if existing is not None:
            slug = f"{slug[:70]}-{uuid4().hex[:6]}"
        row = PromotionalOffer(
            id=uuid4(),
            slug=slug,
            title=body.title.strip(),
            description=body.description.strip(),
            badge_text=body.badge_text.strip() if body.badge_text else None,
            cta_label=body.cta_label.strip(),
            cta_url=cta_url,
            creative_media_key=body.creative_media_key,
            status=body.status,
            audience=body.audience,
            page_targets=body.page_targets or ["*"],
            priority=body.priority,
            display_order=body.display_order,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            created_by_admin_id=admin.admin_id,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        await db.flush()
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.offer_created",
            resource_type="promotional_offer",
            resource_id=str(row.id),
            details={"slug": row.slug, "status": row.status, "title": row.title},
            request=request,
        )
        return _serialize_offer(row)


@router.patch("/offers/{offer_id}")
async def update_admin_offer(
    offer_id: UUID,
    body: OfferUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    updates = body.model_dump(exclude_unset=True)
    if "cta_url" in updates and updates["cta_url"] is not None:
        updates["cta_url"] = validate_cta_url(updates["cta_url"])
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(PromotionalOffer, offer_id)
        if row is None:
            raise ApiError(404, "offer_not_found", "Promotional offer not found.")
        next_starts = updates.get("starts_at", row.starts_at)
        next_ends = updates.get("ends_at", row.ends_at)
        validate_schedule(next_starts, next_ends)
        for k, v in updates.items():
            setattr(row, k, v)
        row.updated_at = utcnow()
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.offer_updated",
            resource_type="promotional_offer",
            resource_id=str(row.id),
            details={k: str(v) if isinstance(v, datetime) else v for k, v in updates.items()},
            request=request,
        )
        return _serialize_offer(row)


@router.post("/offers/{offer_id}/duplicate")
async def duplicate_admin_offer(
    offer_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        src = await db.get(PromotionalOffer, offer_id)
        if src is None:
            raise ApiError(404, "offer_not_found", "Promotional offer not found.")
        dup = PromotionalOffer(
            id=uuid4(),
            slug=f"{src.slug[:68]}-copy-{uuid4().hex[:6]}",
            title=f"{src.title} (Copy)"[:140],
            description=src.description,
            badge_text=src.badge_text,
            cta_label=src.cta_label,
            cta_url=src.cta_url,
            creative_media_key=src.creative_media_key,
            status="draft",
            audience=src.audience,
            page_targets=list(src.page_targets or ["*"]),
            priority=src.priority,
            display_order=src.display_order + 1,
            starts_at=src.starts_at,
            ends_at=src.ends_at,
            created_by_admin_id=admin.admin_id,
            created_at=now,
            updated_at=now,
        )
        db.add(dup)
        await db.flush()
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.offer_duplicated",
            resource_type="promotional_offer",
            resource_id=str(dup.id),
            details={"source_id": str(src.id)},
            request=request,
        )
        return _serialize_offer(dup)


@router.delete("/offers/{offer_id}")
async def delete_admin_offer(
    offer_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(PromotionalOffer, offer_id)
        if row is None:
            raise ApiError(404, "offer_not_found", "Promotional offer not found.")
        await db.delete(row)
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.offer_deleted",
            resource_type="promotional_offer",
            resource_id=str(offer_id),
            details={"title": row.title},
            request=request,
        )
    return {"deleted": True}


@router.get("/popups")
async def list_admin_popups(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:read")),
):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(
            select(PromotionalPopup).order_by(PromotionalPopup.priority.asc(), PromotionalPopup.created_at.desc())
        )).all()
        stats = await summarize_entity_analytics(db, "popup", [r.id for r in rows])
        audit_rows = (await db.scalars(
            select(AdminAuditLog)
            .where(AdminAuditLog.resource_type.in_(["promotional_popup", "promotion_media"]))
            .order_by(AdminAuditLog.created_at.desc())
            .limit(30)
        )).all()
        return {
            "items": [_serialize_popup(r, stats.get(r.id)) for r in rows],
            "audit_logs": [
                {
                    "id": str(a.id),
                    "admin_email": a.admin_email,
                    "action": a.action,
                    "resource_id": a.resource_id,
                    "details": a.details,
                    "created_at": a.created_at.isoformat(),
                }
                for a in audit_rows
            ],
        }


@router.post("/popups")
async def create_admin_popup(
    body: PopupCreateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    cta_url = validate_cta_url(body.cta_url)
    sec_url = validate_cta_url(body.secondary_cta_url) if body.secondary_cta_url else None
    validate_schedule(body.starts_at, body.ends_at)
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        row = PromotionalPopup(
            id=uuid4(),
            offer_id=body.offer_id,
            name=body.name.strip(),
            title=body.title.strip(),
            description=body.description.strip(),
            cta_label=body.cta_label.strip(),
            cta_url=cta_url,
            secondary_cta_label=body.secondary_cta_label.strip() if body.secondary_cta_label else None,
            secondary_cta_url=sec_url,
            close_label=body.close_label.strip(),
            desktop_media_key=body.desktop_media_key,
            mobile_media_key=body.mobile_media_key,
            page_targets=body.page_targets or ["*"],
            audience=body.audience,
            device_target=body.device_target,
            display_trigger=body.display_trigger,
            delay_seconds=body.delay_seconds,
            frequency=body.frequency,
            status=body.status,
            priority=body.priority,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            created_by_admin_id=admin.admin_id,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        await db.flush()
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.popup_created",
            resource_type="promotional_popup",
            resource_id=str(row.id),
            details={"name": row.name, "status": row.status},
            request=request,
        )
        return _serialize_popup(row)


@router.patch("/popups/{popup_id}")
async def update_admin_popup(
    popup_id: UUID,
    body: PopupUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    updates = body.model_dump(exclude_unset=True)
    if "cta_url" in updates and updates["cta_url"] is not None:
        updates["cta_url"] = validate_cta_url(updates["cta_url"])
    if "secondary_cta_url" in updates and updates["secondary_cta_url"]:
        updates["secondary_cta_url"] = validate_cta_url(updates["secondary_cta_url"])
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(PromotionalPopup, popup_id)
        if row is None:
            raise ApiError(404, "popup_not_found", "Promotional popup not found.")
        next_starts = updates.get("starts_at", row.starts_at)
        next_ends = updates.get("ends_at", row.ends_at)
        validate_schedule(next_starts, next_ends)
        for k, v in updates.items():
            setattr(row, k, v)
        row.updated_at = utcnow()
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.popup_updated",
            resource_type="promotional_popup",
            resource_id=str(row.id),
            details={k: str(v) if isinstance(v, datetime) else v for k, v in updates.items()},
            request=request,
        )
        return _serialize_popup(row)


@router.post("/popups/{popup_id}/duplicate")
async def duplicate_admin_popup(
    popup_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        src = await db.get(PromotionalPopup, popup_id)
        if src is None:
            raise ApiError(404, "popup_not_found", "Promotional popup not found.")
        dup = PromotionalPopup(
            id=uuid4(),
            offer_id=src.offer_id,
            name=f"{src.name} (Copy)"[:140],
            title=src.title,
            description=src.description,
            cta_label=src.cta_label,
            cta_url=src.cta_url,
            secondary_cta_label=src.secondary_cta_label,
            secondary_cta_url=src.secondary_cta_url,
            close_label=src.close_label,
            desktop_media_key=src.desktop_media_key,
            mobile_media_key=src.mobile_media_key,
            page_targets=list(src.page_targets or ["*"]),
            audience=src.audience,
            device_target=src.device_target,
            display_trigger=src.display_trigger,
            delay_seconds=src.delay_seconds,
            frequency=src.frequency,
            status="draft",
            priority=src.priority + 1,
            starts_at=src.starts_at,
            ends_at=src.ends_at,
            created_by_admin_id=admin.admin_id,
            created_at=now,
            updated_at=now,
        )
        db.add(dup)
        await db.flush()
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.popup_duplicated",
            resource_type="promotional_popup",
            resource_id=str(dup.id),
            details={"source_id": str(src.id)},
            request=request,
        )
        return _serialize_popup(dup)


@router.delete("/popups/{popup_id}")
async def delete_admin_popup(
    popup_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(PromotionalPopup, popup_id)
        if row is None:
            raise ApiError(404, "popup_not_found", "Promotional popup not found.")
        await db.delete(row)
        await log_admin_action(
            db,
            admin=admin,
            action="promotions.popup_deleted",
            resource_type="promotional_popup",
            resource_id=str(popup_id),
            details={"name": row.name},
            request=request,
        )
    return {"deleted": True}


@router.get("/analytics")
async def get_admin_promotion_analytics(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:read")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        offers = (await db.scalars(select(PromotionalOffer))).all()
        popups = (await db.scalars(select(PromotionalPopup))).all()
        ev_counts = (
            await db.execute(
                select(
                    PromotionAnalyticsEvent.event_type,
                    func.count(PromotionAnalyticsEvent.id),
                    func.count(func.distinct(PromotionAnalyticsEvent.viewer_key_hash)),
                ).group_by(PromotionAnalyticsEvent.event_type)
            )
        ).all()
        device_rows = (
            await db.execute(
                select(PromotionAnalyticsEvent.device_type, func.count(PromotionAnalyticsEvent.id))
                .group_by(PromotionAnalyticsEvent.device_type)
            )
        ).all()
        page_rows = (
            await db.execute(
                select(PromotionAnalyticsEvent.page_path, func.count(PromotionAnalyticsEvent.id))
                .group_by(PromotionAnalyticsEvent.page_path)
                .order_by(func.count(PromotionAnalyticsEvent.id).desc())
                .limit(10)
            )
        ).all()

        totals = {"impressions": 0, "unique_viewers": 0, "clicks": 0, "dismissals": 0}
        for ev_type, cnt, uniq in ev_counts:
            if ev_type == "impression":
                totals["impressions"] = int(cnt)
                totals["unique_viewers"] = int(uniq)
            elif ev_type == "click":
                totals["clicks"] = int(cnt)
            elif ev_type == "dismiss":
                totals["dismissals"] = int(cnt)

        return {
            "totals": totals,
            "offers_summary": {
                "total": len(offers),
                "published": sum(1 for o in offers if effective_offer_status(o, now) == "published"),
                "draft": sum(1 for o in offers if effective_offer_status(o, now) == "draft"),
                "expired": sum(1 for o in offers if effective_offer_status(o, now) == "expired"),
            },
            "popups_summary": {
                "total": len(popups),
                "active": sum(1 for p in popups if effective_popup_status(p, now) == "active"),
                "draft": sum(1 for p in popups if effective_popup_status(p, now) == "draft"),
                "expired": sum(1 for p in popups if effective_popup_status(p, now) == "expired"),
            },
            "device_breakdown": {str(d): int(c) for d, c in device_rows},
            "page_breakdown": [{"page": str(p), "events": int(c)} for p, c in page_rows],
        }
