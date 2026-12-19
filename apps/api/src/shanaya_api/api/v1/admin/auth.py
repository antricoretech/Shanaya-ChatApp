"""Admin authentication and MFA endpoints."""
from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select, update

from shanaya_api.auth.admin_security import (
    ADMIN_COOKIE_NAME,
    ADMIN_SESSION_TTL,
    AdminIdentity,
    check_localhost_only,
    hash_recovery_code,
    log_admin_action,
    random_token,
    require_admin,
    token_digest,
    verify_password,
    verify_totp_code,
)
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AdminSession, AdminUser, utcnow
from shanaya_api.schemas.admin import (
    AdminLoginChallengeOutput,
    AdminLoginInput,
    AdminMfaVerifyInput,
    AdminSessionOutput,
    AdminUserOutput,
)

router = APIRouter()

# Fallback challenge cache for environments without Redis (pruned on write/read)
_login_challenges: dict[str, dict[str, Any]] = {}
_CHALLENGE_TTL_SECONDS = 300


async def _store_challenge(request: Request, token: str, admin_id: Any, now: Any) -> None:
    redis = getattr(getattr(request.app.state, "resources", None), "redis", None)
    if redis is not None:
        await redis.set(f"admin:login_challenge:{token}", str(admin_id), ex=_CHALLENGE_TTL_SECONDS)
        return
    expired = [k for k, v in _login_challenges.items() if v["expires_at"] < now]
    for k in expired:
        _login_challenges.pop(k, None)
    if len(_login_challenges) >= 1000:
        _login_challenges.clear()
    _login_challenges[token] = {"admin_id": admin_id, "expires_at": now + timedelta(seconds=_CHALLENGE_TTL_SECONDS)}


async def _load_challenge(request: Request, token: str, now: Any) -> Any | None:
    redis = getattr(getattr(request.app.state, "resources", None), "redis", None)
    if redis is not None:
        raw = await redis.get(f"admin:login_challenge:{token}")
        if not raw:
            return None
        from uuid import UUID
        return UUID(raw.decode() if isinstance(raw, bytes) else str(raw))
    challenge = _login_challenges.get(token)
    if not challenge or challenge["expires_at"] < now:
        _login_challenges.pop(token, None)
        return None
    return challenge["admin_id"]


async def _consume_challenge(request: Request, token: str) -> None:
    redis = getattr(getattr(request.app.state, "resources", None), "redis", None)
    if redis is not None:
        await redis.delete(f"admin:login_challenge:{token}")
    else:
        _login_challenges.pop(token, None)


async def _record_challenge_failure(request: Request, token: str) -> int:
    """Track failed MFA attempts per challenge token and revoke after 5 failures."""
    redis = getattr(getattr(request.app.state, "resources", None), "redis", None)
    if redis is not None:
        key = f"admin:mfa_fail:{token}"
        attempts = int(await redis.incr(key))
        await redis.expire(key, _CHALLENGE_TTL_SECONDS)
        if attempts >= 5:
            await redis.delete(f"admin:login_challenge:{token}")
            await redis.delete(key)
        return attempts
    entry = _login_challenges.get(token)
    if not entry:
        return 5
    attempts = int(entry.get("failures", 0)) + 1
    entry["failures"] = attempts
    if attempts >= 5:
        _login_challenges.pop(token, None)
    return attempts


@router.post("/auth/login", response_model=AdminLoginChallengeOutput)
async def admin_login(request: Request, payload: AdminLoginInput):
    check_localhost_only(request)
    now = utcnow()
    normalized = payload.email.strip().lower()

    async with request.app.state.resources.sessions() as db, db.begin():
        stmt = select(AdminUser).where(AdminUser.email_normalized == normalized)
        admin = (await db.execute(stmt)).scalar_one_or_none()

        if not admin:
            await verify_password(payload.password, None)
            raise ApiError(401, "invalid_credentials", "Invalid administrator credentials.")

        if admin.locked_until and admin.locked_until > now:
            remaining = int((admin.locked_until - now).total_seconds())
            raise ApiError(429, "account_locked", f"Account temporarily locked. Retry in {remaining} seconds.")

        if admin.status == "suspended":
            raise ApiError(403, "admin_suspended", "Administrator account has been suspended.")
        if admin.status != "active":
            raise ApiError(403, "admin_inactive", "Administrator account is inactive.")

        valid = await verify_password(payload.password, admin.password_hash)
        if not valid:
            admin.failed_login_attempts += 1
            if admin.failed_login_attempts >= 5:
                admin.locked_until = now + timedelta(minutes=15)
                await log_admin_action(
                    db, None, "login_lockout", "admin_user", str(admin.id),
                    {"email": normalized, "reason": "max_failed_attempts"}, request
                )
            else:
                await log_admin_action(
                    db, None, "login_failed", "admin_user", str(admin.id),
                    {"email": normalized, "attempts": admin.failed_login_attempts}, request
                )
            raise ApiError(401, "invalid_credentials", "Invalid administrator credentials.")

        admin.failed_login_attempts = 0
        admin.locked_until = None

        challenge_token = random_token()
        await _store_challenge(request, challenge_token, admin.id, now)

        return AdminLoginChallengeOutput(
            challenge_token=challenge_token,
            mfa_required=bool(admin.mfa_enabled),
            email=admin.email,
        )


