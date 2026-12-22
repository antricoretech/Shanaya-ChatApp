"""Durable reminder scheduling; SMTP delivery remains on the encrypted outbox."""
import logging
from sqlalchemy import or_, select

from shanaya_api.auth.email import queue_email
from shanaya_api.core.settings import Settings
from shanaya_api.db.models import Release, ReleaseReminder, User, utcnow

logger = logging.getLogger("shanaya_api.worker")


async def schedule_release_reminders(resources, settings: Settings, *, batch_size: int = 50) -> int:
    queued = 0
    for _ in range(min(max(1, batch_size), 100)):
        async with resources.sessions() as db, db.begin():
            reminder = await db.scalar(
                select(ReleaseReminder)
                .join(Release, Release.id == ReleaseReminder.release_id)
                .where(
                    ReleaseReminder.status == "pending",
                    or_(ReleaseReminder.due_at <= utcnow(), Release.status == "published"),
                )
                .order_by(ReleaseReminder.due_at, ReleaseReminder.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if reminder is None:
                break
            user = await db.get(User, reminder.owner_id)
            release = await db.get(Release, reminder.release_id)
            if user is None or user.status != "active" or release is None or release.status not in {"scheduled", "published"}:
                reminder.status = "failed"
                continue
            subject = f"Shanaya: {release.title} is here"
            body = (f"A release you asked to hear about is ready: {release.title}.\n\n"
                    f"{release.description}\n\nOpen Shanaya to explore it.")
            await queue_email(db, settings, user, subject, body, reminder_id=reminder.id)
            reminder.status = "queued"
            queued += 1
    return queued
