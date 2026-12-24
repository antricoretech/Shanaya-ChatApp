"""Admin Image Generation & PixVerse Monitor API."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, require_admin
from shanaya_api.db.models import CreditLedger, ImageGenerationEvent, User, utcnow
from shanaya_api.inference.image_gen import _resolve_pixverse_bin, get_pixverse_queue_snapshot

router = APIRouter(prefix="/image-monitor", tags=["admin-image-monitor"])


def _bucket_label(dt: Any, hourly: bool) -> tuple[str, str]:
    if hourly:
        return dt.strftime("%Y-%m-%d %H:00"), dt.strftime("%H:00")
    return dt.strftime("%Y-%m-%d"), dt.strftime("%d %b")


@router.get("")
async def get_image_monitor(
    request: Request,
    window: str = Query("7d", pattern="^(24h|7d|30d)$"),
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    now = utcnow()
    since = now - (timedelta(hours=24) if window == "24h" else (timedelta(days=30) if window == "30d" else timedelta(days=7)))
    settings = request.app.state.settings

    cli_bin = _resolve_pixverse_bin(settings)
    cli_available = Path(cli_bin).is_file() or bool(
        cli_bin != "pixverse" and Path(cli_bin).exists()
    )
    if not cli_available:
        import shutil
        cli_available = shutil.which(cli_bin) is not None

    pixverse_info = {
        "mode": getattr(settings, "image_provider_mode", "disabled"),
        "model": getattr(settings, "pixverse_image_model", "seedream-4.0"),
        "relax_mode": bool(getattr(settings, "pixverse_relax_mode", True)),
        "cli_available": cli_available,
        "cli_path": cli_bin,
        "queue": get_pixverse_queue_snapshot(),
    }

    async with request.app.state.resources.sessions() as db:
        events = (
            await db.scalars(
                select(ImageGenerationEvent)
                .where(ImageGenerationEvent.created_at >= since)
                .order_by(ImageGenerationEvent.created_at.desc())
                .limit(2000)
            )
        ).all()

        total_requested = len(events)
        completed = sum(1 for e in events if e.status == "completed")
        moderated = sum(1 for e in events if e.status == "moderated")
        timeout = sum(1 for e in events if e.status == "timeout")
        queue_timeout = sum(1 for e in events if e.status == "queue_timeout")
        rate_limited = sum(1 for e in events if e.status == "rate_limited")
        failed = total_requested - completed
        latencies = [int(e.latency_ms) for e in events if e.status == "completed" and e.latency_ms is not None]
        waits = [int(e.queue_wait_ms) for e in events if e.queue_wait_ms is not None]

        # Credit ledger truth for image_request debits & refunds
        credits_consumed_window = abs(int(
            (await db.scalar(
                select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(
                    CreditLedger.action_type == "image_request",
                    CreditLedger.amount < 0,
                    CreditLedger.created_at >= since,
                )
            )) or 0
        ))
        credits_refunded_window = int(
            (await db.scalar(
                select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(
                    CreditLedger.action_type == "image_request",
                    CreditLedger.amount > 0,
                    CreditLedger.created_at >= since,
                )
            )) or 0
        )
        credits_consumed_total = abs(int(
            (await db.scalar(
                select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(
                    CreditLedger.action_type == "image_request",
                    CreditLedger.amount < 0,
                )
            )) or 0
        ))

        by_source: dict[str, dict[str, int]] = {}
        by_model: dict[str, dict[str, int]] = {}
        by_ratio: dict[str, int] = {}

        hourly = window == "24h"
        steps = 24 if hourly else (30 if window == "30d" else 7)
        buckets: dict[str, dict[str, Any]] = {}
        for i in range(steps - 1, -1, -1):
            dt = now - (timedelta(hours=i) if hourly else timedelta(days=i))
            bkey, blabel = _bucket_label(dt, hourly)
            buckets[bkey] = {"key": bkey, "label": blabel, "completed": 0, "failed": 0}

        for ev in events:
            src = by_source.setdefault(ev.source, {"requested": 0, "completed": 0, "failed": 0})
            src["requested"] += 1
            if ev.status == "completed":
                src["completed"] += 1
            else:
                src["failed"] += 1

            mdl_name = ev.model_used or ev.model_requested
            mdl = by_model.setdefault(mdl_name, {"requested": 0, "completed": 0, "failed": 0})
            mdl["requested"] += 1
            if ev.status == "completed":
                mdl["completed"] += 1
            else:
                mdl["failed"] += 1

            by_ratio[ev.aspect_ratio] = by_ratio.get(ev.aspect_ratio, 0) + 1

            bkey, _ = _bucket_label(ev.created_at, hourly)
            if bkey in buckets:
                if ev.status == "completed":
                    buckets[bkey]["completed"] += 1
                else:
                    buckets[bkey]["failed"] += 1

        top_rows = (
            await db.execute(
                select(
                    User.email,
                    func.count(CreditLedger.id).label("req_count"),
                    func.coalesce(func.sum(CreditLedger.amount), 0).label("net_amount"),
                )
                .join(User, User.id == CreditLedger.user_id)
                .where(
                    CreditLedger.action_type == "image_request",
                    CreditLedger.amount < 0,
                    CreditLedger.created_at >= since,
                )
                .group_by(User.email)
                .order_by(func.sum(CreditLedger.amount).asc())
                .limit(10)
            )
        ).all()
        top_users = [
            {
                "email": email,
                "requests": int(req_count),
                "credits_consumed": abs(int(net_amount or 0)),
            }
            for email, req_count, net_amount in top_rows
        ]

        recent_rows = (
            await db.execute(
                select(ImageGenerationEvent, User.email)
                .outerjoin(User, User.id == ImageGenerationEvent.user_id)
                .order_by(ImageGenerationEvent.created_at.desc())
                .limit(40)
            )
        ).all()
        recent_events = [
            {
                "id": str(ev.id),
                "user_email": email or ("system" if ev.source != "chat" else "guest"),
                "source": ev.source,
                "provider": ev.provider,
                "model_requested": ev.model_requested,
                "model_used": ev.model_used,
                "aspect_ratio": ev.aspect_ratio,
                "relax_mode": ev.relax_mode,
                "status": ev.status,
                "credits_charged": ev.credits_charged,
                "latency_ms": ev.latency_ms,
                "queue_wait_ms": ev.queue_wait_ms,
                "error_message": ev.error_message,
                "created_at": ev.created_at.isoformat(),
            }
            for ev, email in recent_rows
        ]

    return {
        "window": window,
        "pixverse": pixverse_info,
        "summary": {
            "total_requested": total_requested,
            "completed": completed,
            "failed": failed,
            "moderated": moderated,
            "timeout": timeout,
            "queue_timeout": queue_timeout,
            "rate_limited": rate_limited,
            "success_rate": round((completed / total_requested) * 100.0, 1) if total_requested else 100.0,
            "avg_latency_ms": int(round(sum(latencies) / len(latencies))) if latencies else None,
            "avg_queue_wait_ms": int(round(sum(waits) / len(waits))) if waits else 0,
            "credits_consumed_window": credits_consumed_window,
            "credits_refunded_window": credits_refunded_window,
            "credits_consumed_total": credits_consumed_total,
        },
        "by_source": by_source,
        "by_model": by_model,
        "by_ratio": by_ratio,
        "trend": list(buckets.values()),
        "top_users": top_users,
        "recent_events": recent_events,
    }