@router.post("/auth/mfa/verify", response_model=AdminSessionOutput)
async def admin_mfa_verify(request: Request, response: Response, payload: AdminMfaVerifyInput):
    check_localhost_only(request)
    now = utcnow()
    admin_id = await _load_challenge(request, payload.challenge_token, now)

    if not admin_id:
        raise ApiError(401, "challenge_expired", "Login challenge expired. Start over.")

    async with request.app.state.resources.sessions() as db, db.begin():
        stmt = select(AdminUser).where(AdminUser.id == admin_id)
        admin = (await db.execute(stmt)).scalar_one_or_none()

        if not admin or admin.status != "active":
            raise ApiError(403, "admin_inactive", "Administrator is inactive.")

        if admin.mfa_enabled and admin.mfa_secret:
            code = payload.code.strip()
            totp_valid = verify_totp_code(admin.mfa_secret, code)
            recovery_valid = False

            if not totp_valid:
                hashed_code = hash_recovery_code(code)
                active_codes = admin.mfa_recovery_codes or []
                if hashed_code in active_codes:
                    recovery_valid = True
                    active_codes.remove(hashed_code)
                    admin.mfa_recovery_codes = list(active_codes)
                    await log_admin_action(
                        db, None, "recovery_code_used", "admin_user", str(admin.id),
                        {"email": admin.email}, request
                    )

            if not totp_valid and not recovery_valid:
                attempts = await _record_challenge_failure(request, payload.challenge_token)
                if attempts >= 5:
                    raise ApiError(429, "mfa_attempts_exceeded", "Too many invalid MFA attempts. Please sign in again.")
                raise ApiError(401, "invalid_mfa_code", "Invalid authenticator or recovery code.")

        await _consume_challenge(request, payload.challenge_token)
        session_token = random_token()
        token_hash = token_digest(session_token)
        csrf = random_token()

        admin_sess = AdminSession(
            id=uuid4(),
            admin_user_id=admin.id,
            session_token_hash=token_hash,
            role=admin.role,
            csrf_token=csrf,
            created_at=now,
            last_seen_at=now,
            expires_at=now + ADMIN_SESSION_TTL,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent")[:255] if request.headers.get("user-agent") else None,
        )
        db.add(admin_sess)
        admin.last_login_at = now

        ident = AdminIdentity(
            admin_id=admin.id,
            email=admin.email,
            display_name=admin.display_name,
            role=admin.role,
            csrf_token=csrf,
            session_id=admin_sess.id,
        )
        await log_admin_action(db, ident, "login_success", "admin_session", str(admin_sess.id), {"role": admin.role}, request)

        response.set_cookie(
            key=ADMIN_COOKIE_NAME,
            value=session_token,
            max_age=int(ADMIN_SESSION_TTL.total_seconds()),
            httponly=True,
            samesite="lax",
            secure=request.app.state.settings.environment == "production",
            path="/",
        )

        return AdminSessionOutput(
            admin=AdminUserOutput(
                id=admin.id,
                email=admin.email,
                display_name=admin.display_name,
                role=admin.role,
                status=admin.status,
                mfa_enabled=admin.mfa_enabled,
                last_login_at=admin.last_login_at,
                created_at=admin.created_at,
            ),
            csrf_token=csrf,
        )


@router.post("/auth/logout")
async def admin_logout(request: Request, response: Response, admin: AdminIdentity = Depends(require_admin("dashboard:read"))):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        await db.execute(
            update(AdminSession)
            .where(AdminSession.id == admin.session_id)
            .values(revoked_at=now)
        )
        await log_admin_action(db, admin, "logout", "admin_session", str(admin.session_id), None, request)

    response.delete_cookie(ADMIN_COOKIE_NAME, path="/")
    return {"status": "logged_out"}


@router.get("/auth/me", response_model=AdminSessionOutput)
async def admin_me(admin: AdminIdentity = Depends(require_admin("dashboard:read"))):
    return AdminSessionOutput(
        admin=AdminUserOutput(
            id=admin.admin_id,
            email=admin.email,
            display_name=admin.display_name,
            role=admin.role,
            status="active",
            mfa_enabled=True,
            last_login_at=utcnow(),
            created_at=utcnow(),
        ),
        csrf_token=admin.csrf_token,
    )
