"""Transactional promotional quota windows, reservations, and reconciliation."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.db.models import MonetizationReservation, MonetizationUsage, utcnow

ALL_FEATURES = ("chat", "image_requests", "moments_photos", "moments_videos", "content_packs")
MAX_QUOTA_LIMIT = 1_000_000


def compute_quota_window(
    period: str,
    *,
    now: datetime,
    timezone_name: str = "Asia/Kolkata",
) -> str:
    if period in ("campaign_lifetime", "unlimited"):
        return "lifetime"
    try:
        tz = ZoneInfo(timezone_name or "Asia/Kolkata")
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")
    local_dt = now.astimezone(tz)
    if period == "daily":
        return local_dt.strftime("%Y-%m-%d")
    if period == "weekly":
        iso = local_dt.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return "lifetime"


async def get_or_create_usage(
    db: AsyncSession,
    *,
    campaign_id: UUID,
    user_id: UUID,
    feature_key: str,
    quota_window: str,
    lock: bool = False,
) -> MonetizationUsage:
    stmt = select(MonetizationUsage).where(
        MonetizationUsage.campaign_id == campaign_id,
        MonetizationUsage.user_id == user_id,
        MonetizationUsage.feature_key == feature_key,
        MonetizationUsage.quota_window == quota_window,
    )
    if lock:
        stmt = stmt.with_for_update()
    row = await db.scalar(stmt)
    if row is None:
        row = MonetizationUsage(
            id=uuid4(),
            campaign_id=campaign_id,
            user_id=user_id,
            feature_key=feature_key,
            quota_window=quota_window,
            consumed_count=0,
            reserved_count=0,
            updated_at=utcnow(),
        )
        db.add(row)
        await db.flush()
        if lock:
            row = await db.scalar(stmt)
    return row


async def reserve_promotional_quota(
    db: AsyncSession,
    *,
    campaign_id: UUID,
    user_id: UUID,
    feature_key: str,
    quota_window: str,
    access_mode: str,
    quota_limit: int | None,
    idempotency_key: str,
    generation_id: UUID | None = None,
    credits_waived: int = 0,
) -> MonetizationReservation | None:
    """Atomically reserve promotional quota or unlimited access; returns None if quota exhausted."""
    existing = await db.scalar(
        select(MonetizationReservation)
        .where(MonetizationReservation.idempotency_key == idempotency_key)
        .with_for_update()
    )
    if existing is not None:
        return existing

    now = utcnow()
    if access_mode == "limited_free":
        usage = await get_or_create_usage(
            db,
            campaign_id=campaign_id,
            user_id=user_id,
            feature_key=feature_key,
            quota_window=quota_window,
            lock=True,
        )
        limit_val = max(0, int(quota_limit or 0))
        if usage.consumed_count + usage.reserved_count >= limit_val:
            return None
        usage.reserved_count += 1
        usage.updated_at = now

    res = MonetizationReservation(
        id=uuid4(),
        campaign_id=campaign_id,
        user_id=user_id,
        feature_key=feature_key,
        quota_window=quota_window,
        idempotency_key=idempotency_key,
        generation_id=generation_id,
        access_mode=access_mode,
        status="reserved",
        credits_waived=credits_waived,
        created_at=now,
        updated_at=now,
    )
    db.add(res)
    await db.flush()
    return res


async def commit_promotional_reservation(
    db: AsyncSession,
    *,
    idempotency_key: str,
) -> MonetizationReservation | None:
    """Commit a reserved promotional turn on successful completion."""
    res = await db.scalar(
        select(MonetizationReservation)
        .where(MonetizationReservation.idempotency_key == idempotency_key)
        .with_for_update()
    )
    if res is None or res.status != "reserved":
        return res
    now = utcnow()
    if res.access_mode == "limited_free":
        usage = await get_or_create_usage(
            db,
            campaign_id=res.campaign_id,
            user_id=res.user_id,
            feature_key=res.feature_key,
            quota_window=res.quota_window,
            lock=True,
        )
        if usage.reserved_count > 0:
            usage.reserved_count -= 1
        usage.consumed_count += 1
        usage.updated_at = now
    elif res.access_mode == "unlimited_free":
        usage = await get_or_create_usage(
            db,
            campaign_id=res.campaign_id,
            user_id=res.user_id,
            feature_key=res.feature_key,
            quota_window=res.quota_window,
            lock=True,
        )
        usage.consumed_count += 1
        usage.updated_at = now
    res.status = "completed"
    res.updated_at = now
    return res


async def release_promotional_reservation(
    db: AsyncSession,
    *,
    idempotency_key: str,
) -> MonetizationReservation | None:
    """Idempotently release a reserved promotional turn on failure/cancellation."""
    res = await db.scalar(
        select(MonetizationReservation)
        .where(MonetizationReservation.idempotency_key == idempotency_key)
        .with_for_update()
    )
    if res is None or res.status != "reserved":
        return res
    now = utcnow()
    if res.access_mode == "limited_free":
        usage = await get_or_create_usage(
            db,
            campaign_id=res.campaign_id,
            user_id=res.user_id,
            feature_key=res.feature_key,
            quota_window=res.quota_window,
            lock=True,
        )
        if usage.reserved_count > 0:
            usage.reserved_count -= 1
        usage.updated_at = now
    res.status = "released"
    res.updated_at = now
    return res
