from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import socket
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Any
from uuid import UUID

import aiosmtplib
from cryptography.fernet import Fernet
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import EmailDeliveryLog, EmailOutbox, OtpChallenge, utcnow
from shanaya_api.email.templates import render_template

logger = logging.getLogger("shanaya_api.email")


@dataclass(frozen=True)
class SmtpDeliveryResult:
    ok: bool
    message_id: str | None = None
    failure_category: str | None = None
    failure_reason: str | None = None
    transient: bool = False


def outbox_cipher(settings: Settings) -> Fernet:
    raw = settings.outbox_key.get_secret_value()
    try:
        return Fernet(raw.encode("utf-8"))
    except Exception:
        digest = hashlib.sha256(raw.encode("utf-8")).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_outbox_payload(settings: Settings, payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return outbox_cipher(settings).encrypt(raw).decode("utf-8")


def decrypt_outbox_payload(settings: Settings, token: str) -> dict[str, Any]:
    raw = outbox_cipher(settings).decrypt(token.encode("utf-8"))
    return json.loads(raw.decode("utf-8"))


def classify_smtp_error(exc: Exception) -> tuple[str, str, bool]:
    """Classify SMTP/network exceptions into (category, safe_reason, is_transient)."""
    msg = str(exc).strip() or exc.__class__.__name__
    safe_msg = msg[:450]
    low = msg.lower()

    if isinstance(exc, ssl.SSLCertVerificationError) or "certificate verify failed" in low or "ssl" in low and "cert" in low:
        return "tls_certificate_error", f"TLS certificate verification failed: {safe_msg}", False
    if isinstance(exc, aiosmtplib.SMTPAuthenticationError) or "authentication" in low or "535" in low:
        return "auth_failed", f"SMTP authentication failed: {safe_msg}", False
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError, socket.timeout)) or "timed out" in low:
        return "timeout", f"SMTP connection timed out: {safe_msg}", True
    if isinstance(exc, (ConnectionRefusedError, OSError, aiosmtplib.SMTPConnectError)) or "connection refused" in low:
        return "connection_error", f"SMTP connection error: {safe_msg}", True
    if isinstance(exc, aiosmtplib.SMTPRecipientsRefused) or "recipient" in low and ("550" in low or "553" in low or "554" in low):
        return "recipient_rejected", f"Recipient rejected: {safe_msg}", False
    if isinstance(exc, aiosmtplib.SMTPResponseException):
        code = getattr(exc, "code", 0) or 0
        if 400 <= code < 500 or code == 421:
            return "rate_limited_or_temp", f"SMTP {code}: {safe_msg}", True
        if code >= 500:
            return "smtp_permanent_error", f"SMTP {code}: {safe_msg}", False
    return "smtp_error", safe_msg, True


def _smtp_kwargs(settings: Settings) -> dict[str, Any]:
    encryption = (settings.smtp_encryption or "ssl").lower()
    use_tls = encryption == "ssl" or settings.smtp_port == 465
    start_tls = (encryption == "starttls" or settings.smtp_start_tls) and not use_tls
    tls_context = ssl.create_default_context()
    kwargs: dict[str, Any] = {
        "hostname": settings.smtp_host,
        "port": settings.smtp_port,
        "timeout": settings.smtp_timeout,
        "use_tls": use_tls,
        "start_tls": start_tls,
        "tls_context": tls_context,
    }
    if settings.smtp_username and settings.smtp_password:
        kwargs["username"] = settings.smtp_username
        kwargs["password"] = settings.smtp_password.get_secret_value()
    return kwargs


async def send_smtp_message(
    settings: Settings,
    *,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
) -> SmtpDeliveryResult:
    if not settings.smtp_host:
        return SmtpDeliveryResult(
            ok=False,
            failure_category="config_missing",
            failure_reason="SMTP_HOST is not configured",
            transient=False,
        )

    msg = EmailMessage()
    sender_name = (settings.smtp_from_name or "Shanaya").strip()
    msg["From"] = formataddr((sender_name, settings.smtp_sender)) if sender_name else settings.smtp_sender
    msg["To"] = recipient
    msg["Subject"] = subject
    domain = settings.smtp_sender.split("@", 1)[1] if "@" in settings.smtp_sender else "quietchat.in"
    msg_id = make_msgid(domain=domain)
    msg["Message-ID"] = msg_id
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    try:
        await aiosmtplib.send(msg, **_smtp_kwargs(settings))
        return SmtpDeliveryResult(ok=True, message_id=msg_id)
    except Exception as exc:
        cat, reason, transient = classify_smtp_error(exc)
        logger.warning(
            "smtp.delivery_failed",
            extra={"category": cat, "transient": transient, "recipient": recipient},
        )
        return SmtpDeliveryResult(
            ok=False,
            failure_category=cat,
            failure_reason=reason,
            transient=transient,
        )


