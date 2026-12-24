"""Administrative security, authentication, MFA, and RBAC enforcement for Shanaya Admin V1."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from fastapi import Request
from sqlalchemy import select, update

from shanaya_api.auth.security import hash_password, normalize_email, random_token, token_digest, verify_password
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AdminAuditLog, AdminSession, AdminUser, utcnow

ADMIN_COOKIE_NAME = "shanaya_admin_session"
ADMIN_CSRF_HEADER = "x-admin-csrf-token"
ADMIN_SESSION_TTL = timedelta(hours=8)
ADMIN_SESSION_IDLE = timedelta(minutes=30)
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)

ALLOWED_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "super_admin": {"*"},
    "content_editor": {
        "dashboard:read",
        "moments:read", "moments:write", "moments:publish", "moments:archive",
        "discover:read", "discover:write", "discover:publish", "discover:archive",
        "knowledge:read", "knowledge:review", "knowledge:approve",
        "seo:read", "seo:write",
        "promotions:read", "promotions:write", "promotions:publish",
        "monetization:read",
        "jobs:read", "health:read",
    },
    "support_operator": {
        "dashboard:read",
        "users:read", "users:write", "users:suspend", "users:restore",
        "jobs:read", "jobs:retry",
        "health:read",
    },
    "auditor": {
        "dashboard:read",
        "users:read",
        "membership:read",
        "moments:read",
        "discover:read",
        "knowledge:read",
        "jobs:read",
        "health:read",
        "audit:read",
    },
}


@dataclass
class AdminIdentity:
    admin_id: UUID
    email: str
    display_name: str
    role: str
    csrf_token: str
    session_id: UUID


def check_localhost_only(request: Request) -> None:
    client_host = request.client.host if request.client else None
    if client_host is not None and client_host not in ALLOWED_HOSTS:
        raise ApiError(403, "admin_access_restricted", "Administrative interface is restricted to local operator access.")


def has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    if "*" in perms:
        return True
    if permission in perms:
        return True
    # Wildcard prefix matching e.g. "users:*" matches "users:read"
    domain = permission.split(":")[0] + ":*"
    return domain in perms


# --- MFA: Standard RFC 6238 TOTP Implementation ---

def generate_totp_secret() -> str:
    """Generate a random Base32 secret for RFC 6238 TOTP."""
    raw = secrets.token_bytes(20)
    return base64.b32encode(raw).decode("utf-8").replace("=", "")


def generate_recovery_codes(count: int = 5) -> list[str]:
    """Generate one-time recovery codes."""
    return [secrets.token_hex(4).upper() + "-" + secrets.token_hex(4).upper() for _ in range(count)]


def hash_recovery_code(code: str) -> str:
    normalized = code.strip().upper().replace("-", "")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def compute_totp_code(secret_b32: str, timestamp: float | None = None) -> str:
    """Compute current 6-digit TOTP code using HMAC-SHA1."""
    if timestamp is None:
        timestamp = time.time()
    # Normalize base32 secret
    secret = secret_b32.strip().replace(" ", "").upper()
    pad_len = (8 - len(secret) % 8) % 8
    key = base64.b32decode(secret + ("=" * pad_len), casefold=True)

    intervals = int(timestamp // 30)
    msg = struct.pack(">Q", intervals)
    h = hmac.new(key, msg, hashlib.sha1).digest()
    offset = h[-1] & 0x0F
    binary = struct.unpack(">I", h[offset:offset + 4])[0] & 0x7FFFFFFF
    code = str(binary % 1000000).zfill(6)
    return code


def verify_totp_code(secret_b32: str, code: str, window: int = 1) -> bool:
    """Verify code within +/- window intervals (30s each) for clock drift."""
    now = time.time()
    code = code.strip()
    if not code.isdigit() or len(code) != 6:
        return False
    for step in range(-window, window + 1):
        test_time = now + (step * 30)
        expected = compute_totp_code(secret_b32, test_time)
        if hmac.compare_digest(expected, code):
            return True
    return False


# --- Admin Session and Authentication Logic ---

async def log_admin_action(
    db: Any,
    admin: AdminIdentity | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    request: Request | None = None,
) -> None:
    ip = request.client.host if request and request.client else None
    ua = request.headers.get("user-agent")[:255] if request and request.headers.get("user-agent") else None
    entry = AdminAuditLog(
        id=uuid4(),
        admin_user_id=admin.admin_id if admin else None,
        admin_email=admin.email if admin else "system@shanaya.local",
        role=admin.role if admin else "system",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        ip_address=ip,
        user_agent=ua,
        created_at=utcnow(),
    )
    db.add(entry)


async def current_admin_identity(request: Request) -> AdminIdentity | None:
    check_localhost_only(request)
    token = request.cookies.get(ADMIN_COOKIE_NAME, "")
    if not 20 <= len(token) <= 128:
        # Also check Authorization header bearer for CLI/automated calls
        auth_hdr = request.headers.get("authorization", "")
        if auth_hdr.startswith("Bearer "):
            token = auth_hdr[7:].strip()
    if not 20 <= len(token) <= 128:
        return None

    token_hash = token_digest(token)
    now = utcnow()

    async with request.app.state.resources.sessions() as db, db.begin():
        stmt = (
            select(AdminSession, AdminUser)
            .join(AdminUser, AdminSession.admin_user_id == AdminUser.id)
            .where(
                AdminSession.session_token_hash == token_hash,
                AdminSession.revoked_at.is_(None),
                AdminSession.expires_at > now,
                AdminUser.status == "active",
            )
        )
        row = (await db.execute(stmt)).first()
        if not row:
            return None
        session, user = row

        # Check idle timeout
        if session.last_seen_at + ADMIN_SESSION_IDLE < now:
            session.revoked_at = now
            return None

        session.last_seen_at = now
        return AdminIdentity(
            admin_id=user.id,
            email=user.email,
            display_name=user.display_name,
            role=user.role,
            csrf_token=session.csrf_token,
            session_id=session.id,
        )


def require_admin(permission: str):
    """FastAPI dependency factory enforcing Admin Identity, CSRF on mutations, and RBAC."""
    async def dependency(request: Request) -> AdminIdentity:
        identity = await current_admin_identity(request)
        if not identity:
            raise ApiError(401, "admin_unauthorized", "Administrator session is required.")

        # CSRF check for state-changing HTTP methods
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            csrf_header = request.headers.get(ADMIN_CSRF_HEADER, "")
            if not csrf_header or not hmac.compare_digest(csrf_header, identity.csrf_token):
                # Also accept standard X-CSRF-Token if forwarded by Next.js proxy
                std_csrf = request.headers.get("x-csrf-token", "")
                if not std_csrf or not hmac.compare_digest(std_csrf, identity.csrf_token):
                    raise ApiError(403, "admin_csrf_rejected", "Valid administrative CSRF token required.")

        if not has_permission(identity.role, permission):
            raise ApiError(403, "admin_forbidden", f"Role '{identity.role}' lacks permission '{permission}'.")

        return identity

    return dependency
