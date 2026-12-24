from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.auth.security import normalize_email
from shanaya_api.core.errors import ApiError
from shanaya_api.core.settings import Settings
from shanaya_api.db.models import OtpChallenge, utcnow

VALID_OTP_PURPOSES = frozenset({"register_verify", "existing_verify", "password_reset", "email_change"})


def generate_otp_code(length: int = 6) -> str:
    n = max(4, min(8, int(length)))
    upper = 10 ** n
    return f"{secrets.randbelow(upper):0{n}d}"


def _otp_hmac_key(settings: Settings) -> bytes:
    if settings.outbox_key is not None:
        return settings.outbox_key.get_secret_value().encode("utf-8")
    return settings.session_secret.get_secret_value().encode("utf-8")


def hash_otp(settings: Settings, *, purpose: str, email_normalized: str, code: str) -> str:
    msg = f"{purpose}:{email_normalized}:{code.strip()}".encode("utf-8")
    return hmac.new(_otp_hmac_key(settings), msg, hashlib.sha256).hexdigest()


def verify_otp_hash(settings: Settings, *, purpose: str, email_normalized: str, code: str, expected_hash: str) -> bool:
    candidate = hash_otp(settings, purpose=purpose, email_normalized=email_normalized, code=code)
    return hmac.compare_digest(candidate, expected_hash)


async def check_otp_request_limits(
    db: AsyncSession,
    settings: Settings,
    *,
    email: str,
    purpose: str,
    enforce_cooldown: bool = True,
) -> int:
    """Validate resend cooldown and hourly OTP request cap. Returns current resend_count."""
    email_norm = normalize_email(email)
    now = utcnow()
    hour_ago = now - timedelta(hours=1)

    hourly_count = int(
        await db.scalar(
            select(func.count(OtpChallenge.id)).where(
                OtpChallenge.email_normalized == email_norm,
                OtpChallenge.purpose == purpose,
                OtpChallenge.created_at >= hour_ago,
            )
        )
        or 0
    )
    if hourly_count >= int(settings.otp_max_requests_per_hour):
        raise ApiError(
            429,
            "otp_hourly_limit_reached",
            "Too many verification code requests for this email. Please try again later.",
        )

    latest = await db.scalar(
        select(OtpChallenge)
        .where(
            OtpChallenge.email_normalized == email_norm,
            OtpChallenge.purpose == purpose,
        )
        .order_by(OtpChallenge.created_at.desc())
        .limit(1)
    )
    if enforce_cooldown and latest is not None:
        elapsed = (now - latest.last_sent_at).total_seconds()
        cooldown = int(settings.otp_resend_cooldown_seconds)
        if elapsed < cooldown:
            wait = max(1, int(cooldown - elapsed))
            raise ApiError(
                429,
                "otp_resend_cooldown",
                f"Please wait {wait} seconds before requesting another verification code.",
            )
    return (latest.resend_count + 1) if latest else 0


