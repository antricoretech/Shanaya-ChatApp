"""Multi-account anti-abuse detection, canonical email checks, and user security telemetry."""
from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import Any
from uuid import UUID

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import User, UserSecurityEvent, utcnow

_DISPOSABLE_DOMAINS: frozenset[str] = frozenset({
    "10minutemail.com",
    "10minutemail.net",
    "dispostable.com",
    "emailondeck.com",
    "fakeinbox.com",
    "getnada.com",
    "guerrillamail.biz",
    "guerrillamail.com",
    "guerrillamail.de",
    "guerrillamail.info",
    "guerrillamail.net",
    "guerrillamail.org",
    "inboxbear.com",
    "mailcatch.com",
    "maildrop.cc",
    "mailinator.com",
    "mailnesia.com",
    "mintemail.com",
    "mohmal.com",
    "mytemp.email",
    "sharklasers.com",
    "spamgourmet.com",
    "temp-mail.io",
    "temp-mail.org",
    "tempail.com",
    "tempmail.com",
    "tempmail.net",
    "tempmailo.com",
    "throwawaymail.com",
    "trashmail.com",
    "yopmail.com",
    "yopmail.fr",
    "yopmail.net",
})


def canonicalize_email(email: str) -> str:
    """Normalize +alias tags and Gmail/Googlemail dot-tricks to detect duplicate inboxes."""
    raw = (email or "").strip().lower()
    if "@" not in raw:
        return raw
    local, domain = raw.rsplit("@", 1)
    if domain == "googlemail.com":
        domain = "gmail.com"
    if "+" in local:
        local = local.split("+", 1)[0]
    if domain == "gmail.com":
        local = local.replace(".", "")
    return f"{local}@{domain}"


def is_disposable_email(email: str, extra_domains_csv: str = "") -> bool:
    """Return True if the email domain is a known disposable / temporary mail provider."""
    raw = (email or "").strip().lower()
    if "@" not in raw:
        return False
    domain = raw.rsplit("@", 1)[1]
    extra = {d.strip().lower() for d in (extra_domains_csv or "").split(",") if d.strip()}
    blocked = _DISPOSABLE_DOMAINS | extra
    if domain in blocked:
        return True
    return any(domain.endswith(f".{b}") for b in blocked)


def hash_client_signal(raw: str | None, settings: Settings) -> str | None:
    """Compute a privacy-preserving salted SHA-256 hash for IP or device identifiers."""
    value = (raw or "").strip()
    if not value:
        return None
    salt = ""
    if settings.outbox_key is not None:
        salt = settings.outbox_key.get_secret_value()
    elif settings.session_secret is not None:
        salt = settings.session_secret.get_secret_value()
    else:
        salt = "shanaya-local-signal-salt"
    return hashlib.sha256(f"{salt}:{value}".encode("utf-8")).hexdigest()


def extract_client_signals(request: Request, settings: Settings) -> tuple[str | None, str | None]:
    """Return (ip_hash, device_hash) from trusted request headers and cookies."""
    xff = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    x_real = (request.headers.get("x-real-ip") or "").strip()
    client_ip = x_real or xff or (request.client.host if request.client else None)
    if client_ip in {"127.0.0.1", "::1", "localhost"}:
        client_ip = None

    device_raw = (
        (request.headers.get("x-device-id") or "").strip()
        or (request.cookies.get("shanaya_device_id") or "").strip()
    )
    if device_raw and len(device_raw) > 128:
        device_raw = device_raw[:128]
    return hash_client_signal(client_ip, settings), hash_client_signal(device_raw, settings)


async def evaluate_signup_risk(
    db: AsyncSession,
    *,
    canonical_email: str,
    ip_hash: str | None,
    device_hash: str | None,
    settings: Settings,
    exclude_user_id: UUID | None = None,
) -> tuple[int, list[str], bool]:
    """Evaluate multi-account risk score (0-100), flags, and whether free bonus should be held."""
    risk = 0
    flags: list[str] = []
    now = utcnow()
    since_72h = now - timedelta(hours=72)

    canon_q = select(func.count(User.id)).where(User.canonical_email == canonical_email)
    if exclude_user_id is not None:
        canon_q = canon_q.where(User.id != exclude_user_id)
    canon_matches = int((await db.scalar(canon_q)) or 0)
    if canon_matches > 0:
        risk += 60
        flags.append(f"canonical_email_duplicate:{canon_matches}")

    max_per_device = max(1, int(getattr(settings, "max_free_bonus_per_device", 2) or 2))
    device_matches = 0
    if device_hash:
        dev_q = select(func.count(User.id)).where(User.signup_device_hash == device_hash)
        if exclude_user_id is not None:
            dev_q = dev_q.where(User.id != exclude_user_id)
        device_matches = int((await db.scalar(dev_q)) or 0)
        if device_matches >= max_per_device:
            risk += 45
            flags.append(f"device_cluster:{device_matches + 1}")
        elif device_matches > 0:
            risk += 15
            flags.append(f"shared_device:{device_matches + 1}")

    max_per_ip = max(1, int(getattr(settings, "max_free_bonus_per_ip_72h", 3) or 3))
    ip_matches = 0
    if ip_hash:
        ip_q = select(func.count(User.id)).where(
            User.signup_ip_hash == ip_hash,
            User.created_at >= since_72h,
        )
        if exclude_user_id is not None:
            ip_q = ip_q.where(User.id != exclude_user_id)
        ip_matches = int((await db.scalar(ip_q)) or 0)
        if ip_matches >= max_per_ip:
            risk += 35
            flags.append(f"ip_cluster_72h:{ip_matches + 1}")
        elif ip_matches > 0:
            risk += 10

    risk = min(100, risk)
    should_freeze_bonus = bool(
        canon_matches > 0
        or (device_hash and device_matches >= max_per_device)
        or (ip_hash and ip_matches >= max_per_ip)
    )
    return risk, flags, should_freeze_bonus


async def record_security_event(
    db: AsyncSession,
    *,
    user_id: UUID | None,
    event_type: str,
    ip_hash: str | None = None,
    device_hash: str | None = None,
    risk_delta: int = 0,
    details: dict[str, Any] | None = None,
) -> UserSecurityEvent:
    ev = UserSecurityEvent(
        user_id=user_id,
        event_type=event_type[:48],
        ip_hash=ip_hash,
        device_hash=device_hash,
        risk_delta=risk_delta,
        details_json=details,
        created_at=utcnow(),
    )
    db.add(ev)
    return ev