async def get_daily_email_usage(db: AsyncSession, settings: Settings) -> dict[str, Any]:
    day_start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    sent_today = int(
        await db.scalar(
            select(func.count(EmailDeliveryLog.id)).where(
                EmailDeliveryLog.created_at >= day_start,
                EmailDeliveryLog.status.in_(("queued", "accepted")),
            )
        )
        or 0
    )
    accepted_today = int(
        await db.scalar(
            select(func.count(EmailDeliveryLog.id)).where(
                EmailDeliveryLog.created_at >= day_start,
                EmailDeliveryLog.status == "accepted",
            )
        )
        or 0
    )
    failed_today = int(
        await db.scalar(
            select(func.count(EmailDeliveryLog.id)).where(
                EmailDeliveryLog.created_at >= day_start,
                EmailDeliveryLog.status == "failed",
            )
        )
        or 0
    )
    raw_quota = int(settings.email_daily_quota or 0)
    if raw_quota <= 0:
        return {
            "sent_today": sent_today,
            "accepted_today": accepted_today,
            "failed_today": failed_today,
            "unlimited": True,
            "daily_quota": 0,
            "reserved_reset_quota": 0,
            "remaining_total": None,
            "remaining_general": None,
            "usage_percent": 0.0,
            "alert_threshold_reached": None,
        }
    quota = max(1, raw_quota)
    reserved = max(0, min(quota - 1, int(settings.email_quota_reserved_reset)))
    pct = round((sent_today / quota) * 100.0, 1)
    thresholds = [int(x.strip()) for x in (settings.email_alert_thresholds or "70,90,100").split(",") if x.strip().isdigit()]
    active_alert = max([t for t in thresholds if pct >= t], default=None)
    return {
        "sent_today": sent_today,
        "accepted_today": accepted_today,
        "failed_today": failed_today,
        "unlimited": False,
        "daily_quota": quota,
        "reserved_reset_quota": reserved,
        "remaining_total": max(0, quota - sent_today),
        "remaining_general": max(0, (quota - reserved) - sent_today),
        "usage_percent": pct,
        "alert_threshold_reached": active_alert,
    }


async def check_quota_available(db: AsyncSession, settings: Settings, email_type: str) -> tuple[bool, dict[str, Any]]:
    usage = await get_daily_email_usage(db, settings)
    if usage.get("unlimited"):
        return True, usage
    is_critical = email_type in {"password_reset_otp", "password_changed", "email_changed", "security_alert"}
    if is_critical:
        allowed = usage["sent_today"] < usage["daily_quota"]
    else:
        allowed = usage["sent_today"] < (usage["daily_quota"] - usage["reserved_reset_quota"])
    return allowed, usage