async def create_otp_challenge(
    db: AsyncSession,
    settings: Settings,
    *,
    email: str,
    purpose: str,
    user_id: UUID | None = None,
    pending_registration_id: UUID | None = None,
    session_id: UUID | None = None,
    ip_hash: str | None = None,
    enforce_cooldown: bool = True,
) -> tuple[OtpChallenge, str]:
    """Revoke prior active challenges for (email, purpose) and create a new 6-digit OTP challenge."""
    if purpose not in VALID_OTP_PURPOSES:
        raise ValueError(f"Unsupported OTP purpose: {purpose}")

    email_norm = normalize_email(email)
    resend_count = await check_otp_request_limits(
        db,
        settings,
        email=email_norm,
        purpose=purpose,
        enforce_cooldown=enforce_cooldown,
    )

    now = utcnow()
    await db.execute(
        update(OtpChallenge)
        .where(
            OtpChallenge.email_normalized == email_norm,
            OtpChallenge.purpose == purpose,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    code = generate_otp_code(settings.otp_length)
    challenge = OtpChallenge(
        user_id=user_id,
        pending_registration_id=pending_registration_id,
        email=email.strip(),
        email_normalized=email_norm,
        purpose=purpose,
        otp_hash=hash_otp(settings, purpose=purpose, email_normalized=email_norm, code=code),
        session_id=session_id,
        ip_hash=ip_hash,
        attempt_count=0,
        max_attempts=int(settings.otp_max_attempts),
        resend_count=resend_count,
        last_sent_at=now,
        expires_at=now + timedelta(seconds=int(settings.otp_expiry_seconds)),
        delivery_status="queued",
    )
    db.add(challenge)
    await db.flush()
    return challenge, code


async def verify_and_consume_otp(
    db: AsyncSession,
    settings: Settings,
    *,
    email: str,
    purpose: str,
    code: str,
    session_id: UUID | None = None,
    user_id: UUID | None = None,
    pending_registration_id: UUID | None = None,
) -> OtpChallenge:
    """Verify a 6-digit OTP with constant-time check, attempt limits, and atomic single-use consumption."""
    if purpose not in VALID_OTP_PURPOSES:
        raise ApiError(400, "invalid_otp", "Invalid verification code.")

    clean_code = (code or "").strip()
    if not clean_code.isdigit() or len(clean_code) != int(settings.otp_length):
        raise ApiError(400, "invalid_otp", "Enter a valid 6-digit verification code.")

    email_norm = normalize_email(email)
    now = utcnow()

    filters = [
        OtpChallenge.email_normalized == email_norm,
        OtpChallenge.purpose == purpose,
        OtpChallenge.consumed_at.is_(None),
        OtpChallenge.revoked_at.is_(None),
    ]
    if user_id is not None:
        filters.append(OtpChallenge.user_id == user_id)
    if pending_registration_id is not None:
        filters.append(OtpChallenge.pending_registration_id == pending_registration_id)

    challenge = await db.scalar(
        select(OtpChallenge)
        .where(*filters)
        .order_by(OtpChallenge.created_at.desc())
        .limit(1)
    )
    if challenge is None:
        raise ApiError(400, "invalid_or_expired_otp", "Verification code is invalid or has expired.")

    if challenge.session_id is not None and session_id is not None and challenge.session_id != session_id:
        raise ApiError(403, "otp_session_mismatch", "Please verify using the same session that requested this code.")

    if challenge.expires_at <= now:
        challenge.delivery_status = "expired" if challenge.delivery_status == "queued" else challenge.delivery_status
        raise ApiError(400, "otp_expired", "This verification code has expired. Please request a new one.")

    if challenge.attempt_count >= challenge.max_attempts:
        raise ApiError(429, "otp_max_attempts", "Maximum verification attempts reached. Please request a new code.")

    if not verify_otp_hash(
        settings,
        purpose=purpose,
        email_normalized=email_norm,
        code=clean_code,
        expected_hash=challenge.otp_hash,
    ):
        challenge.attempt_count += 1
        remaining = max(0, challenge.max_attempts - challenge.attempt_count)
        if remaining == 0:
            challenge.revoked_at = now
            await db.commit()
            raise ApiError(429, "otp_max_attempts", "Maximum verification attempts reached. Please request a new code.")
        await db.commit()
        raise ApiError(400, "invalid_otp", f"Invalid verification code. {remaining} attempt(s) remaining.")

    consumed_id = await db.scalar(
        update(OtpChallenge)
        .where(
            OtpChallenge.id == challenge.id,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.revoked_at.is_(None),
            OtpChallenge.expires_at > now,
        )
        .values(verified_at=now, consumed_at=now)
        .returning(OtpChallenge.id)
    )
    if consumed_id is None:
        raise ApiError(400, "otp_already_used", "This verification code has already been used. Please request a new one.")

    challenge.verified_at = now
    challenge.consumed_at = now
    return challenge
