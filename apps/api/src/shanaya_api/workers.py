"""Run explicitly alongside the API: python -m shanaya_api.workers [--once]."""
import argparse
import asyncio
import json
import logging
from datetime import timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from uuid import UUID

import aiosmtplib
from sqlalchemy import delete, select, update

from shanaya_api.auth.email import cipher
from shanaya_api.core.logging import configure_logging
from shanaya_api.core.resources import build_resources
from shanaya_api.core.settings import load_settings
from shanaya_api.db.models import (AccountDeletionRequest, AuthToken, EmailDeliveryLog, EmailOutbox,
    MembershipSubscription, OtpChallenge, PasswordResetAuthorization, PendingRegistration, ReleaseReminder, Session, User, utcnow)
from shanaya_api.email.service import _smtp_kwargs, classify_smtp_error
from shanaya_api.membership.service import ensure_subscription
from shanaya_api.runtime_settings import build_effective_settings

logger = logging.getLogger("shanaya_api.worker")


async def deliver(resources, settings, *, sender=aiosmtplib.send, batch_size=20):
    sent = 0
    # Each row has a bounded transaction and socket timeout. SKIP LOCKED permits
    # multiple workers; SMTP is at-least-once if a worker dies after delivery.
    for _ in range(min(batch_size, 100)):
        async with resources.sessions() as db, db.begin():
            eff_settings, _ = await build_effective_settings(settings, db)
            row = await db.scalar(select(EmailOutbox).where(EmailOutbox.next_attempt_at <= utcnow())
                                  .order_by(EmailOutbox.next_attempt_at, EmailOutbox.id).with_for_update(skip_locked=True).limit(1))
            if row is None:
                break
            if row.expires_at <= utcnow() or row.attempts >= 5:
                if row.reminder_id:
                    reminder = await db.get(ReleaseReminder, row.reminder_id)
                    if reminder:
                        reminder.status = "failed"
                        reminder.attempts = row.attempts
                if row.delivery_log_id:
                    dlog = await db.get(EmailDeliveryLog, row.delivery_log_id)
                    if dlog and dlog.status == "queued":
                        dlog.status = "expired" if row.expires_at <= utcnow() else "failed"
                        dlog.failure_category = "expired_before_delivery" if row.expires_at <= utcnow() else "max_retries_exceeded"
                await db.delete(row)
                continue
            token = await db.get(AuthToken, row.token_id) if row.token_id else None
            if row.token_id and (token is None or token.revoked_at or token.consumed_at):
                await db.delete(row)
                continue
            dlog = await db.get(EmailDeliveryLog, row.delivery_log_id) if row.delivery_log_id else None
            chal_id = None
            try:
                value = json.loads(cipher(eff_settings).decrypt(row.encrypted_payload.encode()))
                chal_id = value.get("otp_challenge_id")
                message = EmailMessage()
                sender_name = (getattr(eff_settings, "smtp_from_name", None) or "Shanaya").strip()
                message["From"] = formataddr((sender_name, eff_settings.smtp_sender)) if sender_name else eff_settings.smtp_sender
                message["To"] = value["to"]
                message["Subject"] = value["subject"]
                domain = eff_settings.smtp_sender.split("@", 1)[1] if "@" in eff_settings.smtp_sender else "quietchat.in"
                msg_id = make_msgid(domain=domain)
                message["Message-ID"] = msg_id
                message.set_content(value.get("body", ""))
                if value.get("html"):
                    message.add_alternative(value["html"], subtype="html")
                smtp_kw = _smtp_kwargs(eff_settings)
                if sender is aiosmtplib.send:
                    await sender(message, **smtp_kw)
                else:
                    await sender(message, hostname=eff_settings.smtp_host, port=eff_settings.smtp_port,
                                 start_tls=eff_settings.smtp_start_tls, username=eff_settings.smtp_username,
                                 password=eff_settings.smtp_password.get_secret_value() if eff_settings.smtp_password else None,
                                 timeout=eff_settings.smtp_timeout)
                if row.reminder_id:
                    reminder = await db.get(ReleaseReminder, row.reminder_id)
                    if reminder:
                        reminder.status = "sent"
                        reminder.attempts = row.attempts + 1
                if dlog:
                    dlog.status = "accepted"
                    dlog.provider_message_id = msg_id
                    dlog.smtp_accepted_at = utcnow()
                    dlog.failure_category = None
                    dlog.failure_reason = None
                if chal_id:
                    await db.execute(
                        update(OtpChallenge)
                        .where(OtpChallenge.id == UUID(chal_id))
                        .values(delivery_status="accepted", failure_reason=None)
                    )
                await db.delete(row)
                sent += 1
            except Exception as exc:
                cat, reason, transient = classify_smtp_error(exc)
                # Never log SMTP responses, recipients or payloads.
                row.attempts += 1
                if dlog:
                    dlog.retry_count = row.attempts
                    dlog.last_retry_at = utcnow()
                    dlog.failure_category = cat
                    dlog.failure_reason = reason
                if not transient or row.attempts >= 5:
                    if dlog:
                        dlog.status = "failed"
                    if chal_id:
                        await db.execute(
                            update(OtpChallenge)
                            .where(OtpChallenge.id == UUID(chal_id))
                            .values(delivery_status="failed", failure_reason=reason[:255])
                        )
                    if row.reminder_id:
                        reminder = await db.get(ReleaseReminder, row.reminder_id)
                        if reminder:
                            reminder.status = "failed"
                            reminder.attempts = row.attempts
                    await db.delete(row)
                else:
                    row.next_attempt_at = utcnow() + timedelta(seconds=min(3600, 30 * 2 ** (row.attempts - 1)))
                    if row.reminder_id:
                        reminder = await db.get(ReleaseReminder, row.reminder_id)
                        if reminder:
                            reminder.attempts = row.attempts
                logger.warning("email.delivery_exhausted" if row.attempts >= 5 else "email.delivery_failed")
    return sent


