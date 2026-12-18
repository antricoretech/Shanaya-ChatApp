"""Run explicitly alongside the API: python -m shanaya_api.workers [--once]."""
import argparse
import asyncio
import json
import logging
from datetime import timedelta
from email.message import EmailMessage

import aiosmtplib
from sqlalchemy import delete, select, update

from shanaya_api.auth.email import cipher
from shanaya_api.core.logging import configure_logging
from shanaya_api.core.resources import build_resources
from shanaya_api.core.settings import load_settings
from shanaya_api.db.models import (AccountDeletionRequest, AuthToken, EmailOutbox,
    MembershipSubscription, ReleaseReminder, Session, User, utcnow)
from shanaya_api.membership.service import ensure_subscription

logger = logging.getLogger("shanaya_api.worker")


async def deliver(resources, settings, *, sender=aiosmtplib.send, batch_size=20):
    sent = 0
    # Each row has a bounded transaction and socket timeout. SKIP LOCKED permits
    # multiple workers; SMTP is at-least-once if a worker dies after delivery.
    for _ in range(min(batch_size, 100)):
        async with resources.sessions() as db, db.begin():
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
                await db.delete(row)
                continue
            token = await db.get(AuthToken, row.token_id) if row.token_id else None
            if row.token_id and (token is None or token.revoked_at or token.consumed_at):
                await db.delete(row)
                continue
            try:
                value = json.loads(cipher(settings).decrypt(row.encrypted_payload.encode()))
                message = EmailMessage()
                message["From"], message["To"], message["Subject"] = settings.smtp_sender, value["to"], value["subject"]
                message.set_content(value["body"])
                await sender(message, hostname=settings.smtp_host, port=settings.smtp_port,
                             start_tls=settings.smtp_start_tls, username=settings.smtp_username,
                             password=settings.smtp_password.get_secret_value() if settings.smtp_password else None,
                             timeout=settings.smtp_timeout)
                if row.reminder_id:
                    reminder = await db.get(ReleaseReminder, row.reminder_id)
                    if reminder:
                        reminder.status = "sent"
                        reminder.attempts = row.attempts + 1
                await db.delete(row)
                sent += 1
            except Exception as exc:
                import traceback
                print(f"DEBUG: DELIVER FAILED: {type(exc).__name__}: {exc}", flush=True)
                traceback.print_exc()
                # Never log SMTP responses, recipients or payloads.
                row.attempts += 1
                if row.attempts >= 5:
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