async def queue_transactional_email(
    db: AsyncSession,
    settings: Settings,
    *,
    recipient: str,
    template_key: str,
    variables: dict[str, Any],
    user_id: UUID | None = None,
    otp_challenge_id: UUID | None = None,
    expires_at: datetime | None = None,
    dedupe_key: str | None = None,
    token_id: UUID | None = None,
    reminder_id: UUID | None = None,
    deliver_immediately: bool = False,
) -> tuple[EmailDeliveryLog, bool]:
    """Queue a branded transactional email with duplicate prevention and quota protection.

    Returns (delivery_log, accepted_or_queued).
    """
    if dedupe_key:
        outbox_dup = await db.scalar(select(EmailOutbox).where(EmailOutbox.dedupe_key == dedupe_key).limit(1))
        if outbox_dup and outbox_dup.delivery_log_id:
            dup_log = await db.scalar(select(EmailDeliveryLog).where(EmailDeliveryLog.id == outbox_dup.delivery_log_id))
            if dup_log:
                return dup_log, True

    subject, html_body, text_body = await render_template(
        db,
        template_key,
        variables,
        website_url=settings.public_origin,
    )

    allowed, usage = await check_quota_available(db, settings, template_key)
    if not allowed:
        log = EmailDeliveryLog(
            email_type=template_key,
            recipient_email=recipient,
            user_id=user_id,
            otp_challenge_id=otp_challenge_id,
            subject=subject[:255],
            status="rate_limited",
            failure_category="daily_quota_exceeded",
            failure_reason=f"Daily email quota reached ({usage['sent_today']}/{usage['daily_quota']})",
        )
        db.add(log)
        await db.flush()
        return log, False

    if usage["alert_threshold_reached"]:
        logger.warning(
            "email.quota_threshold_reached",
            extra={
                "threshold": usage["alert_threshold_reached"],
                "sent_today": usage["sent_today"],
                "daily_quota": usage["daily_quota"],
            },
        )

    log = EmailDeliveryLog(
        email_type=template_key,
        recipient_email=recipient,
        user_id=user_id,
        otp_challenge_id=otp_challenge_id,
        subject=subject[:255],
        status="queued",
    )
    db.add(log)
    await db.flush()

    exp = expires_at or (utcnow() + timedelta(hours=2))
    payload = {
        "to": recipient,
        "subject": subject,
        "body": text_body,
        "html": html_body,
        "email_type": template_key,
        "otp_challenge_id": str(otp_challenge_id) if otp_challenge_id else None,
        "delivery_log_id": str(log.id),
    }
    outbox = EmailOutbox(
        user_id=user_id,
        token_id=token_id,
        reminder_id=reminder_id,
        encrypted_payload=encrypt_outbox_payload(settings, payload),
        expires_at=exp,
        delivery_log_id=log.id,
        email_type=template_key,
        dedupe_key=dedupe_key,
    )
    db.add(outbox)
    await db.flush()
    log.outbox_id = outbox.id

    if deliver_immediately:
        res = await send_smtp_message(
            settings,
            recipient=recipient,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
        if res.ok:
            log.status = "accepted"
            log.provider_message_id = res.message_id
            log.smtp_accepted_at = utcnow()
            if otp_challenge_id:
                await db.execute(
                    update(OtpChallenge)
                    .where(OtpChallenge.id == otp_challenge_id)
                    .values(delivery_status="accepted", failure_reason=None)
                )
            await db.delete(outbox)
        else:
            log.retry_count += 1
            log.last_retry_at = utcnow()
            log.failure_category = res.failure_category
            log.failure_reason = res.failure_reason
            if not res.transient:
                log.status = "failed"
                if otp_challenge_id:
                    await db.execute(
                        update(OtpChallenge)
                        .where(OtpChallenge.id == otp_challenge_id)
                        .values(delivery_status="failed", failure_reason=res.failure_reason[:255] if res.failure_reason else None)
                    )
                await db.delete(outbox)
            else:
                outbox.attempts = 1
                outbox.next_attempt_at = utcnow() + timedelta(seconds=15)

    return log, True


async def deliver_outbox_batch(db: AsyncSession, settings: Settings, *, limit: int = 20) -> int:
    now = utcnow()
    rows = (
        await db.scalars(
            select(EmailOutbox)
            .where(EmailOutbox.next_attempt_at <= now)
            .order_by(EmailOutbox.next_attempt_at, EmailOutbox.created_at)
            .limit(limit)
        )
    ).all()

    delivered_count = 0
    for row in rows:
        log = await db.scalar(select(EmailDeliveryLog).where(EmailDeliveryLog.id == row.delivery_log_id)) if row.delivery_log_id else None
        if row.expires_at <= now:
            if log and log.status == "queued":
                log.status = "expired"
                log.failure_category = "expired_before_delivery"
                log.failure_reason = "Email expired before SMTP delivery"
            try:
                payload = decrypt_outbox_payload(settings, row.encrypted_payload)
                chal_id = payload.get("otp_challenge_id")
                if chal_id:
                    await db.execute(
                        update(OtpChallenge)
                        .where(OtpChallenge.id == UUID(chal_id), OtpChallenge.delivery_status == "queued")
                        .values(delivery_status="expired", failure_reason="OTP expired before email delivery")
                    )
            except Exception:
                pass
            await db.delete(row)
            continue

        try:
            payload = decrypt_outbox_payload(settings, row.encrypted_payload)
        except Exception as exc:
            if log:
                log.status = "failed"
                log.failure_category = "payload_decrypt_error"
                log.failure_reason = str(exc)[:450]
            await db.delete(row)
            continue

        chal_id = payload.get("otp_challenge_id")
        res = await send_smtp_message(
            settings,
            recipient=payload["to"],
            subject=payload["subject"],
            text_body=payload.get("body", ""),
            html_body=payload.get("html"),
        )
        if res.ok:
            delivered_count += 1
            if log:
                log.status = "accepted"
                log.provider_message_id = res.message_id
                log.smtp_accepted_at = utcnow()
                log.failure_category = None
                log.failure_reason = None
            if chal_id:
                await db.execute(
                    update(OtpChallenge)
                    .where(OtpChallenge.id == UUID(chal_id))
                    .values(delivery_status="accepted", failure_reason=None)
                )
            await db.delete(row)
        else:
            row.attempts += 1
            if log:
                log.retry_count = row.attempts
                log.last_retry_at = utcnow()
                log.failure_category = res.failure_category
                log.failure_reason = res.failure_reason
            if not res.transient or row.attempts >= 5:
                if log:
                    log.status = "failed"
                if chal_id:
                    await db.execute(
                        update(OtpChallenge)
                        .where(OtpChallenge.id == UUID(chal_id))
                        .values(
                            delivery_status="failed",
                            failure_reason=(res.failure_reason or "Delivery failed")[:255],
                        )
                    )
                await db.delete(row)
            else:
                backoff_sec = min(900, 15 * (2 ** (row.attempts - 1)))
                row.next_attempt_at = utcnow() + timedelta(seconds=backoff_sec)

    return delivered_count


async def retry_delivery_log(db: AsyncSession, settings: Settings, log: EmailDeliveryLog) -> SmtpDeliveryResult:
    """Retry a previously failed/expired delivery log if an outbox entry exists or re-render cannot be done."""
    outbox = await db.scalar(select(EmailOutbox).where(EmailOutbox.delivery_log_id == log.id))
    if not outbox:
        return SmtpDeliveryResult(
            ok=False,
            failure_category="payload_unavailable",
            failure_reason="Encrypted email payload is no longer in outbox (expired or already purged).",
            transient=False,
        )
    payload = decrypt_outbox_payload(settings, outbox.encrypted_payload)
    res = await send_smtp_message(
        settings,
        recipient=payload["to"],
        subject=payload["subject"],
        text_body=payload.get("body", ""),
        html_body=payload.get("html"),
    )
    log.retry_count += 1
    log.last_retry_at = utcnow()
    if res.ok:
        log.status = "accepted"
        log.provider_message_id = res.message_id
        log.smtp_accepted_at = utcnow()
        log.failure_category = None
        log.failure_reason = None
        await db.delete(outbox)
    else:
        log.status = "failed"
        log.failure_category = res.failure_category
        log.failure_reason = res.failure_reason
    return res


def inspect_smtp_certificate_sync(host: str, port: int, timeout: int = 10) -> dict[str, Any]:
    if not host:
        return {"ok": False, "error": "SMTP host is not configured"}
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            if port == 465:
                with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                    cert = ssock.getpeercert()
                    cipher_info = ssock.cipher()
                    return {
                        "ok": True,
                        "subject": dict(x[0] for x in cert.get("subject", ())) if cert else {},
                        "issuer": dict(x[0] for x in cert.get("issuer", ())) if cert else {},
                        "not_before": cert.get("notBefore") if cert else None,
                        "not_after": cert.get("notAfter") if cert else None,
                        "protocol": ssock.version(),
                        "cipher": cipher_info[0] if cipher_info else None,
                    }
        return {"ok": True, "note": "Port does not use implicit SSL (STARTTLS or plain)"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:300]}


