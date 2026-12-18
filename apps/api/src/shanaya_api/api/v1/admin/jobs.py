"""Admin background jobs and audit log endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AdminAuditLog, EmailOutbox, Release, ReleaseReminder, utcnow
from shanaya_api.schemas.admin import AdminAuditLogOutput

router = APIRouter()


@router.get("/jobs")
async def list_jobs(request: Request, admin: AdminIdentity = Depends(require_admin("jobs:read"))):
    async with request.app.state.resources.sessions() as db:
        reminders = (await db.execute(
            select(ReleaseReminder, Release.title)
            .join(Release, ReleaseReminder.release_id == Release.id)
            .order_by(ReleaseReminder.due_at.desc())
            .limit(50)
        )).all()

        outbox_count = (await db.scalar(select(func.count(EmailOutbox.id)))) or 0

        from datetime import datetime
        from shanaya_api.discover_daily import IST, compute_daily_ist_slots
        from shanaya_api.runtime_settings import build_effective_settings

        effective, _ = await build_effective_settings(request.app.state.settings, db)
        now_ist = datetime.now(IST)
        today_ist = now_ist.strftime("%Y-%m-%d")
        posts_per_day = int(getattr(effective, "discover_daily_posts_per_day", 3) or 3)
        interval_hours = int(getattr(effective, "discover_daily_interval_hours", 6) or 6)
        start_time_ist = str(getattr(effective, "discover_daily_start_time_ist", "00:15") or "00:15")
        slots = compute_daily_ist_slots(start_time_ist, posts_per_day, interval_hours, ref_ist=now_ist)
        completed_raw = getattr(effective, "discover_daily_completed_slots_ist", [])
        completed_today = [
            str(item)
            for item in (completed_raw if isinstance(completed_raw, list) else [])
            if str(item).startswith(f"{today_ist}#")
        ]

        return {
            "outbox_unsent_count": outbox_count,
            "discover_daily": {
                "enabled": bool(
                    getattr(effective, "discover_daily_enabled", False)
                    and getattr(effective, "ai_gen_discover_enabled", True)
                ),
                "posts_per_day": posts_per_day,
                "interval_hours": interval_hours,
                "start_time_ist": start_time_ist,
                "last_run_ist": str(getattr(effective, "discover_daily_last_run_ist", "") or ""),
                "completed_slots_today": completed_today,
                "slots_ist": [s.strftime("%I:%M %p IST") for s in slots],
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
