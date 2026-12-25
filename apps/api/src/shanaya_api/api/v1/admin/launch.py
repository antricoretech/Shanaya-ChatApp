"""Admin APIs for Automatic Launch Management."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AdminAuditLog, LaunchConfig, utcnow
from shanaya_api.launch.service import (
    _image_urls_for,
    build_admin_launch_payload,
    compute_effective_state,
    delete_launch_asset,
    format_launch_label,
    get_or_create_launch_config,
    invalidate_launch_gate_cache,
    process_and_store_launch_image,
    resolve_utc_datetime,
    sanitize_plain_text,
)

router = APIRouter(prefix="/launch", tags=["admin-launch"])


class LaunchDraftInput(BaseModel):
    enabled: bool = False
    launch_date: str = Field(..., min_length=10, max_length=10)
    launch_time: str = Field(..., min_length=5, max_length=8)
    display_timezone: str = Field(default="Asia/Kolkata", min_length=2, max_length=64)
    headline: str = Field(..., min_length=1, max_length=200)
    subtitle: str = Field(default="", max_length=280)
    secondary_text: str = Field(default="", max_length=280)
    countdown_enabled: bool = True
    automatic_launch_enabled: bool = True
    automatic_redirect_enabled: bool = True
    text_alignment: Literal["center", "left", "right"] = "center"
    overlay_opacity: float = Field(default=0.45, ge=0.0, le=0.95)
    focal_point_x: float = Field(default=50.0, ge=0.0, le=100.0)
    focal_point_y: float = Field(default=50.0, ge=0.0, le=100.0)


class LaunchPublishInput(BaseModel):
    confirm_disable_prelaunch: bool = False


class EmergencyActionInput(BaseModel):
    confirm: bool = True
    reason: str | None = Field(default=None, max_length=240)


def _now(request: Request) -> datetime:
    clock_fn = getattr(request.app.state, "launch_clock", None)
    return clock_fn() if callable(clock_fn) else utcnow()


@router.get("")
async def get_admin_launch(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:read")),
):
    now = _now(request)
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        state = compute_effective_state(row, now)
        if state["auto_released_now"] and row.launch_completed_at is None:
            row.launch_completed_at = now
            row.status = "live"
            row.updated_at = now
        payload = build_admin_launch_payload(row, now)
        audits = (
            await db.scalars(
                select(AdminAuditLog)
                .where(AdminAuditLog.resource_type == "launch_config")
                .order_by(AdminAuditLog.created_at.desc())
                .limit(25)
            )
        ).all()
        payload["audit_logs"] = [
            {
                "id": str(a.id),
                "admin_email": a.admin_email,
                "action": a.action,
                "details": a.details,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ]
        return payload


@router.put("/draft")
async def save_launch_draft(
    body: LaunchDraftInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    # Validate date, time, and timezone strictly
    resolve_utc_datetime(body.launch_date, body.launch_time, body.display_timezone)
    headline = sanitize_plain_text(body.headline, max_len=200)
    if not headline:
        raise ApiError(422, "invalid_headline", "Headline is required.")
    subtitle = sanitize_plain_text(body.subtitle, max_len=280)
    secondary_text = sanitize_plain_text(body.secondary_text, max_len=280)

    now = _now(request)
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        draft = dict(row.draft_config or {})
        draft.update(
            {
                "enabled": bool(body.enabled),
                "launch_date": body.launch_date.strip(),
                "launch_time": body.launch_time.strip()[:5],
                "display_timezone": body.display_timezone.strip(),
                "headline": headline,
                "subtitle": subtitle,
                "secondary_text": secondary_text,
                "countdown_enabled": bool(body.countdown_enabled),
                "automatic_launch_enabled": bool(body.automatic_launch_enabled),
                "automatic_redirect_enabled": bool(body.automatic_redirect_enabled),
                "text_alignment": body.text_alignment,
                "overlay_opacity": round(float(body.overlay_opacity), 2),
                "focal_point_x": round(float(body.focal_point_x), 1),
                "focal_point_y": round(float(body.focal_point_y), 1),
            }
        )
        row.draft_config = draft
        row.draft_version = int(row.draft_version or 1) + 1
        row.updated_at = now
        row.updated_by = admin.email
        await log_admin_action(
            db,
            admin=admin,
            action="launch.draft_updated",
            resource_type="launch_config",
            resource_id=str(row.id),
            details={"draft_version": row.draft_version, "launch_date": draft["launch_date"], "launch_time": draft["launch_time"]},
            request=request,
        )
        return build_admin_launch_payload(row, now)


@router.post("/publish")
async def publish_launch_config(
    body: LaunchPublishInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:publish")),
):
    now = _now(request)
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        draft = dict(row.draft_config or {})
        dt_utc = resolve_utc_datetime(
            str(draft.get("launch_date") or settings.launch_default_date),
            str(draft.get("launch_time") or settings.launch_default_time),
            str(draft.get("display_timezone") or settings.launch_default_timezone),
        )
        next_enabled = bool(draft.get("enabled", False))
        # Disabling an active prelaunch gate requires explicit confirmation
        if row.enabled and row.launch_completed_at is None and not next_enabled and not body.confirm_disable_prelaunch:
            raise ApiError(
                409,
                "confirm_disable_required",
                "Disabling an active prelaunch gate requires explicit confirmation.",
            )

        old_published_key = row.image_storage_key
        new_image_key = draft.get("image_storage_key")

        # Never re-enable a completed launch gate merely by publishing edits
        if row.launch_completed_at is not None:
            row.enabled = False
        else:
            row.enabled = next_enabled

        row.launch_datetime_utc = dt_utc
        row.display_timezone = str(draft.get("display_timezone") or settings.launch_default_timezone)
        row.headline = sanitize_plain_text(draft.get("headline"), max_len=200, default="Something special is coming… ♡")
        row.subtitle = sanitize_plain_text(draft.get("subtitle"), max_len=280)
        row.secondary_text = sanitize_plain_text(draft.get("secondary_text"), max_len=280)
        row.countdown_enabled = bool(draft.get("countdown_enabled", True))
        row.automatic_launch_enabled = bool(draft.get("automatic_launch_enabled", True))
        row.automatic_redirect_enabled = bool(draft.get("automatic_redirect_enabled", True))
        row.text_alignment = str(draft.get("text_alignment") or "center")
        row.overlay_opacity = float(draft.get("overlay_opacity", 0.45))
        row.image_storage_key = new_image_key
        row.image_metadata = dict(draft.get("image_metadata") or {})
        row.focal_point_x = float(draft.get("focal_point_x", 50.0))
        row.focal_point_y = float(draft.get("focal_point_y", 50.0))
        row.published_version = int(row.published_version or 0) + 1
        row.published_at = now
        row.published_by = admin.email
        row.updated_at = now
        row.updated_by = admin.email

        state = compute_effective_state(row, now)
        if state["auto_released_now"] and row.launch_completed_at is None:
            row.launch_completed_at = now
        row.status = compute_effective_state(row, now)["status"]

        if old_published_key and old_published_key != new_image_key:
            delete_launch_asset(settings.media_storage_dir, old_published_key)

        await log_admin_action(
            db,
            admin=admin,
            action="launch.published",
            resource_type="launch_config",
            resource_id=str(row.id),
            details={
                "published_version": row.published_version,
                "enabled": row.enabled,
                "status": row.status,
                "launch_datetime_utc": row.launch_datetime_utc.isoformat(),
            },
            request=request,
        )
        invalidate_launch_gate_cache()
        return build_admin_launch_payload(row, now)


@router.post("/image")
async def upload_launch_image(
    request: Request,
    file: UploadFile = File(...),
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    now = _now(request)
    settings = request.app.state.settings
    asset_key, metadata = await process_and_store_launch_image(settings.media_storage_dir, file)
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        draft = dict(row.draft_config or {})
        prev_draft_key = draft.get("image_storage_key")
        draft["image_storage_key"] = asset_key
        draft["image_metadata"] = metadata
        row.draft_config = draft
        row.draft_version = int(row.draft_version or 1) + 1
        row.updated_at = now
        row.updated_by = admin.email

        if prev_draft_key and prev_draft_key != row.image_storage_key:
            delete_launch_asset(settings.media_storage_dir, prev_draft_key)

        await log_admin_action(
            db,
            admin=admin,
            action="launch.image_uploaded",
            resource_type="launch_config",
            resource_id=str(row.id),
            details={"asset_key": asset_key, "width": metadata.get("width"), "height": metadata.get("height")},
            request=request,
        )
        return build_admin_launch_payload(row, now)


@router.delete("/image")
async def delete_launch_image(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:write")),
):
    now = _now(request)
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        draft = dict(row.draft_config or {})
        prev_draft_key = draft.get("image_storage_key")
        draft["image_storage_key"] = None
        draft["image_metadata"] = {}
        row.draft_config = draft
        row.draft_version = int(row.draft_version or 1) + 1
        row.updated_at = now
        row.updated_by = admin.email

        if prev_draft_key and prev_draft_key != row.image_storage_key:
            delete_launch_asset(settings.media_storage_dir, prev_draft_key)

        await log_admin_action(
            db,
            admin=admin,
            action="launch.image_removed",
            resource_type="launch_config",
            resource_id=str(row.id),
            details={},
            request=request,
        )
        return build_admin_launch_payload(row, now)


@router.post("/preview")
async def preview_launch_draft(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:read")),
):
    now = _now(request)
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db:
        row = await get_or_create_launch_config(db, settings)
        draft = dict(row.draft_config or {})
        dt_utc = resolve_utc_datetime(
            str(draft.get("launch_date") or settings.launch_default_date),
            str(draft.get("launch_time") or settings.launch_default_time),
            str(draft.get("display_timezone") or settings.launch_default_timezone),
        )
        media = _image_urls_for(draft.get("image_storage_key"), draft.get("image_metadata"))
        return {
            "launchAt": dt_utc.isoformat(),
            "serverNow": now.isoformat(),
            "displayTimezone": str(draft.get("display_timezone") or settings.launch_default_timezone),
            "launched": False,
            "publicAvailable": False,
            "status": "preview",
            "countdownEnabled": bool(draft.get("countdown_enabled", True)),
            "automaticRedirectEnabled": bool(draft.get("automatic_redirect_enabled", True)),
            "headline": sanitize_plain_text(draft.get("headline"), max_len=200, default="Something special is coming… ♡"),
            "subtitle": sanitize_plain_text(draft.get("subtitle"), max_len=280),
            "secondaryText": sanitize_plain_text(draft.get("secondary_text"), max_len=280),
            "launchTimeLabel": format_launch_label(dt_utc, str(draft.get("display_timezone") or settings.launch_default_timezone), now),
            "textAlignment": str(draft.get("text_alignment") or "center"),
            "overlayOpacity": float(draft.get("overlay_opacity", 0.45)),
            "focalPointX": float(draft.get("focal_point_x", 50.0)),
            "focalPointY": float(draft.get("focal_point_y", 50.0)),
            "imageUrl": media["master_url"],
            "imageVariants": media["variants"],
            "imageWidth": (draft.get("image_metadata") or {}).get("width"),
            "imageHeight": (draft.get("image_metadata") or {}).get("height"),
            "blurDataUrl": media["blur_data_url"],
            "publishedVersion": row.published_version,
        }


@router.post("/emergency-close")
async def emergency_close_launch(
    body: EmergencyActionInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:publish")),
):
    if not body.confirm:
        raise ApiError(400, "confirmation_required", "Explicit confirmation is required for emergency close.")
    now = _now(request)
    settings = request.app.state.settings
    reason = sanitize_plain_text(body.reason, max_len=240, default="Maintenance / emergency gate enabled by administrator")
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        row.emergency_closed = True
        row.emergency_reason = reason
        row.status = "emergency_closed"
        row.updated_at = now
        row.updated_by = admin.email
        await log_admin_action(
            db,
            admin=admin,
            action="launch.emergency_closed",
            resource_type="launch_config",
            resource_id=str(row.id),
            details={"reason": reason},
            request=request,
        )
        invalidate_launch_gate_cache()
        return build_admin_launch_payload(row, now)


@router.post("/emergency-open")
async def emergency_open_launch(
    body: EmergencyActionInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:publish")),
):
    if not body.confirm:
        raise ApiError(400, "confirmation_required", "Explicit confirmation is required to lift emergency close.")
    now = _now(request)
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        row.emergency_closed = False
        row.emergency_reason = None
        state = compute_effective_state(row, now)
        if state["auto_released_now"] and row.launch_completed_at is None:
            row.launch_completed_at = now
        row.status = compute_effective_state(row, now)["status"]
        row.updated_at = now
        row.updated_by = admin.email
        await log_admin_action(
            db,
            admin=admin,
            action="launch.emergency_opened",
            resource_type="launch_config",
            resource_id=str(row.id),
            details={"status": row.status},
            request=request,
        )
        invalidate_launch_gate_cache()
        return build_admin_launch_payload(row, now)


@router.post("/reopen-prelaunch")
async def reopen_prelaunch(
    body: EmergencyActionInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("promotions:publish")),
):
    """Explicitly re-arm prelaunch gate after a previous launch completed, using the draft schedule."""
    if not body.confirm:
        raise ApiError(400, "confirmation_required", "Explicit confirmation is required to re-open prelaunch.")
    now = _now(request)
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await get_or_create_launch_config(db, settings)
        draft = dict(row.draft_config or {})
        dt_utc = resolve_utc_datetime(
            str(draft.get("launch_date") or settings.launch_default_date),
            str(draft.get("launch_time") or settings.launch_default_time),
            str(draft.get("display_timezone") or settings.launch_default_timezone),
        )
        if dt_utc <= now:
            raise ApiError(422, "future_schedule_required", "Cannot re-open prelaunch with a past or current launch timestamp.")
        row.launch_completed_at = None
        row.emergency_closed = False
        row.emergency_reason = None
        row.enabled = True
        row.launch_datetime_utc = dt_utc
        row.display_timezone = str(draft.get("display_timezone") or settings.launch_default_timezone)
        row.status = "prelaunch_active"
        row.published_version = int(row.published_version or 0) + 1
        row.published_at = now
        row.published_by = admin.email
        row.updated_at = now
        row.updated_by = admin.email
        await log_admin_action(
            db,
            admin=admin,
            action="launch.prelaunch_reopened",
            resource_type="launch_config",
            resource_id=str(row.id),
            details={"launch_datetime_utc": dt_utc.isoformat()},
            request=request,
        )
        invalidate_launch_gate_cache()
        return build_admin_launch_payload(row, now)