async def test_smtp_connectivity(settings: Settings) -> dict[str, Any]:
    kwargs = _smtp_kwargs(settings)
    start = utcnow()
    try:
        smtp = aiosmtplib.SMTP(
            hostname=kwargs["hostname"],
            port=kwargs["port"],
            timeout=kwargs["timeout"],
            use_tls=kwargs["use_tls"],
            start_tls=kwargs["start_tls"],
            tls_context=kwargs["tls_context"],
        )
        await smtp.connect()
        await smtp.quit()
        latency_ms = int((utcnow() - start).total_seconds() * 1000)
        cert = await asyncio.to_thread(inspect_smtp_certificate_sync, settings.smtp_host, settings.smtp_port, settings.smtp_timeout)
        return {"ok": True, "latency_ms": latency_ms, "certificate": cert}
    except Exception as exc:
        cat, reason, _ = classify_smtp_error(exc)
        return {"ok": False, "category": cat, "error": reason}


async def test_smtp_authentication(settings: Settings) -> dict[str, Any]:
    kwargs = _smtp_kwargs(settings)
    start = utcnow()
    try:
        smtp = aiosmtplib.SMTP(
            hostname=kwargs["hostname"],
            port=kwargs["port"],
            timeout=kwargs["timeout"],
            use_tls=kwargs["use_tls"],
            start_tls=kwargs["start_tls"],
            tls_context=kwargs["tls_context"],
        )
        await smtp.connect()
        if kwargs.get("username") and kwargs.get("password"):
            await smtp.login(kwargs["username"], kwargs["password"])
        await smtp.quit()
        latency_ms = int((utcnow() - start).total_seconds() * 1000)
        return {"ok": True, "latency_ms": latency_ms, "authenticated": bool(kwargs.get("username"))}
    except Exception as exc:
        cat, reason, _ = classify_smtp_error(exc)
        return {"ok": False, "category": cat, "error": reason}