async def cleanup(resources, settings):
    now = utcnow()
    cutoff = now - timedelta(days=settings.security_metadata_retention_days)
    purged = 0
    async with resources.sessions() as db, db.begin():
        users = (await db.scalars(select(User).where(User.status == "deletion_pending").with_for_update(skip_locked=True).limit(100))).all()
        for user in users:
            await db.execute(
                update(AccountDeletionRequest)
                .where(AccountDeletionRequest.user_id == user.id, AccountDeletionRequest.status == "pending")
                .values(user_id=None, status="completed", completed_at=now)
            )
            await db.delete(user)
            purged += 1
        # Pending registrations are not retained indefinitely; live verification
        # tokens preserve a pending account until the link expires.
        pending = (await db.scalars(select(User).where(User.status == "pending_verification", User.created_at < now - timedelta(days=1),
                   ~select(AuthToken.id).where(AuthToken.user_id == User.id, AuthToken.expires_at > now,
                     AuthToken.revoked_at.is_(None), AuthToken.consumed_at.is_(None)).exists()).with_for_update(skip_locked=True).limit(100))).all()
        for user in pending:
            await db.delete(user)
        await db.execute(delete(Session).where((Session.kind == "preauth") & (Session.expires_at < now)))
        await db.execute(delete(Session).where((Session.expires_at < cutoff) | (Session.revoked_at < cutoff)))
        await db.execute(delete(AuthToken).where(AuthToken.expires_at < cutoff))
        await db.execute(delete(PendingRegistration).where(PendingRegistration.expires_at < now, PendingRegistration.completed_at.is_(None)))
        await db.execute(delete(OtpChallenge).where(OtpChallenge.expires_at < cutoff))
        await db.execute(delete(PasswordResetAuthorization).where(PasswordResetAuthorization.expires_at < cutoff))
        await db.execute(delete(AccountDeletionRequest).where(AccountDeletionRequest.expires_at <= now))
        expired_reminders = (await db.scalars(select(EmailOutbox.reminder_id).where(
            EmailOutbox.reminder_id.is_not(None), EmailOutbox.expires_at < now
        ).with_for_update(skip_locked=True))).all()
        for reminder_id in expired_reminders:
            reminder = await db.get(ReleaseReminder, reminder_id)
            if reminder:
                reminder.status = "failed"
        await db.execute(delete(EmailOutbox).where(EmailOutbox.expires_at < now))
    return purged


async def expire_memberships(resources, *, batch_size=100):
    now = utcnow()
    expired = 0
    async with resources.sessions() as db, db.begin():
        rows = (await db.scalars(select(MembershipSubscription).where(
            MembershipSubscription.plan_code != "free",
            MembershipSubscription.current_period_end <= now,
        ).order_by(MembershipSubscription.current_period_end)
          .with_for_update(skip_locked=True).limit(min(batch_size, 500)))).all()
        for subscription in rows:
            await ensure_subscription(db, subscription.user_id)
            expired += 1
    return expired


async def _run_job_step(name: str, coro, *, raise_on_error: bool = False) -> None:
    try:
        await coro
    except Exception as exc:
        logger.error("worker.step_failed", extra={"step": name, "error": str(exc)})
        if raise_on_error:
            raise


async def run(once=False):
    settings = load_settings()
    cipher(settings)  # Require a configured key before starting the worker.
    resources = build_resources(settings)
    try:
        while True:
            try:
                from shanaya_api.catalog_jobs import schedule_release_reminders
                from shanaya_api.discover_daily import maybe_run_daily_discover_job, maybe_run_daily_discover_likes_job
                from shanaya_api.generations.service import reap
                from shanaya_api.moments_daily import maybe_run_daily_moment_job
                from shanaya_api.private_memory.durable_queue import process_durable_memory_jobs

                steps = (
                    ("reap", reap(resources)),
                    ("expire_memberships", expire_memberships(resources)),
                    ("cleanup", cleanup(resources, settings)),
                    ("schedule_release_reminders", schedule_release_reminders(resources, settings)),
                    ("deliver", deliver(resources, settings)),
                    ("process_durable_memory_jobs", process_durable_memory_jobs(resources, settings, None)),
                    ("maybe_run_daily_discover_job", maybe_run_daily_discover_job(resources, settings)),
                    ("maybe_run_daily_discover_likes_job", maybe_run_daily_discover_likes_job(resources, settings)),
                    ("maybe_run_daily_moment_job", maybe_run_daily_moment_job(resources, settings)),
                )
                for step_name, step_coro in steps:
                    await _run_job_step(step_name, step_coro, raise_on_error=bool(once))
            except Exception as exc:
                import traceback
                print(f"DEBUG: WORKER STEP FAILED: {type(exc).__name__}: {exc}", flush=True)
                traceback.print_exc()
                logger.error("worker.cycle_failed")
                if once:
                    raise SystemExit(1) from None
            if once:
                return
            await asyncio.sleep(10)
    finally:
        await resources.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    configure_logging()
    asyncio.run(run(parser.parse_args().once))
