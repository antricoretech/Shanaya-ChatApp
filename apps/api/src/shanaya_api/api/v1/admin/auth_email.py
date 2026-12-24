"""Admin Authentication Management and Email Management endpoints."""
from __future__ import annotations

import csv
import io
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select, update

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.auth.security import normalize_email
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    AppRuntimeSetting,
    EmailDeliveryLog,
    EmailTemplate,
    EmailTemplateVersion,
    OtpChallenge,
    PasswordResetAuthorization,
    PendingRegistration,
    Session,
    User,
    UserSecurityEvent,
    utcnow,
)
from shanaya_api.email.service import (
    get_daily_email_usage,
    get_smtp_health,
    queue_transactional_email,
    retry_delivery_log,
    test_smtp_authentication,
    test_smtp_connectivity,
)
from shanaya_api.email.templates import (
    DEFAULT_TEMPLATES,
    ensure_default_templates,
    render_template,
    restore_default_template,
    update_template,
)
from shanaya_api.runtime_settings import (
    SPECS_BY_KEY,
    apply_runtime_settings_to_app,
    encrypt_secret,
)

router = APIRouter()


class AdminAuthSettingsPatch(BaseModel):
    email_verification_required: bool | None = None
    otp_expiry_seconds: int | None = Field(default=None, ge=60, le=1800)
    otp_resend_cooldown_seconds: int | None = Field(default=None, ge=15, le=300)
    otp_max_attempts: int | None = Field(default=None, ge=3, le=10)
    otp_max_requests_per_hour: int | None = Field(default=None, ge=1, le=20)
    login_max_failures: int | None = Field(default=None, ge=3, le=30)
    remember_me_seconds: int | None = Field(default=None, ge=86400, le=7776000)
    send_welcome_email: bool | None = None
    existing_user_verify_reminder: bool | None = None
    email_daily_quota: int | None = Field(default=None, ge=0, le=1_000_000)
    email_quota_reserved_reset: int | None = Field(default=None, ge=0, le=10_000)


class AdminSendTestEmailInput(BaseModel):
    recipient: EmailStr


class AdminSmtpConfigPatch(BaseModel):
    host: str | None = Field(default=None, min_length=1, max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)
    encryption: str | None = Field(default=None, pattern="^(ssl|starttls|none)$")
    username: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=1, max_length=512)
    sender_email: EmailStr | None = None
    sender_name: str | None = Field(default=None, min_length=1, max_length=120)
    timeout_seconds: float | None = Field(default=None, gt=0, le=30)


class AdminTemplateUpdateInput(BaseModel):
    subject: str = Field(..., min_length=3, max_length=255)
    html_body: str = Field(..., min_length=10, max_length=100_000)
    text_body: str = Field(..., min_length=5, max_length=50_000)


class AdminTemplatePreviewInput(BaseModel):
    subject: str | None = None
    html_body: str | None = None
    text_body: str | None = None
    variables: dict[str, str] = Field(default_factory=dict)


def _date_window(range_name: str, start: str | None, end: str | None) -> tuple[datetime, datetime]:
    now = utcnow()
    if range_name == "today":
        return now.replace(hour=0, minute=0, second=0, microsecond=0), now
    if range_name == "7d":
        return now - timedelta(days=7), now
    if range_name == "custom" and start and end:
        try:
            s_dt = datetime.fromisoformat(start).replace(tzinfo=UTC) if "T" not in start else datetime.fromisoformat(start)
            e_dt = datetime.fromisoformat(end).replace(tzinfo=UTC) if "T" not in end else datetime.fromisoformat(end)
            if s_dt.tzinfo is None:
                s_dt = s_dt.replace(tzinfo=UTC)
            if e_dt.tzinfo is None:
                e_dt = e_dt.replace(tzinfo=UTC)
            return s_dt, e_dt
        except ValueError:
            pass
    return now - timedelta(days=30), now