async def get_smtp_health(db: AsyncSession, settings: Settings) -> dict[str, Any]:
    since_24h = utcnow() - timedelta(hours=24)
    total_24h = int(
        await db.scalar(select(func.count(EmailDeliveryLog.id)).where(EmailDeliveryLog.created_at >= since_24h)) or 0
    )
    accepted_24h = int(
        await db.scalar(
            select(func.count(EmailDeliveryLog.id)).where(
                EmailDeliveryLog.created_at >= since_24h, EmailDeliveryLog.status == "accepted"
            )
        )
        or 0
    )
    failed_24h = int(
        await db.scalar(
            select(func.count(EmailDeliveryLog.id)).where(
                EmailDeliveryLog.created_at >= since_24h, EmailDeliveryLog.status == "failed"
            )
        )
        or 0
    )
    queued_now = int(await db.scalar(select(func.count(EmailOutbox.id))) or 0)
    last_failure = await db.scalar(
        select(EmailDeliveryLog)
        .where(EmailDeliveryLog.status == "failed")
        .order_by(EmailDeliveryLog.created_at.desc())
        .limit(1)
    )
    last_success = await db.scalar(
        select(EmailDeliveryLog)
        .where(EmailDeliveryLog.status == "accepted")
        .order_by(EmailDeliveryLog.created_at.desc())
        .limit(1)
    )
    usage = await get_daily_email_usage(db, settings)
    success_rate = round((accepted_24h / total_24h) * 100.0, 1) if total_24h else 100.0
    return {
        "configured": bool(settings.smtp_host and settings.smtp_sender),
        "host": settings.smtp_host,
        "port": settings.smtp_port,
        "encryption": settings.smtp_encryption,
        "sender": settings.smtp_sender,
        "sender_name": settings.smtp_from_name,
        "username": settings.smtp_username,
        "has_password": bool(settings.smtp_password and settings.smtp_password.get_secret_value()),
        "queued_outbox": queued_now,
        "total_24h": total_24h,
        "accepted_24h": accepted_24h,
        "failed_24h": failed_24h,
        "success_rate_24h": success_rate,
        "last_success_at": last_success.smtp_accepted_at.isoformat() if last_success and last_success.smtp_accepted_at else None,
        "last_failure_at": last_failure.created_at.isoformat() if last_failure else None,
        "last_failure_reason": last_failure.failure_reason if last_failure else None,
        "usage": usage,
    }
