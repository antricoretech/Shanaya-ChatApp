"""Token digests are authoritative; only encrypted outbox payloads contain links."""
import json
from datetime import timedelta
from sqlalchemy import update

from shanaya_api.auth.security import random_token, token_digest
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AuthToken, EmailDeliveryLog, EmailOutbox, utcnow
from shanaya_api.email.service import outbox_cipher


def cipher(settings):
    if settings.outbox_key is None:
        raise ApiError(503, "mail_unavailable", "Email delivery is temporarily unavailable.")
    return outbox_cipher(settings)


async def queue_email(db, settings, user, subject, body, *, token=None, expires=None, reminder_id=None, html=None, email_type="legacy"):
    log = EmailDeliveryLog(
        email_type=email_type,
        recipient_email=user.email,
        user_id=user.id,
        subject=subject[:255],
        status="queued",
    )
    db.add(log)
    await db.flush()
    payload_data = {"to": user.email, "subject": subject, "body": body, "delivery_log_id": str(log.id)}
    if html:
        payload_data["html"] = html
    payload = cipher(settings).encrypt(json.dumps(payload_data).encode()).decode()
    outbox = EmailOutbox(
        user_id=user.id,
        token_id=token.id if token else None,
        reminder_id=reminder_id,
        encrypted_payload=payload,
        expires_at=expires or utcnow() + timedelta(days=1),
        delivery_log_id=log.id,
        email_type=email_type,
    )
    db.add(outbox)
    await db.flush()
    log.outbox_id = outbox.id


async def issue_token(db, settings, user, purpose):
    await db.execute(update(AuthToken).where(AuthToken.user_id == user.id, AuthToken.purpose == purpose,
                     AuthToken.consumed_at.is_(None), AuthToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
    raw = random_token()
    seconds = settings.verification_seconds if purpose == "verify" else settings.recovery_seconds
    token = AuthToken(user_id=user.id, purpose=purpose, digest=token_digest(raw),
                      credential_version=user.credential_version, expires_at=utcnow() + timedelta(seconds=seconds))
    db.add(token)
    await db.flush()
    route = {"verify": "verify-email", "reset": "reset-password", "reactivate": "reactivate"}[purpose]
    link = f"{settings.public_origin}/{route}#token={raw}"
    await queue_email(db, settings, user, f"Shanaya: {route.replace('-', ' ')}",
                      f"Open this link to continue: {link}\nIf you did not request this, ignore this email. The link expires and can be used once.",
                      token=token, expires=token.expires_at)
