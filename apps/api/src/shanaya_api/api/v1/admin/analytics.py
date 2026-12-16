"""Admin usage analytics and Email Outbox inspection endpoints."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, require_admin
from shanaya_api.db.models import (
    Conversation,
    EmailOutbox,
    Generation,
    MediaUnlock,
    MembershipSubscription,
    Message,
    User,
    utcnow,
)

router = APIRouter()


@router.get("/analytics")
async def get_admin_analytics(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    now = utcnow()
    since_7d = now - timedelta(days=7)

    async with request.app.state.resources.sessions() as db:
        total_users = (await db.scalar(select(func.count()).select_from(User))) or 0
        total_conversations = (await db.scalar(select(func.count()).select_from(Conversation))) or 0
        total_messages = (await db.scalar(select(func.count()).select_from(Message))) or 0
        total_generations = (await db.scalar(select(func.count()).select_from(Generation))) or 0
        total_unlocks = (await db.scalar(select(func.count()).select_from(MediaUnlock))) or 0
        pending_emails = (await db.scalar(select(func.count()).select_from(EmailOutbox))) or 0

        msg_day_col = func.date_trunc("day", Message.created_at)
        msg_rows = (
            await db.execute(
                select(msg_day_col.label("day"), func.count().label("cnt"))
                .where(Message.created_at >= since_7d)
                .group_by(msg_day_col)
                .order_by(msg_day_col)
            )
        ).all()

        gen_day_col = func.date_trunc("day", Generation.created_at)
        gen_rows = (
            await db.execute(
                select(gen_day_col.label("day"), func.count().label("cnt"))
                .where(Generation.created_at >= since_7d)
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
        "totals": {
            "users": total_users,
            "conversations": total_conversations,
            "messages": total_messages,
            "generations": total_generations,
            "media_unlocks": total_unlocks,
            "pending_emails": pending_emails,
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