@router.get("/authentication/overview")
async def authentication_overview(
    request: Request,
    range_name: str = Query(default="30d", alias="range", pattern="^(today|7d|30d|custom)$"),
    start: str | None = None,
    end: str | None = None,
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    since, until = _date_window(range_name, start, end)
    now = utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    async with request.app.state.resources.sessions() as db:
        total_users = int(await db.scalar(select(func.count(User.id))) or 0)
        verified_users = int(await db.scalar(select(func.count(User.id)).where(User.email_verified_at.is_not(None))) or 0)
        unverified_users = int(await db.scalar(select(func.count(User.id)).where(User.email_verified_at.is_(None))) or 0)
        suspended_users = int(await db.scalar(select(func.count(User.id)).where(User.status == "deactivated")) or 0)
        pending_regs = int(
            await db.scalar(
                select(func.count(PendingRegistration.id)).where(
                    PendingRegistration.completed_at.is_(None),
                    PendingRegistration.expires_at > now,
                )
            )
            or 0
        )
        new_regs_today = int(await db.scalar(select(func.count(User.id)).where(User.created_at >= today_start)) or 0)
        total_pending_window = int(
            await db.scalar(select(func.count(PendingRegistration.id)).where(PendingRegistration.created_at >= since, PendingRegistration.created_at <= until))
            or 0
        )
        completed_pending_window = int(
            await db.scalar(
                select(func.count(PendingRegistration.id)).where(
                    PendingRegistration.created_at >= since,
                    PendingRegistration.created_at <= until,
                    PendingRegistration.completed_at.is_not(None),
                )
            )
            or 0
        )
        completion_rate = round((completed_pending_window / total_pending_window) * 100.0, 1) if total_pending_window else 100.0

        otp_total = int(
            await db.scalar(select(func.count(OtpChallenge.id)).where(OtpChallenge.created_at >= since, OtpChallenge.created_at <= until))
            or 0
        )
        otp_verified = int(
            await db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.created_at >= since,
                    OtpChallenge.created_at <= until,
                    OtpChallenge.verified_at.is_not(None),
                )
            )
            or 0
        )
        otp_failed = int(
            await db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.created_at >= since,
                    OtpChallenge.created_at <= until,
                    OtpChallenge.delivery_status == "failed",
                )
            )
            or 0
        )
        otp_expired = int(
            await db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.created_at >= since,
                    OtpChallenge.created_at <= until,
                    OtpChallenge.verified_at.is_(None),
                    OtpChallenge.expires_at <= now,
                )
            )
            or 0
        )

        login_success = int(
            await db.scalar(
                select(func.count(UserSecurityEvent.id)).where(
                    UserSecurityEvent.created_at >= since,
                    UserSecurityEvent.created_at <= until,
                    UserSecurityEvent.event_type == "login_success",
                )
            )
            or 0
        )
        login_failed = int(
            await db.scalar(
                select(func.count(UserSecurityEvent.id)).where(
                    UserSecurityEvent.created_at >= since,
                    UserSecurityEvent.created_at <= until,
                    UserSecurityEvent.event_type == "login_failed",
                )
            )
            or 0
        )
        reset_requested = int(
            await db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.created_at >= since,
                    OtpChallenge.created_at <= until,
                    OtpChallenge.purpose == "password_reset",
                )
            )
            or 0
        )
        reset_completed = int(
            await db.scalar(
                select(func.count(UserSecurityEvent.id)).where(
                    UserSecurityEvent.created_at >= since,
                    UserSecurityEvent.created_at <= until,
                    UserSecurityEvent.event_type == "password_reset_completed",
                )
            )
            or 0
        )
        active_sessions = int(
            await db.scalar(
                select(func.count(Session.id)).where(
                    Session.kind == "authenticated",
                    Session.revoked_at.is_(None),
                    Session.expires_at > now,
                )
            )
            or 0
        )

        # Daily trend over last 7 days
        trend: list[dict[str, Any]] = []
        for offset in range(6, -1, -1):
            day = (now - timedelta(days=offset)).replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day + timedelta(days=1)
            regs = int(await db.scalar(select(func.count(User.id)).where(User.created_at >= day, User.created_at < day_end)) or 0)
            otps = int(await db.scalar(select(func.count(OtpChallenge.id)).where(OtpChallenge.created_at >= day, OtpChallenge.created_at < day_end)) or 0)
            logins = int(
                await db.scalar(
                    select(func.count(UserSecurityEvent.id)).where(
                        UserSecurityEvent.created_at >= day,
                        UserSecurityEvent.created_at < day_end,
                        UserSecurityEvent.event_type == "login_success",
                    )
                )
                or 0
            )
            trend.append({"date": day.strftime("%d %b"), "registrations": regs, "otps": otps, "logins": logins})

        return {
            "range": range_name,
            "metrics": {
                "total_users": total_users,
                "verified_users": verified_users,
                "unverified_users": unverified_users,
                "suspended_users": suspended_users,
                "pending_registrations": pending_regs,
                "new_registrations_today": new_regs_today,
                "registration_completion_rate": completion_rate,
                "otp_total": otp_total,
                "otp_verified": otp_verified,
                "otp_failed": otp_failed,
                "otp_expired": otp_expired,
                "login_success": login_success,
                "login_failed": login_failed,
                "reset_requested": reset_requested,
                "reset_completed": reset_completed,
                "active_sessions": active_sessions,
            },
            "funnel": [
                {"stage": "Started Registration", "count": total_pending_window},
                {"stage": "OTP Verified & Activated", "count": completed_pending_window},
            ],
            "trend": trend,
        }


