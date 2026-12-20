"""Admin usage analytics and Email Outbox inspection endpoints."""
from __future__ import annotations

import csv
import io
from datetime import timedelta

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, require_admin
from shanaya_api.db.models import (
    Conversation,
    CreditLedger,
    EmailOutbox,
    Generation,
    MediaUnlock,
    MembershipSubscription,
    Message,
    PaymentOrder,
    User,
    UserSecurityEvent,
    utcnow,
)

router = APIRouter()


@router.get("/analytics")
async def get_admin_analytics(
    request: Request,
    days: int = Query(default=7, ge=1, le=90),
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    now = utcnow()
    since_window = now - timedelta(days=days)
    since_24h = now - timedelta(hours=24)
    since_7d = now - timedelta(days=7)
    since_30d = now - timedelta(days=30)

    async with request.app.state.resources.sessions() as db:
        total_users = (await db.scalar(select(func.count()).select_from(User))) or 0
        verified_users = (await db.scalar(select(func.count()).select_from(User).where(User.email_verified_at.is_not(None)))) or 0
        chatted_users = (await db.scalar(select(func.count(func.distinct(Conversation.owner_id))))) or 0
        paying_users = (await db.scalar(select(func.count(func.distinct(PaymentOrder.user_id))).where(PaymentOrder.status == "succeeded"))) or 0
        dau = (await db.scalar(select(func.count()).select_from(User).where(User.last_seen_at >= since_24h))) or 0
        wau = (await db.scalar(select(func.count()).select_from(User).where(User.last_seen_at >= since_7d))) or 0
        mau = (await db.scalar(select(func.count()).select_from(User).where(User.last_seen_at >= since_30d))) or 0
        flagged_events = (await db.scalar(select(func.count()).select_from(UserSecurityEvent).where(UserSecurityEvent.risk_delta >= 20, UserSecurityEvent.created_at >= since_window))) or 0

        total_conversations = (await db.scalar(select(func.count()).select_from(Conversation))) or 0
        total_messages = (await db.scalar(select(func.count()).select_from(Message))) or 0
        total_generations = (await db.scalar(select(func.count()).select_from(Generation))) or 0
        gen_completed_window = (await db.scalar(select(func.count()).select_from(Generation).where(Generation.status == "completed", Generation.created_at >= since_window))) or 0
        gen_failed_window = (await db.scalar(select(func.count()).select_from(Generation).where(Generation.status == "failed", Generation.created_at >= since_window))) or 0
        total_unlocks = (await db.scalar(select(func.count()).select_from(MediaUnlock))) or 0
        pending_emails = (await db.scalar(select(func.count()).select_from(EmailOutbox))) or 0

        credits_granted_window = int(
            (await db.scalar(select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(CreditLedger.amount > 0, CreditLedger.created_at >= since_window))) or 0
        )
        credits_spent_window = abs(int(
            (await db.scalar(select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(CreditLedger.amount < 0, CreditLedger.created_at >= since_window))) or 0
        ))
        revenue_window_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "succeeded", PaymentOrder.created_at >= since_window))) or 0
        )

        msg_day_col = func.date_trunc("day", Message.created_at)
        msg_rows = (
            await db.execute(
                select(msg_day_col.label("day"), func.count().label("cnt"))
                .where(Message.created_at >= since_window)
                .group_by(msg_day_col)
                .order_by(msg_day_col)
            )
        ).all()

        gen_day_col = func.date_trunc("day", Generation.created_at)
        gen_rows = (
            await db.execute(
                select(gen_day_col.label("day"), func.count().label("cnt"))
                .where(Generation.created_at >= since_window)
                .group_by(gen_day_col)
                .order_by(gen_day_col)
            )
        ).all()

        mode_rows = (
            await db.execute(
                select(Conversation.mode, func.count().label("cnt"))
                .group_by(Conversation.mode)
                .order_by(func.count().desc())
            )
        ).all()

        tier_rows = (
            await db.execute(
                select(MembershipSubscription.plan_code, func.count().label("cnt"))
                .group_by(MembershipSubscription.plan_code)
                .order_by(func.count().desc())
            )
        ).all()

        outbox_rows = (
            await db.scalars(
                select(EmailOutbox).order_by(EmailOutbox.created_at.desc()).limit(25)
            )
        ).all()

    return {
        "window_days": days,
        "totals": {
            "users": total_users,
            "verified_users": int(verified_users),
            "chatted_users": int(chatted_users),
            "paying_users": int(paying_users),
            "dau_24h": int(dau),
            "wau_7d": int(wau),
            "mau_30d": int(mau),
            "flagged_security_events": int(flagged_events),
            "conversations": total_conversations,
            "messages": total_messages,
            "generations": total_generations,
            "generations_completed_window": int(gen_completed_window),
            "generations_failed_window": int(gen_failed_window),
            "media_unlocks": total_unlocks,
            "pending_emails": pending_emails,
            "credits_granted": credits_granted_window,
            "credits_spent": credits_spent_window,
            "revenue_minor": revenue_window_minor,
        },
        "funnel": {
            "signed_up": int(total_users),
            "verified": int(verified_users),
            "chatted": int(chatted_users),
            "paid": int(paying_users),
        },
        "daily_messages_7d": [
            {"date": r.day.strftime("%Y-%m-%d") if r.day else "", "count": int(r.cnt)}
            for r in msg_rows
        ],
        "daily_generations_7d": [
            {"date": r.day.strftime("%Y-%m-%d") if r.day else "", "count": int(r.cnt)}
            for r in gen_rows
        ],
        "modes_breakdown": [{"mode": r.mode, "count": int(r.cnt)} for r in mode_rows],
        "membership_breakdown": [{"plan_code": r.plan_code, "count": int(r.cnt)} for r in tier_rows],
        "email_outbox": [
            {
                "id": str(row.id),
                "user_id": str(row.user_id),
                "kind": "reminder" if row.reminder_id else "auth_token",
                "attempts": row.attempts,
                "next_attempt_at": row.next_attempt_at.isoformat() if row.next_attempt_at else None,
                "expires_at": row.expires_at.isoformat() if row.expires_at else None,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in outbox_rows
        ],
    }


@router.get("/analytics/export.csv")
async def export_admin_analytics_csv(
    request: Request,
    days: int = Query(default=7, ge=1, le=90),
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    payload = await get_admin_analytics(request=request, days=days, admin=admin)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Metric", "Value"])
    for k, v in payload["totals"].items():
        writer.writerow(["totals", k, v])
    for k, v in payload["funnel"].items():
        writer.writerow(["funnel", k, v])
    for item in payload["daily_messages_7d"]:
        writer.writerow(["daily_messages", item["date"], item["count"]])
    for item in payload["daily_generations_7d"]:
        writer.writerow(["daily_generations", item["date"], item["count"]])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="shanaya-analytics-{days}d.csv"'},
    )
