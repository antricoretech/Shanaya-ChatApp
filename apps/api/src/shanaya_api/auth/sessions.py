"""PostgreSQL owns authentication state. No bearer credentials leave this module."""
import hmac
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import select, update

from shanaya_api.auth.security import random_token, token_digest
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import Session, User, utcnow
from shanaya_api.schemas.accounts import AuthOutput, SessionOutput, UserOutput


@dataclass
class Identity:
    session_id: UUID
    user_id: UUID | None
    csrf: str = field(repr=False)
    reauthenticated_at: datetime | None = None


def valid_session(session, settings):
    now = utcnow()
    return session is not None and session.revoked_at is None and session.expires_at > now and (
        session.kind == "preauth" or session.last_seen_at + timedelta(seconds=settings.session_idle_seconds) > now)


def require_origin(request: Request):
    settings = request.app.state.settings
    if request.headers.get("origin") not in {settings.public_origin, *settings.cors_origins}:
        raise ApiError(403, "origin_rejected", "Request origin is not allowed.")


async def current_identity(request: Request) -> Identity | None:
    settings = request.app.state.settings
    token = request.cookies.get(settings.cookie_name, "")
    if not 20 <= len(token) <= 128:
        return None
    async with request.app.state.resources.sessions() as db, db.begin():
        session = await db.scalar(select(Session).where(Session.token_digest == token_digest(token)))
        if not valid_session(session, settings):
            return None
        if session.user_id is not None:
            user = await db.get(User, session.user_id)
            if user is None or user.status != "active":
                return None
        # Activity extends idle expiry, never absolute expiry. Conditional update
        # avoids resurrecting sessions concurrently revoked by another request.
        if session.kind == "authenticated":
            await db.execute(update(Session).where(Session.id == session.id, Session.revoked_at.is_(None)).values(last_seen_at=utcnow()))
        return Identity(session.id, session.user_id, session.csrf_secret, session.reauthenticated_at)


async def csrf_guard(request: Request, identity=Depends(current_identity)):
    require_origin(request)
    supplied = request.headers.get("x-csrf-token", "")
    if identity is None or not hmac.compare_digest(identity.csrf, supplied):
        raise ApiError(403, "csrf_rejected", "Refresh the page and try again.")
    return identity


async def authenticated(identity=Depends(current_identity)):
    if identity is None or identity.user_id is None:
        raise ApiError(401, "authentication_required", "Please sign in again.")
    return identity


async def mutation(request: Request, identity=Depends(current_identity)):
    if identity is None or identity.user_id is None:
        raise ApiError(401, "authentication_required", "Please sign in again.")
    await csrf_guard(request, identity)
    return identity


async def lock_identity(db, identity, settings, *, recent=False):
    # Consistent lock order for message writes, credential changes and deletion.
    user = await db.scalar(select(User).where(User.id == identity.user_id).with_for_update())
    session = await db.scalar(select(Session).where(Session.id == identity.session_id).with_for_update())
    if user is None or user.status != "active" or not valid_session(session, settings):
        raise ApiError(401, "authentication_required", "Please sign in again.")
    if recent and (session.reauthenticated_at is None or session.reauthenticated_at + timedelta(seconds=settings.recent_auth_seconds) <= utcnow()):
        raise ApiError(403, "reauthentication_required", "Confirm your password before continuing.")
    return user, session


def user_output(user):
    return UserOutput(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        email_verified=user.email_verified_at is not None,
        status=user.status,
        created_at=user.created_at,
        last_login_at=getattr(user, "last_login_at", None),
        password_changed_at=getattr(user, "password_changed_at", None),
    )


def session_output(session, current_id):
    return SessionOutput(
        id=session.id,
        created_at=session.created_at,
        last_seen_at=session.last_seen_at,
        expires_at=session.expires_at,
        is_current=session.id == current_id,
        user_agent=getattr(session, "user_agent", None),
        remember_me=bool(getattr(session, "remember_me", False)),
    )


async def revoke_all(db, user_id):
    await db.execute(update(Session).where(Session.user_id == user_id, Session.revoked_at.is_(None)).values(revoked_at=utcnow()))


async def new_session(db, settings, response, *, user=None, old_id=None, remember_me: bool = False, user_agent: str | None = None, ip_hash: str | None = None):
    if old_id:
        await db.execute(update(Session).where(Session.id == old_id).values(revoked_at=utcnow()))
    raw = random_token()
    if user:
        lifetime = settings.remember_me_seconds if remember_me else settings.session_absolute_seconds
    else:
        lifetime = settings.preauth_seconds
    session = Session(
        token_digest=token_digest(raw),
        user_id=user.id if user else None,
        kind="authenticated" if user else "preauth",
        csrf_secret=random_token(),
        expires_at=utcnow() + timedelta(seconds=lifetime),
        reauthenticated_at=utcnow() if user else None,
        user_agent=user_agent[:255] if user_agent else None,
        ip_hash=ip_hash,
        remember_me=bool(remember_me and user is not None),
    )
    db.add(session)
    await db.flush()
    response.set_cookie(settings.cookie_name, raw, max_age=lifetime, httponly=True,
                        secure=settings.secure_cookies, samesite="lax", path="/")
    response.headers["Cache-Control"] = "no-store"
    if user:
        return AuthOutput(user=user_output(user), session=session_output(session, session.id), csrf_token=session.csrf_secret)
    return session.csrf_secret


def clear_cookie(response, settings):
    response.delete_cookie(settings.cookie_name, path="/", httponly=True, secure=settings.secure_cookies, samesite="lax")
    response.headers["Cache-Control"] = "no-store"
