"""Admin background jobs and audit log endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AdminAuditLog, CatalogMedia, EmailOutbox, Release, ReleaseReminder, utcnow
from shanaya_api.schemas.admin import AdminAuditLogOutput

router = APIRouter()


@router.get("/jobs")
async def list_jobs(request: Request, admin: AdminIdentity = Depends(require_admin("jobs:read"))):
    async with request.app.state.resources.sessions() as db, db.begin():
        reminders = (await db.execute(
            select(ReleaseReminder, Release.title)
            .join(Release, ReleaseReminder.release_id == Release.id)
            .order_by(ReleaseReminder.due_at.desc())
            .limit(50)
        )).all()

        outbox_count = (await db.scalar(select(func.count(EmailOutbox.id)))) or 0

        from datetime import datetime
        from shanaya_api.discover_daily import IST, _get_setting_value, compute_daily_ist_slots
        from shanaya_api.discover_feed import load_discover_posts, parse_iso_datetime
        from shanaya_api.moments_daily import ensure_upcoming_moment_releases
        from shanaya_api.runtime_settings import build_effective_settings

        effective, _ = await build_effective_settings(request.app.state.settings, db)
        now_ist = datetime.now(IST)
        today_ist = now_ist.strftime("%Y-%m-%d")
        discover_enabled = bool(
            getattr(effective, "discover_daily_enabled", False)
            and getattr(effective, "ai_gen_discover_enabled", True)
        )
        posts_per_day = int(getattr(effective, "discover_daily_posts_per_day", 3) or 3)
        interval_hours = int(getattr(effective, "discover_daily_interval_hours", 6) or 6)
        start_time_ist = str(getattr(effective, "discover_daily_start_time_ist", "00:15") or "00:15")
        slots = compute_daily_ist_slots(start_time_ist, posts_per_day, interval_hours, ref_ist=now_ist)
        completed_raw = await _get_setting_value(db, effective, "discover_daily_completed_slots_ist", [])
        last_run_ist = str((await _get_setting_value(db, effective, "discover_daily_last_run_ist", "")) or "")
        completed_set = {str(item) for item in (completed_raw if isinstance(completed_raw, list) else [])}
        completed_today = [item for item in completed_set if item.startswith(f"{today_ist}#")]

        discover_slots_timeline = []
        for idx, slot_dt in enumerate(slots):
            slot_key = f"{today_ist}#{slot_dt.strftime('%H:%M')}"
            idx_key = f"{today_ist}#{idx}"
            if slot_key in completed_set or idx_key in completed_set:
                slot_status = "completed"
            elif not discover_enabled:
                slot_status = "disabled"
            elif slot_dt <= now_ist:
                slot_status = "pending"
            else:
                slot_status = "upcoming"
            discover_slots_timeline.append(
                {
                    "slot_key": slot_key,
                    "time_ist": slot_dt.strftime("%d %b %Y, %I:%M %p IST"),
                    "scheduled_at": slot_dt.isoformat(),
                    "status": slot_status,
                }
            )

        discover_recent_runs = []
        for post in load_discover_posts(effective.media_storage_dir)[:30]:
            created_raw = str(post.get("created_at") or "")
            created_dt = parse_iso_datetime(created_raw) if created_raw else None
            media_urls = post.get("media_urls") or []
            img_url = media_urls[0] if media_urls else post.get("poster_url")
            discover_recent_runs.append(
                {
                    "id": str(post.get("id") or ""),
                    "section": "discover",
                    "title": str(post.get("title") or "Discover Post"),
                    "subtitle": str(post.get("caption") or "")[:140],
                    "status": str(post.get("status") or "published"),
                    "provider_used": str(post.get("provider_used") or post.get("author") or "pixverse"),
                    "created_at": created_raw,
                    "created_ist": created_dt.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST") if created_dt else created_raw,
                    "image_url": img_url,
                }
            )

        moment_enabled = bool(
            getattr(effective, "moment_daily_enabled", True)
            and getattr(effective, "ai_gen_moments_enabled", True)
        )
        if moment_enabled:
            upcoming_releases = await ensure_upcoming_moment_releases(db, effective, count=15)
        else:
            upcoming_releases = (
                await db.scalars(
                    select(Release)
                    .where(Release.status == "scheduled")
                    .order_by(Release.release_at.asc(), Release.id.asc())
                    .limit(20)
                )
            ).all()
        moment_media_rows = (
            await db.scalars(
                select(CatalogMedia)
                .where(
                    (CatalogMedia.provenance.like("moments_daily%"))
                    | (CatalogMedia.synthetic == False)  # noqa: E712
                )
                .order_by(CatalogMedia.created_at.desc())
                .limit(30)
            )
        ).all()
        moment_last_run = await _get_setting_value(db, effective, "moment_daily_last_run_ist", "")

        return {
            "outbox_unsent_count": outbox_count,
            "discover_daily": {
                "enabled": discover_enabled,
                "posts_per_day": posts_per_day,
                "interval_hours": interval_hours,
                "start_time_ist": start_time_ist,
                "last_run_ist": last_run_ist,
                "completed_slots_today": completed_today,
                "slots_ist": [s.strftime("%I:%M %p IST") for s in slots],
                "slots_timeline": discover_slots_timeline,
                "recent_runs": discover_recent_runs,
            },
            "moment_daily": {
                "enabled": bool(
                    getattr(effective, "moment_daily_enabled", True)
                    and getattr(effective, "ai_gen_moments_enabled", True)
                ),
                "schedule_time_ist": str(getattr(effective, "moment_schedule_time_ist", "09:00") or "09:00"),
                "interval_days": int(getattr(effective, "moment_schedule_interval_days", 1) or 1),
                "upcoming_count": len(upcoming_releases),
                "last_run_ist": str(moment_last_run or ""),
                "upcoming_releases": [
                    {
                        "id": str(rel.id),
                        "section": "moments",
                        "title": rel.title,
                        "category": rel.category,
                        "required_plan": rel.required_plan,
                        "description": rel.description.split("[Scene:")[0].strip() if rel.description else "",
                        "release_at": rel.release_at.isoformat(),
                        "release_ist": rel.release_at.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST"),
                        "status": "upcoming",
                    }
                    for rel in upcoming_releases
                ],
                "recent_runs": [
                    {
                        "id": str(m.id),
                        "section": "moments",
                        "title": m.title,
                        "subtitle": f"{m.collection} · {m.required_plan}",
                        "status": m.status,
                        "provider_used": (m.provenance or "moments_daily").replace("moments_daily:", ""),
                        "created_at": m.created_at.isoformat(),
                        "created_ist": m.created_at.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST"),
                        "image_url": f"/api/v1/admin/media/{m.id}/preview",
                    }
                    for m in moment_media_rows
                ],
            },
            "reminders": [
                {
                    "id": str(rem.id),
                    "release_id": str(rem.release_id),
                    "release_title": r_title,
                    "status": rem.status,
                    "attempts": rem.attempts,
                    "due_at": rem.due_at.isoformat(),
                }
                for rem, r_title in reminders
            ],
        }


@router.post("/jobs/reminders/{reminder_id}/retry")
async def retry_reminder_job(
    request: Request,
    reminder_id: UUID,
    admin: AdminIdentity = Depends(require_admin("jobs:retry")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        rem = (await db.execute(
            select(ReleaseReminder).where(ReleaseReminder.id == reminder_id)
        )).scalar_one_or_none()

        if not rem:
            raise ApiError(404, "reminder_not_found", "Reminder not found.")

        rem.status = "pending"
        rem.attempts = 0
        rem.due_at = now

        await log_admin_action(
            db, admin, "reminder_retry", "release_reminder", str(reminder_id),
            {"release_id": str(rem.release_id)}, request
        )

    return {"status": "retried", "id": str(reminder_id)}


@router.get("/audit-logs", response_model=list[AdminAuditLogOutput])
async def list_audit_logs(
    request: Request,
    action: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("audit:read")),
):
    async with request.app.state.resources.sessions() as db:
        query = select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc())
        if action:
            query = query.where(AdminAuditLog.action == action)

        logs = (await db.execute(query.limit(limit).offset(offset))).scalars().all()

        return [
            AdminAuditLogOutput(
                id=log.id,
                admin_user_id=log.admin_user_id,
                admin_email=log.admin_email,
                role=log.role,
                action=log.action,
                resource_type=log.resource_type,
                resource_id=log.resource_id,
                details=log.details or {},
                ip_address=log.ip_address,
                created_at=log.created_at,
            )
            for log in logs
        ]
