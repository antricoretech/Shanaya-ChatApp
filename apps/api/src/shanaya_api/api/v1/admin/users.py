"""Admin consumer user management endpoints."""
from __future__ import annotations

from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.auth.anti_abuse import record_security_event
from shanaya_api.auth.security import hash_password, normalize_email, validated_password
from shanaya_api.auth.sessions import revoke_all
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    Conversation,
    CreditLedger,
    CreditWallet,
    Generation,
    MediaFavorite,
    MediaUnlock,
    MembershipSubscription,
    Message,
    Session,
    User,
    UserPreferences,
    UserSecurityEvent,
    utcnow,
)
from shanaya_api.schemas.admin import (
    AdminUserActionInput,
    AdminUserCreateInput,
    AdminUserResetPasswordInput,
    AdminUserUpdateInput,
    ConsumerUserDetail,
    ConsumerUserSummary,
)

router = APIRouter()


class AdminAdjustCreditsInput(BaseModel):
    amount: int = Field(..., ge=-100_000, le=100_000)
    reason: str = Field(..., min_length=3, max_length=250)


class AdminClusterSuspendInput(BaseModel):
    user_ids: list[UUID] = Field(..., min_length=1, max_length=50)
    reason: str = Field(..., min_length=3, max_length=500)


@router.get("/users", response_model=list[ConsumerUserSummary])
async def list_users(
    request: Request,
    search: str | None = None,
    status: str | None = None,
    verification_status: str | None = Query(default=None, pattern="^(all|verified|unverified)$"),
    risk_filter: str | None = Query(default=None, pattern="^(all|high|frozen)$"),
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        query = select(User).order_by(User.created_at.desc())
        if status and status != "all":
            query = query.where(User.status == status)
        if verification_status == "verified":
            query = query.where(User.email_verified_at.is_not(None))
        elif verification_status == "unverified":
            query = query.where(User.email_verified_at.is_(None))
        if risk_filter == "high":
            query = query.where(User.risk_score >= 40)
        elif risk_filter == "frozen":
            query = query.where(User.bonus_frozen == True)  # noqa: E712
        if date_from:
            from datetime import UTC, datetime
            try:
                dt_from = datetime.fromisoformat(date_from)
                if dt_from.tzinfo is None:
                    dt_from = dt_from.replace(tzinfo=UTC)
                query = query.where(User.created_at >= dt_from)
            except ValueError:
                pass
        if date_to:
            from datetime import UTC, datetime
            try:
                dt_to = datetime.fromisoformat(date_to)
                if dt_to.tzinfo is None:
                    dt_to = dt_to.replace(tzinfo=UTC)
                query = query.where(User.created_at <= dt_to)
            except ValueError:
                pass
        if search:
            s = f"%{search.strip().lower()}%"
            query = query.where(
                User.email_normalized.ilike(s)
                | User.display_name.ilike(s)
                | User.canonical_email.ilike(s)
            )

        users = (await db.execute(query.limit(limit).offset(offset))).scalars().all()

        results = []
        for u in users:
            sub = (await db.scalar(
                select(MembershipSubscription.plan_code)
                .where(MembershipSubscription.user_id == u.id, MembershipSubscription.status == "active")
            ))
            wallet = await db.get(CreditWallet, u.id)
            results.append(
                ConsumerUserSummary(
                    id=u.id,
                    email=u.email,
                    display_name=u.display_name,
                    status=u.status,
                    email_verified_at=u.email_verified_at,
                    membership_tier="Premium Plus" if sub == "premium_plus" else ("Premium" if sub == "premium" else "Free"),
                    created_at=u.created_at,
                    updated_at=u.updated_at,
                    risk_score=int(getattr(u, "risk_score", 0) or 0),
                    bonus_frozen=bool(getattr(u, "bonus_frozen", False)),
                    credit_balance=int(wallet.balance) if wallet else 0,
                    last_seen_at=getattr(u, "last_seen_at", None),
                )
            )
        return results


@router.get("/users/clusters")
async def list_multi_account_clusters(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    """Detect potential multi-account clusters sharing canonical email, device hash, or IP hash."""
    async with request.app.state.resources.sessions() as db:
        clusters: list[dict] = []

        # 1. Shared device hashes
        dev_rows = (
            await db.execute(
                select(User.signup_device_hash, func.count(User.id).label("cnt"))
                .where(User.signup_device_hash.is_not(None))
                .group_by(User.signup_device_hash)
                .having(func.count(User.id) >= 2)
                .order_by(func.count(User.id).desc())
                .limit(20)
            )
        ).all()
        for dev_hash, cnt in dev_rows:
            members = (
                await db.scalars(
                    select(User).where(User.signup_device_hash == dev_hash).order_by(User.created_at.asc())
                )
            ).all()
            clusters.append({
                "cluster_type": "device",
                "signal_hash": str(dev_hash)[:12],
                "count": int(cnt),
                "members": [
                    {
                        "id": str(m.id),
                        "email": m.email,
                        "display_name": m.display_name,
                        "status": m.status,
                        "risk_score": int(m.risk_score or 0),
                        "bonus_frozen": bool(m.bonus_frozen),
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in members
                ],
            })

        # 2. Shared IP hashes
        ip_rows = (
            await db.execute(
                select(User.signup_ip_hash, func.count(User.id).label("cnt"))
                .where(User.signup_ip_hash.is_not(None))
                .group_by(User.signup_ip_hash)
                .having(func.count(User.id) >= 2)
                .order_by(func.count(User.id).desc())
                .limit(20)
            )
        ).all()
        for ip_hash, cnt in ip_rows:
            members = (
                await db.scalars(
                    select(User).where(User.signup_ip_hash == ip_hash).order_by(User.created_at.asc())
                )
            ).all()
            clusters.append({
                "cluster_type": "ip",
                "signal_hash": str(ip_hash)[:12],
                "count": int(cnt),
                "members": [
                    {
                        "id": str(m.id),
                        "email": m.email,
                        "display_name": m.display_name,
                        "status": m.status,
                        "risk_score": int(m.risk_score or 0),
                        "bonus_frozen": bool(m.bonus_frozen),
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in members
                ],
            })

        return {"clusters": clusters}


@router.post("/users/clusters/suspend")
async def suspend_cluster_accounts(
    request: Request,
    payload: AdminClusterSuspendInput,
    admin: AdminIdentity = Depends(require_admin("users:suspend")),
):
    now = utcnow()
    affected = 0
    async with request.app.state.resources.sessions() as db, db.begin():
        for uid in payload.user_ids:
            u = await db.get(User, uid)
            if u is None:
                continue
            u.status = "deactivated"
            u.bonus_frozen = True
            u.abuse_notes = payload.reason[:490]
            u.updated_at = now
            await revoke_all(db, uid)
            await record_security_event(
                db, user_id=uid, event_type="cluster_suspended", risk_delta=20,
                details={"reason": payload.reason},
            )
            affected += 1
        await log_admin_action(
            db, admin, "users_cluster_suspend", "user_cluster", "batch",
            {"user_ids": [str(x) for x in payload.user_ids], "affected": affected, "reason": payload.reason},
            request,
        )
    return {"status": "suspended", "affected": affected}


@router.get("/users/{user_id}", response_model=ConsumerUserDetail)
async def get_user_detail(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        conv_count = (await db.scalar(select(func.count(Conversation.id)).where(Conversation.owner_id == user_id))) or 0
        msg_count = (await db.scalar(select(func.count(Message.id)).join(Conversation, Message.conversation_id == Conversation.id).where(Conversation.owner_id == user_id))) or 0
        gen_count = (await db.scalar(select(func.count(Generation.id)).where(Generation.owner_id == user_id))) or 0
        fav_count = (await db.scalar(select(func.count(MediaFavorite.id)).where(MediaFavorite.owner_id == user_id))) or 0
        unlock_count = (await db.scalar(select(func.count(MediaUnlock.id)).where(MediaUnlock.owner_id == user_id))) or 0
        now = utcnow()
        active_sessions = (
            await db.scalar(
                select(func.count(Session.id)).where(
                    Session.user_id == user_id,
                    Session.revoked_at.is_(None),
                    Session.expires_at > now,
                )
            )
        ) or 0

        sub = (await db.scalar(
            select(MembershipSubscription.plan_code)
            .where(MembershipSubscription.user_id == user_id, MembershipSubscription.status == "active")
        ))
        prefs = await db.get(UserPreferences, user_id)
        wallet = await db.get(CreditWallet, user_id)

        # Linked accounts sharing canonical_email, signup_device_hash, or signup_ip_hash
        link_filters = []
        if user.canonical_email:
            link_filters.append(User.canonical_email == user.canonical_email)
        if user.signup_device_hash:
            link_filters.append(User.signup_device_hash == user.signup_device_hash)
        if user.signup_ip_hash:
            link_filters.append(User.signup_ip_hash == user.signup_ip_hash)

        linked_accounts = []
        if link_filters:
            siblings = (
                await db.scalars(
                    select(User)
                    .where(User.id != user_id, or_(*link_filters))
                    .order_by(User.created_at.desc())
                    .limit(15)
                )
            ).all()
            for sib in siblings:
                reasons = []
                if user.canonical_email and sib.canonical_email == user.canonical_email:
                    reasons.append("canonical_email")
                if user.signup_device_hash and sib.signup_device_hash == user.signup_device_hash:
                    reasons.append("device")
                if user.signup_ip_hash and sib.signup_ip_hash == user.signup_ip_hash:
                    reasons.append("ip")
                linked_accounts.append({
                    "id": str(sib.id),
                    "email": sib.email,
                    "display_name": sib.display_name,
                    "status": sib.status,
                    "risk_score": int(sib.risk_score or 0),
                    "bonus_frozen": bool(sib.bonus_frozen),
                    "match_reasons": reasons,
                    "created_at": sib.created_at.isoformat(),
                })

        sec_events = (
            await db.scalars(
                select(UserSecurityEvent)
                .where(UserSecurityEvent.user_id == user_id)
                .order_by(UserSecurityEvent.created_at.desc())
                .limit(20)
            )
        ).all()

        ledger_rows = (
            await db.scalars(
                select(CreditLedger)
                .where(CreditLedger.user_id == user_id)
                .order_by(CreditLedger.created_at.desc())
                .limit(20)
            )
        ).all()

        return ConsumerUserDetail(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            status=user.status,
            email_verified_at=user.email_verified_at,
            membership_tier="Premium Plus" if sub == "premium_plus" else ("Premium" if sub == "premium" else "Free"),
            created_at=user.created_at,
            updated_at=user.updated_at,
            risk_score=int(getattr(user, "risk_score", 0) or 0),
            bonus_frozen=bool(getattr(user, "bonus_frozen", False)),
            credit_balance=int(wallet.balance) if wallet else 0,
            last_seen_at=getattr(user, "last_seen_at", None),
            conversation_count=conv_count,
            favorite_count=fav_count,
            unlocked_media_count=unlock_count,
            deletion_requested_at=user.deletion_requested_at,
            language_preference=prefs.language_preference if prefs else "auto",
            default_conversation_mode=prefs.default_conversation_mode if prefs else "auto",
            release_notifications=prefs.release_notifications if prefs else False,
            adult_intimacy_opt_in=prefs.adult_intimacy_opt_in if prefs else False,
            canonical_email=getattr(user, "canonical_email", None),
            signup_ip_hash=getattr(user, "signup_ip_hash", None)[:12] if getattr(user, "signup_ip_hash", None) else None,
            signup_device_hash=getattr(user, "signup_device_hash", None)[:12] if getattr(user, "signup_device_hash", None) else None,
            abuse_notes=getattr(user, "abuse_notes", None),
            message_count=int(msg_count),
            generation_count=int(gen_count),
            free_messages_used=int(wallet.free_messages_used) if wallet else 0,
            active_session_count=int(active_sessions),
            linked_accounts=linked_accounts,
            recent_security_events=[
                {
                    "id": str(ev.id),
                    "event_type": ev.event_type,
                    "risk_delta": ev.risk_delta,
                    "details": ev.details_json or {},
                    "created_at": ev.created_at.isoformat(),
                }
                for ev in sec_events
            ],
            recent_credit_ledger=[
                {
                    "id": str(tx.id),
                    "action_type": tx.action_type,
                    "source": tx.source,
                    "amount": tx.amount,
                    "resulting_balance": tx.resulting_balance,
                    "reason": tx.reason,
                    "created_at": tx.created_at.isoformat(),
                }
                for tx in ledger_rows
            ],
        )


@router.post("/users/{user_id}/freeze-bonus")
async def freeze_user_bonus(
    request: Request,
    user_id: UUID,
    payload: AdminUserActionInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        user.bonus_frozen = True
        user.abuse_notes = payload.reason[:490]
        user.updated_at = now
        await record_security_event(
            db, user_id=user_id, event_type="bonus_frozen", risk_delta=0, details={"reason": payload.reason},
        )
        await log_admin_action(
            db, admin, "user_freeze_bonus", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request,
        )
    return {"status": "bonus_frozen", "user_id": str(user_id)}


@router.post("/users/{user_id}/unfreeze-bonus")
async def unfreeze_user_bonus(
    request: Request,
    user_id: UUID,
    payload: AdminUserActionInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        user.bonus_frozen = False
        user.updated_at = now
        await record_security_event(
            db, user_id=user_id, event_type="bonus_unfrozen", risk_delta=0, details={"reason": payload.reason},
        )
        await log_admin_action(
            db, admin, "user_unfreeze_bonus", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request,
        )
    return {"status": "bonus_unfrozen", "user_id": str(user_id)}


@router.post("/users/{user_id}/revoke-sessions")
async def force_revoke_user_sessions(
    request: Request,
    user_id: UUID,
    payload: AdminUserActionInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        await revoke_all(db, user_id)
        await record_security_event(
            db, user_id=user_id, event_type="sessions_revoked_by_admin", risk_delta=0, details={"reason": payload.reason},
        )
        await log_admin_action(
            db, admin, "user_revoke_sessions", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request,
        )
    return {"status": "sessions_revoked", "user_id": str(user_id)}


@router.post("/users/{user_id}/adjust-credits")
async def adjust_user_credits(
    request: Request,
    user_id: UUID,
    payload: AdminAdjustCreditsInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    if payload.amount == 0:
        raise ApiError(422, "invalid_amount", "Adjustment amount cannot be zero.")
    from shanaya_api.credits.service import ensure_wallet
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        wallet = await ensure_wallet(db, user_id, lock=True)
        next_balance = max(0, wallet.balance + payload.amount)
        applied_delta = next_balance - wallet.balance
        wallet.balance = next_balance
        wallet.updated_at = now
        entry = CreditLedger(
            id=uuid4(),
            user_id=user_id,
            action_type="admin_adjustment",
            source="admin",
            amount=applied_delta,
            resulting_balance=next_balance,
            status="completed",
            idempotency_key=f"admin-adjust:{user_id}:{uuid4().hex}",
            related_type="admin_user",
            related_id=str(admin.admin_id),
            reason=payload.reason.strip(),
            created_at=now,
        )
        db.add(entry)
        await record_security_event(
            db, user_id=user_id, event_type="credits_adjusted", risk_delta=0,
            details={"amount": applied_delta, "reason": payload.reason},
        )
        await log_admin_action(
            db, admin, "user_adjust_credits", "user", str(user_id),
            {"amount": applied_delta, "resulting_balance": next_balance, "reason": payload.reason}, request,
        )
    return {"status": "adjusted", "user_id": str(user_id), "delta": applied_delta, "balance": next_balance}


@router.post("/users/{user_id}/suspend")
async def suspend_user(
    request: Request,
    user_id: UUID,
    payload: AdminUserActionInput,
    admin: AdminIdentity = Depends(require_admin("users:suspend")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        user.status = "deactivated"
        user.suspended_at = now
        user.suspended_reason = payload.reason
        user.updated_at = now
        await revoke_all(db, user.id)

        await log_admin_action(
            db, admin, "user_suspend", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request
        )
    return {"status": "suspended", "user_id": str(user_id)}


@router.post("/users/{user_id}/restore")
async def restore_user(
    request: Request,
    user_id: UUID,
    payload: AdminUserActionInput,
    admin: AdminIdentity = Depends(require_admin("users:restore")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        user.status = "active"
        user.suspended_at = None
        user.suspended_reason = None
        user.updated_at = now

        await log_admin_action(
            db, admin, "user_restore", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request
        )
    return {"status": "restored", "user_id": str(user_id)}


@router.get("/users/export")
async def export_users_csv(
    request: Request,
    search: str | None = None,
    status: str | None = None,
    verification_status: str | None = Query(default=None, pattern="^(all|verified|unverified)$"),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    import csv
    import io
    from fastapi.responses import Response

    async with request.app.state.resources.sessions() as db:
        q = select(User).order_by(User.created_at.desc()).limit(2000)
        if status and status != "all":
            q = q.where(User.status == status)
        if verification_status == "verified":
            q = q.where(User.email_verified_at.is_not(None))
        elif verification_status == "unverified":
            q = q.where(User.email_verified_at.is_(None))
        if search:
            s = f"%{search.strip().lower()}%"
            q = q.where(User.email_normalized.ilike(s) | User.display_name.ilike(s))
        rows = (await db.scalars(q)).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "email", "display_name", "status", "email_verified_at", "last_login_at", "created_at"])
    for u in rows:
        writer.writerow([
            str(u.id),
            u.email,
            u.display_name,
            u.status,
            u.email_verified_at.isoformat() if u.email_verified_at else "",
            u.last_login_at.isoformat() if getattr(u, "last_login_at", None) else "",
            u.created_at.isoformat(),
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=shanaya-users.csv"},
    )


@router.get("/users/{user_id}/auth-history")
async def get_user_auth_history(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    from shanaya_api.db.models import EmailDeliveryLog, OtpChallenge

    async with request.app.state.resources.sessions() as db:
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        otps = (
            await db.scalars(
                select(OtpChallenge)
                .where(OtpChallenge.email_normalized == user.email_normalized)
                .order_by(OtpChallenge.created_at.desc())
                .limit(25)
            )
        ).all()
        events = (
            await db.scalars(
                select(UserSecurityEvent)
                .where(UserSecurityEvent.user_id == user_id)
                .order_by(UserSecurityEvent.created_at.desc())
                .limit(25)
            )
        ).all()
        emails = (
            await db.scalars(
                select(EmailDeliveryLog)
                .where(EmailDeliveryLog.user_id == user_id)
                .order_by(EmailDeliveryLog.created_at.desc())
                .limit(25)
            )
        ).all()
        sessions = (
            await db.scalars(
                select(Session)
                .where(Session.user_id == user_id, Session.revoked_at.is_(None), Session.expires_at > utcnow())
                .order_by(Session.last_seen_at.desc())
            )
        ).all()
        return {
            "user": {
                "id": str(user.id),
                "email": user.email,
                "email_verified_at": user.email_verified_at.isoformat() if user.email_verified_at else None,
                "last_login_at": user.last_login_at.isoformat() if getattr(user, "last_login_at", None) else None,
                "last_failed_login_at": user.last_failed_login_at.isoformat() if getattr(user, "last_failed_login_at", None) else None,
                "password_changed_at": user.password_changed_at.isoformat() if getattr(user, "password_changed_at", None) else None,
                "suspended_at": user.suspended_at.isoformat() if getattr(user, "suspended_at", None) else None,
                "suspended_reason": getattr(user, "suspended_reason", None),
            },
            "otps": [
                {
                    "id": str(o.id),
                    "purpose": o.purpose,
                    "delivery_status": o.delivery_status,
                    "attempt_count": o.attempt_count,
                    "verified_at": o.verified_at.isoformat() if o.verified_at else None,
                    "created_at": o.created_at.isoformat(),
                }
                for o in otps
            ],
            "security_events": [
                {
                    "id": str(e.id),
                    "event_type": e.event_type,
                    "risk_delta": e.risk_delta,
                    "created_at": e.created_at.isoformat(),
                }
                for e in events
            ],
            "emails": [
                {
                    "id": str(m.id),
                    "email_type": m.email_type,
                    "status": m.status,
                    "subject": m.subject,
                    "created_at": m.created_at.isoformat(),
                }
                for m in emails
            ],
            "active_sessions": [
                {
                    "id": str(s.id),
                    "user_agent": s.user_agent,
                    "remember_me": s.remember_me,
                    "last_seen_at": s.last_seen_at.isoformat(),
                    "expires_at": s.expires_at.isoformat(),
                }
                for s in sessions
            ],
        }


@router.post("/users/{user_id}/send-verification")
async def admin_send_verification(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    from shanaya_api.auth.otp import create_otp_challenge
    from shanaya_api.email.service import queue_transactional_email

    s = request.app.state.settings
    expiry_minutes = max(1, int(s.otp_expiry_seconds // 60))
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        if user.email_verified_at is not None:
            return {"status": "already_verified", "message": "User email is already verified."}
        challenge, code = await create_otp_challenge(
            db,
            s,
            email=user.email,
            purpose="existing_verify",
            user_id=user.id,
            enforce_cooldown=False,
        )
        log, ok = await queue_transactional_email(
            db,
            s,
            recipient=user.email,
            template_key="existing_verify_otp",
            variables={
                "display_name": user.display_name,
                "otp_code": code,
                "expiry_minutes": str(expiry_minutes),
            },
            user_id=user.id,
            otp_challenge_id=challenge.id,
            expires_at=challenge.expires_at,
            dedupe_key=f"otp:{challenge.id}",
            deliver_immediately=True,
        )
        await log_admin_action(
            db, admin, "user_send_verification", "user", str(user_id),
            {"status": log.status, "ok": ok}, request,
        )
        return {"status": log.status, "ok": ok}


@router.post("/users", response_model=ConsumerUserSummary, status_code=201)
async def create_user(
    request: Request,
    payload: AdminUserCreateInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    normalized = normalize_email(payload.email)
    validated_password(payload.password, normalized)
    encoded = await hash_password(payload.password)
    display_name = payload.display_name.strip()
    if not display_name:
        raise ApiError(422, "invalid_display_name", "Display name cannot be blank.")
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        existing = await db.scalar(select(User).where(User.email_normalized == normalized))
        if existing:
            raise ApiError(409, "email_in_use", "A user with this email already exists.")
        user = User(
            email=str(payload.email),
            email_normalized=normalized,
            display_name=display_name,
            password_hash=encoded,
            status=payload.status,
            email_verified_at=now if payload.status == "active" else None,
            updated_at=now,
        )
        db.add(user)
        await db.flush()
        db.add(UserPreferences(user_id=user.id))
        db.add(MembershipSubscription(
            user_id=user.id,
            plan_code=payload.membership_tier,
            status="active",
            payment_status="not_required" if payload.membership_tier == "free" else "paid",
            current_period_start=now,
            current_period_end=now + timedelta(days=30),
            updated_at=now,
        ))
        await log_admin_action(
            db, admin, "user_create", "user", str(user.id),
            {"user_email": user.email, "membership_tier": payload.membership_tier, "status": payload.status}, request
        )
        return ConsumerUserSummary(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            status=user.status,
            email_verified_at=user.email_verified_at,
            membership_tier="Premium Plus" if payload.membership_tier == "premium_plus" else ("Premium" if payload.membership_tier == "premium" else "Free"),
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


@router.patch("/users/{user_id}", response_model=ConsumerUserSummary)
async def update_user(
    request: Request,
    user_id: UUID,
    payload: AdminUserUpdateInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        changes: dict[str, str] = {}
        if payload.email is not None:
            normalized = normalize_email(payload.email)
            if normalized != user.email_normalized:
                conflict = await db.scalar(select(User).where(User.email_normalized == normalized, User.id != user_id))
                if conflict:
                    raise ApiError(409, "email_in_use", "Another user already uses this email.")
                user.email = str(payload.email)
                user.email_normalized = normalized
                changes["email"] = user.email

        if payload.display_name is not None:
            clean_name = payload.display_name.strip()
            if not clean_name:
                raise ApiError(422, "invalid_display_name", "Display name cannot be blank.")
            user.display_name = clean_name
            changes["display_name"] = clean_name

        if payload.status is not None:
            user.status = payload.status
            if payload.status == "active" and user.email_verified_at is None:
                user.email_verified_at = now
            if payload.status == "deactivated":
                await revoke_all(db, user.id)
            changes["status"] = payload.status

        if payload.membership_tier is not None:
            sub = await db.scalar(select(MembershipSubscription).where(MembershipSubscription.user_id == user.id))
            if sub:
                sub.plan_code = payload.membership_tier
                sub.status = "active"
                sub.payment_status = "not_required" if payload.membership_tier == "free" else "paid"
                sub.updated_at = now
            else:
                db.add(MembershipSubscription(
                    user_id=user.id,
                    plan_code=payload.membership_tier,
                    status="active",
                    payment_status="not_required" if payload.membership_tier == "free" else "paid",
                    current_period_start=now,
                    current_period_end=now + timedelta(days=30),
                    updated_at=now,
                ))
            changes["membership_tier"] = payload.membership_tier

        if any(
            v is not None
            for v in (
                payload.language_preference,
                payload.default_conversation_mode,
                payload.release_notifications,
                payload.adult_intimacy_opt_in,
            )
        ):
            prefs = await db.get(UserPreferences, user.id)
            if prefs is None:
                prefs = UserPreferences(user_id=user.id)
                db.add(prefs)
            if payload.language_preference is not None:
                prefs.language_preference = payload.language_preference
                changes["language_preference"] = payload.language_preference
            if payload.default_conversation_mode is not None:
                prefs.default_conversation_mode = payload.default_conversation_mode
                changes["default_conversation_mode"] = payload.default_conversation_mode
            if payload.release_notifications is not None:
                prefs.release_notifications = payload.release_notifications
                changes["release_notifications"] = str(payload.release_notifications)
            if payload.adult_intimacy_opt_in is not None:
                prefs.adult_intimacy_opt_in = payload.adult_intimacy_opt_in
                if payload.adult_intimacy_opt_in and prefs.adult_intimacy_confirmed_at is None:
                    prefs.adult_intimacy_confirmed_at = now
                elif not payload.adult_intimacy_opt_in:
                    prefs.adult_intimacy_confirmed_at = None
                    if prefs.default_conversation_mode == "adult_intimacy":
                        prefs.default_conversation_mode = "auto"
                changes["adult_intimacy_opt_in"] = str(payload.adult_intimacy_opt_in)

        user.updated_at = now
        await log_admin_action(db, admin, "user_update", "user", str(user_id), changes, request)

        active_plan = await db.scalar(
            select(MembershipSubscription.plan_code)
            .where(MembershipSubscription.user_id == user.id, MembershipSubscription.status == "active")
        )
        return ConsumerUserSummary(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            status=user.status,
            email_verified_at=user.email_verified_at,
            membership_tier="Premium Plus" if active_plan == "premium_plus" else ("Premium" if active_plan == "premium" else "Free"),
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


@router.post("/users/{user_id}/activate")
async def activate_user(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        user.status = "active"
        if user.email_verified_at is None:
            user.email_verified_at = now
        user.updated_at = now
        await log_admin_action(db, admin, "user_activate", "user", str(user_id), {"user_email": user.email}, request)
    return {"status": "active", "user_id": str(user_id)}


@router.post("/users/{user_id}/reset-password")
async def admin_reset_user_password(
    request: Request,
    user_id: UUID,
    payload: AdminUserResetPasswordInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        validated_password(payload.new_password, user.email_normalized)
        user.password_hash = await hash_password(payload.new_password)
        user.credential_version += 1
        user.updated_at = now
        await revoke_all(db, user.id)
        await log_admin_action(
            db, admin, "user_password_reset", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request
        )
    return {"status": "password_reset", "user_id": str(user_id)}


@router.delete("/users/{user_id}")
async def delete_user(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:delete")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        user_email = user.email
        await revoke_all(db, user.id)
        await db.execute(delete(User).where(User.id == user_id))
        await log_admin_action(
            db, admin, "user_delete", "user", str(user_id),
            {"user_email": user_email}, request
        )
    return {"status": "deleted", "user_id": str(user_id)}