@router.get("/authentication/otp-activity")
async def otp_activity(
    request: Request,
    purpose: str | None = None,
    delivery_status: str | None = None,
    email: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        q = select(OtpChallenge).order_by(OtpChallenge.created_at.desc())
        if purpose:
            q = q.where(OtpChallenge.purpose == purpose)
        if delivery_status:
            q = q.where(OtpChallenge.delivery_status == delivery_status)
        if email:
            q = q.where(OtpChallenge.email_normalized.ilike(f"%{email.strip().lower()}%"))
        rows = (await db.scalars(q.limit(limit).offset(offset))).all()
        return [
            {
                "id": str(r.id),
                "email": r.email,
                "purpose": r.purpose,
                "delivery_status": r.delivery_status,
                "failure_reason": r.failure_reason,
                "attempt_count": r.attempt_count,
                "max_attempts": r.max_attempts,
                "resend_count": r.resend_count,
                "verified_at": r.verified_at.isoformat() if r.verified_at else None,
                "consumed_at": r.consumed_at.isoformat() if r.consumed_at else None,
                "revoked_at": r.revoked_at.isoformat() if r.revoked_at else None,
                "expires_at": r.expires_at.isoformat(),
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]


@router.get("/authentication/login-activity")
async def login_activity(
    request: Request,
    status: str | None = Query(default=None, pattern="^(success|failed|blocked)$"),
    email: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    event_map = {"success": "login_success", "failed": "login_failed", "blocked": "login_blocked_suspended"}
    async with request.app.state.resources.sessions() as db:
        q = (
            select(UserSecurityEvent, User.email, User.display_name)
            .join(User, User.id == UserSecurityEvent.user_id)
            .where(UserSecurityEvent.event_type.in_(("login_success", "login_failed", "login_blocked_suspended")))
            .order_by(UserSecurityEvent.created_at.desc())
        )
        if status:
            q = q.where(UserSecurityEvent.event_type == event_map[status])
        if email:
            q = q.where(User.email_normalized.ilike(f"%{email.strip().lower()}%"))
        rows = (await db.execute(q.limit(limit).offset(offset))).all()
        return [
            {
                "id": str(ev.id),
                "user_id": str(ev.user_id),
                "email": u_email,
                "display_name": u_name,
                "event_type": ev.event_type,
                "ip_hash": ev.ip_hash,
                "details": ev.details_json,
                "created_at": ev.created_at.isoformat(),
            }
            for ev, u_email, u_name in rows
        ]


@router.get("/authentication/password-resets")
async def password_reset_activity(
    request: Request,
    email: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        q = (
            select(OtpChallenge)
            .where(OtpChallenge.purpose == "password_reset")
            .order_by(OtpChallenge.created_at.desc())
        )
        if email:
            q = q.where(OtpChallenge.email_normalized.ilike(f"%{email.strip().lower()}%"))
        challenges = (await db.scalars(q.limit(limit).offset(offset))).all()
        out = []
        for ch in challenges:
            authz = await db.scalar(
                select(PasswordResetAuthorization).where(PasswordResetAuthorization.otp_challenge_id == ch.id).limit(1)
            )
            out.append(
                {
                    "id": str(ch.id),
                    "email": ch.email,
                    "delivery_status": ch.delivery_status,
                    "attempt_count": ch.attempt_count,
                    "otp_verified_at": ch.verified_at.isoformat() if ch.verified_at else None,
                    "reset_completed_at": authz.consumed_at.isoformat() if authz and authz.consumed_at else None,
                    "expires_at": ch.expires_at.isoformat(),
                    "created_at": ch.created_at.isoformat(),
                }
            )
        return out


@router.get("/authentication/security-events")
async def security_events(
    request: Request,
    event_type: str | None = None,
    email: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        q = (
            select(UserSecurityEvent, User.email)
            .join(User, User.id == UserSecurityEvent.user_id)
            .order_by(UserSecurityEvent.created_at.desc())
        )
        if event_type:
            q = q.where(UserSecurityEvent.event_type == event_type)
        if email:
            q = q.where(User.email_normalized.ilike(f"%{email.strip().lower()}%"))
        rows = (await db.execute(q.limit(limit).offset(offset))).all()
        return [
            {
                "id": str(ev.id),
                "user_id": str(ev.user_id),
                "email": u_email,
                "event_type": ev.event_type,
                "risk_delta": ev.risk_delta,
                "ip_hash": ev.ip_hash,
                "details": ev.details_json,
                "created_at": ev.created_at.isoformat(),
            }
            for ev, u_email in rows
        ]


@router.get("/authentication/sessions")
async def list_active_sessions(
    request: Request,
    email: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        q = (
            select(Session, User.email, User.display_name)
            .join(User, User.id == Session.user_id)
            .where(Session.kind == "authenticated", Session.revoked_at.is_(None), Session.expires_at > now)
            .order_by(Session.last_seen_at.desc())
        )
        if email:
            q = q.where(User.email_normalized.ilike(f"%{email.strip().lower()}%"))
        rows = (await db.execute(q.limit(limit).offset(offset))).all()
        return [
            {
                "id": str(sess.id),
                "user_id": str(sess.user_id),
                "email": u_email,
                "display_name": u_name,
                "user_agent": sess.user_agent,
                "remember_me": sess.remember_me,
                "created_at": sess.created_at.isoformat(),
                "last_seen_at": sess.last_seen_at.isoformat(),
                "expires_at": sess.expires_at.isoformat(),
            }
            for sess, u_email, u_name in rows
        ]


@router.post("/authentication/sessions/{session_id}/revoke")
async def admin_revoke_session(
    request: Request,
    session_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:suspend")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        sess = await db.get(Session, session_id)
        if not sess:
            raise ApiError(404, "not_found", "Session not found.")
        sess.revoked_at = utcnow()
        await log_admin_action(
            db, admin, "session_revoke", "session", str(session_id),
            {"user_id": str(sess.user_id)}, request,
        )
    return {"status": "revoked", "session_id": str(session_id)}


@router.get("/authentication/settings")
async def get_auth_settings(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    s = request.app.state.settings
    return {
        "email_verification_required": s.email_verification_required,
        "otp_length": s.otp_length,
        "otp_expiry_seconds": s.otp_expiry_seconds,
        "otp_resend_cooldown_seconds": s.otp_resend_cooldown_seconds,
        "otp_max_attempts": s.otp_max_attempts,
        "otp_max_requests_per_hour": s.otp_max_requests_per_hour,
        "login_max_failures": s.login_max_failures,
        "remember_me_seconds": s.remember_me_seconds,
        "send_welcome_email": s.send_welcome_email,
        "existing_user_verify_reminder": s.existing_user_verify_reminder,
        "email_daily_quota": s.email_daily_quota,
        "email_quota_reserved_reset": s.email_quota_reserved_reset,
    }


@router.patch("/authentication/settings")
async def patch_auth_settings(
    request: Request,
    body: AdminAuthSettingsPatch,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    updates = body.model_dump(exclude_none=True)
    if not updates:
        raise ApiError(422, "empty_update", "No settings provided.")
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        for key, val in updates.items():
            spec = SPECS_BY_KEY.get(key)
            category = spec.category if spec else "auth"
            row = await db.get(AppRuntimeSetting, key)
            if row:
                row.value_json = {"value": val}
                row.encrypted_value = None
                row.is_secret = False
                row.updated_at = now
                row.updated_by_admin_id = admin.admin_id
            else:
                db.add(
                    AppRuntimeSetting(
                        key=key,
                        category=category,
                        value_json={"value": val},
                        is_secret=False,
                        updated_at=now,
                        updated_by_admin_id=admin.admin_id,
                    )
                )
        await log_admin_action(db, admin, "auth_settings_update", "settings", "auth_email", updates, request)
        await apply_runtime_settings_to_app(request.app, db)
    return await get_auth_settings(request, admin)


@router.get("/email/overview")
async def email_overview(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    s = request.app.state.settings
    async with request.app.state.resources.sessions() as db:
        health = await get_smtp_health(db, s)
        since_24h = utcnow() - timedelta(hours=24)
        type_rows = (
            await db.execute(
                select(EmailDeliveryLog.email_type, EmailDeliveryLog.status, func.count(EmailDeliveryLog.id))
                .where(EmailDeliveryLog.created_at >= since_24h)
                .group_by(EmailDeliveryLog.email_type, EmailDeliveryLog.status)
            )
        ).all()
        breakdown: dict[str, dict[str, int]] = {}
        for etype, status, cnt in type_rows:
            bucket = breakdown.setdefault(etype, {"accepted": 0, "failed": 0, "queued": 0, "rate_limited": 0, "expired": 0})
            bucket[status] = int(cnt)
        return {"health": health, "breakdown_24h": breakdown}


@router.get("/email/logs")
async def list_email_logs(
    request: Request,
    status: str | None = None,
    email_type: str | None = None,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    async with request.app.state.resources.sessions() as db:
        q = select(EmailDeliveryLog).order_by(EmailDeliveryLog.created_at.desc())
        if status:
            q = q.where(EmailDeliveryLog.status == status)
        if email_type:
            q = q.where(EmailDeliveryLog.email_type == email_type)
        if search:
            s = f"%{search.strip().lower()}%"
            q = q.where(EmailDeliveryLog.recipient_email.ilike(s) | EmailDeliveryLog.subject.ilike(s))
        rows = (await db.scalars(q.limit(limit).offset(offset))).all()
        return [
            {
                "id": str(r.id),
                "email_type": r.email_type,
                "recipient_email": r.recipient_email,
                "subject": r.subject,
                "status": r.status,
                "failure_category": r.failure_category,
                "failure_reason": r.failure_reason,
                "provider_message_id": r.provider_message_id,
                "retry_count": r.retry_count,
                "smtp_accepted_at": r.smtp_accepted_at.isoformat() if r.smtp_accepted_at else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]


@router.get("/email/logs/export")
async def export_email_logs_csv(
    request: Request,
    status: str | None = None,
    email_type: str | None = None,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    async with request.app.state.resources.sessions() as db:
        q = select(EmailDeliveryLog).order_by(EmailDeliveryLog.created_at.desc()).limit(1000)
        if status:
            q = q.where(EmailDeliveryLog.status == status)
        if email_type:
            q = q.where(EmailDeliveryLog.email_type == email_type)
        rows = (await db.scalars(q)).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "email_type", "recipient_email", "subject", "status", "retry_count", "failure_category", "failure_reason"])
    for r in rows:
        writer.writerow([
            str(r.id),
            r.created_at.isoformat(),
            r.email_type,
            r.recipient_email,
            r.subject,
            r.status,
            r.retry_count,
            r.failure_category or "",
            r.failure_reason or "",
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=shanaya-email-logs.csv"},
    )


@router.post("/email/logs/{log_id}/retry")
async def admin_retry_email_log(
    request: Request,
    log_id: UUID,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        log = await db.get(EmailDeliveryLog, log_id)
        if not log:
            raise ApiError(404, "not_found", "Email delivery log not found.")
        res = await retry_delivery_log(db, request.app.state.settings, log)
        await log_admin_action(
            db, admin, "email_retry", "email_delivery_log", str(log_id),
            {"ok": res.ok, "failure_category": res.failure_category}, request,
        )
        return {"ok": res.ok, "status": log.status, "failure_reason": res.failure_reason}


@router.get("/email/smtp-config")
async def get_smtp_config(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    s = request.app.state.settings
    async with request.app.state.resources.sessions() as db:
        usage = await get_daily_email_usage(db, s)
    return {
        "host": s.smtp_host,
        "port": s.smtp_port,
        "encryption": s.smtp_encryption,
        "username": s.smtp_username,
        "sender_email": s.smtp_sender,
        "sender_name": s.smtp_from_name,
        "timeout_seconds": s.smtp_timeout,
        "password_configured": bool(s.smtp_password and s.smtp_password.get_secret_value()),
        "usage": usage,
    }


@router.patch("/email/smtp-config")
async def update_smtp_config(
    request: Request,
    body: AdminSmtpConfigPatch,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    now = utcnow()
    base_settings = request.app.state.settings
    key_map = {
        "host": "smtp_host",
        "port": "smtp_port",
        "encryption": "smtp_encryption",
        "username": "smtp_username",
        "sender_email": "smtp_sender",
        "sender_name": "smtp_from_name",
        "timeout_seconds": "smtp_timeout",
    }
    payload = body.model_dump(exclude_none=True)
    if not payload:
        raise ApiError(422, "empty_update", "No SMTP fields provided.")

    audit_fields = [k for k in payload.keys() if k != "password"] + (["password"] if "password" in payload else [])
    async with request.app.state.resources.sessions() as db, db.begin():
        for field_name, val in payload.items():
            if field_name == "password":
                enc = encrypt_secret(base_settings, str(val))
                row = await db.get(AppRuntimeSetting, "smtp_password")
                if row:
                    row.value_json = {}
                    row.encrypted_value = enc
                    row.is_secret = True
                    row.updated_at = now
                    row.updated_by_admin_id = admin.admin_id
                else:
                    db.add(
                        AppRuntimeSetting(
                            key="smtp_password",
                            category="email",
                            value_json={},
                            encrypted_value=enc,
                            is_secret=True,
                            updated_at=now,
                            updated_by_admin_id=admin.admin_id,
                        )
                    )
                continue

            setting_key = key_map[field_name]
            row = await db.get(AppRuntimeSetting, setting_key)
            if row:
                row.value_json = {"value": val}
                row.encrypted_value = None
                row.is_secret = False
                row.updated_at = now
                row.updated_by_admin_id = admin.admin_id
            else:
                db.add(
                    AppRuntimeSetting(
                        key=setting_key,
                        category="email",
                        value_json={"value": val},
                        is_secret=False,
                        updated_at=now,
                        updated_by_admin_id=admin.admin_id,
                    )
                )

        if "encryption" in payload:
            stls_val = payload["encryption"] == "starttls"
            stls_row = await db.get(AppRuntimeSetting, "smtp_start_tls")
            if stls_row:
                stls_row.value_json = {"value": stls_val}
                stls_row.encrypted_value = None
                stls_row.is_secret = False
                stls_row.updated_at = now
                stls_row.updated_by_admin_id = admin.admin_id
            else:
                db.add(
                    AppRuntimeSetting(
                        key="smtp_start_tls",
                        category="email",
                        value_json={"value": stls_val},
                        is_secret=False,
                        updated_at=now,
                        updated_by_admin_id=admin.admin_id,
                    )
                )

        await log_admin_action(
            db, admin, "smtp_config_update", "settings", "smtp",
            {"updated_fields": audit_fields}, request,
        )
        await apply_runtime_settings_to_app(request.app, db)

    return await get_smtp_config(request, admin)


@router.post("/email/smtp/test-connection")
async def admin_test_smtp_connection(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    return await test_smtp_connectivity(request.app.state.settings)


@router.post("/email/smtp/test-auth")
async def admin_test_smtp_auth(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    return await test_smtp_authentication(request.app.state.settings)


@router.post("/email/smtp/send-test")
async def admin_send_smtp_test(
    request: Request,
    body: AdminSendTestEmailInput,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    s = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        log, ok = await queue_transactional_email(
            db,
            s,
            recipient=str(body.recipient),
            template_key="security_alert",
            variables={
                "display_name": "Admin Verification",
                "event_title": "SMTP Diagnostic Test",
                "event_detail": f"SMTP test dispatched successfully via {s.smtp_host}:{s.smtp_port} ({s.smtp_encryption}).",
                "alert_title": "SMTP Diagnostic Test",
                "alert_message": f"SMTP test dispatched successfully via {s.smtp_host}:{s.smtp_port} ({s.smtp_encryption}).",
            },
            deliver_immediately=True,
        )
        await log_admin_action(
            db, admin, "smtp_send_test", "email", str(body.recipient),
            {"status": log.status, "ok": ok}, request,
        )
        return {
            "ok": log.status == "accepted",
            "status": log.status,
            "message_id": log.provider_message_id,
            "failure_reason": log.failure_reason,
        }


@router.get("/email/templates")
async def list_email_templates(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        await ensure_default_templates(db)
        rows = (await db.scalars(select(EmailTemplate).order_by(EmailTemplate.template_key))).all()
        return [
            {
                "template_key": r.template_key,
                "name": r.name,
                "subject": r.subject,
                "html_body": r.html_body,
                "text_body": r.text_body,
                "required_placeholders": r.required_placeholders,
                "is_active": r.is_active,
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ]


@router.put("/email/templates/{template_key}")
async def edit_email_template(
    request: Request,
    template_key: str,
    body: AdminTemplateUpdateInput,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    if template_key not in DEFAULT_TEMPLATES:
        raise ApiError(404, "not_found", "Email template not found.")
    async with request.app.state.resources.sessions() as db, db.begin():
        try:
            tpl = await update_template(
                db,
                template_key,
                subject=body.subject,
                html_body=body.html_body,
                text_body=body.text_body,
                admin_id=admin.admin_id,
            )
        except ValueError as exc:
            raise ApiError(422, "invalid_template", str(exc)) from exc
        await log_admin_action(db, admin, "email_template_update", "email_template", template_key, {"subject": tpl.subject}, request)
        return {
            "template_key": tpl.template_key,
            "name": tpl.name,
            "subject": tpl.subject,
            "html_body": tpl.html_body,
            "text_body": tpl.text_body,
            "required_placeholders": tpl.required_placeholders,
            "updated_at": tpl.updated_at.isoformat(),
        }


@router.post("/email/templates/{template_key}/restore")
async def restore_email_template(
    request: Request,
    template_key: str,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    if template_key not in DEFAULT_TEMPLATES:
        raise ApiError(404, "not_found", "Email template not found.")
    async with request.app.state.resources.sessions() as db, db.begin():
        tpl = await restore_default_template(db, template_key, admin_id=admin.admin_id)
        await log_admin_action(db, admin, "email_template_restore", "email_template", template_key, {}, request)
        return {
            "template_key": tpl.template_key,
            "subject": tpl.subject,
            "html_body": tpl.html_body,
            "text_body": tpl.text_body,
        }


@router.get("/email/templates/{template_key}/versions")
async def list_template_versions(
    request: Request,
    template_key: str,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    async with request.app.state.resources.sessions() as db:
        rows = (
            await db.scalars(
                select(EmailTemplateVersion)
                .where(EmailTemplateVersion.template_key == template_key)
                .order_by(EmailTemplateVersion.version.desc())
                .limit(20)
            )
        ).all()
        return [
            {
                "id": str(r.id),
                "version_number": r.version,
                "subject": r.subject,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]


@router.post("/email/templates/{template_key}/preview")
async def preview_email_template(
    request: Request,
    template_key: str,
    body: AdminTemplatePreviewInput,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    if template_key not in DEFAULT_TEMPLATES:
        raise ApiError(404, "not_found", "Email template not found.")
    sample_vars = {
        "display_name": "Aarav",
        "otp_code": "482910",
        "expiry_minutes": "5",
        "changed_at": utcnow().strftime("%d %b %Y, %H:%M UTC"),
        "new_email": "aarav.new@example.com",
        "event_title": "Security Notice",
        "event_detail": "This is a sample security notification preview.",
        "alert_title": "Security Notice",
        "alert_message": "This is a sample security notification preview.",
        **body.variables,
    }
    async with request.app.state.resources.sessions() as db:
        subject, html_body, text_body = await render_template(
            db,
            template_key,
            sample_vars,
            website_url=request.app.state.settings.public_origin,
        )
        return {"subject": subject, "html_body": html_body, "text_body": text_body}


@router.post("/email/templates/{template_key}/send-test")
async def send_test_email_template(
    request: Request,
    template_key: str,
    body: AdminSendTestEmailInput,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    if template_key not in DEFAULT_TEMPLATES:
        raise ApiError(404, "not_found", "Email template not found.")
    sample_vars = {
        "display_name": "Test User",
        "otp_code": "482910",
        "expiry_minutes": "5",
        "changed_at": utcnow().strftime("%d %b %Y, %H:%M UTC"),
        "new_email": str(body.recipient),
        "event_title": "Template Test Email",
        "event_detail": "This test email was sent from the Shanaya Admin Email Templates manager.",
        "alert_title": "Template Test Email",
        "alert_message": "This test email was sent from the Shanaya Admin Email Templates manager.",
    }
    async with request.app.state.resources.sessions() as db, db.begin():
        log, _ = await queue_transactional_email(
            db,
            request.app.state.settings,
            recipient=str(body.recipient),
            template_key=template_key,
            variables=sample_vars,
            deliver_immediately=True,
        )
        return {"ok": log.status == "accepted", "status": log.status, "failure_reason": log.failure_reason}
