"""Business logic, validation, targeting, and analytics for Promotional OfferWall & Popups."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    PromotionalOffer,
    PromotionalPopup,
    PromotionAnalyticsEvent,
    utcnow,
)

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_CREATIVE_BYTES = 10 * 1024 * 1024  # 10 MB

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{1,78}[a-z0-9]$")


def validate_cta_url(url: str) -> str:
    """Allow only safe relative app routes or https:// URLs."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise ApiError(422, "invalid_cta_url", "CTA destination URL is required.")
    if cleaned.startswith("/") and not cleaned.startswith("//"):
        return cleaned
    parsed = urlsplit(cleaned)
    if parsed.scheme == "https" and parsed.netloc:
        return cleaned
    raise ApiError(
        422,
        "invalid_cta_url",
        "CTA destination must be a relative app path (e.g. /credits) or an https:// URL.",
    )


def validate_schedule(starts_at: datetime | None, ends_at: datetime | None) -> None:
    if starts_at is not None and ends_at is not None and ends_at <= starts_at:
        raise ApiError(422, "invalid_schedule", "End timestamp must be after start timestamp.")


def normalize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (raw or "").strip().lower()).strip("-")
    if len(slug) < 3:
        slug = f"offer-{uuid4().hex[:8]}"
    slug = slug[:80].strip("-")
    if not _SLUG_RE.match(slug):
        slug = f"offer-{uuid4().hex[:8]}"
    return slug


def is_within_schedule(starts_at: datetime | None, ends_at: datetime | None, now: datetime) -> bool:
    if starts_at is not None and starts_at > now:
        return False
    if ends_at is not None and ends_at <= now:
        return False
    return True


def effective_offer_status(offer: PromotionalOffer, now: datetime) -> str:
    if offer.status in ("draft", "paused", "archived"):
        return offer.status
    if offer.ends_at is not None and offer.ends_at <= now:
        return "expired"
    if offer.status == "scheduled" and offer.starts_at is not None and offer.starts_at > now:
        return "scheduled"
    if offer.starts_at is not None and offer.starts_at > now:
        return "scheduled"
    return "published"


def effective_popup_status(popup: PromotionalPopup, now: datetime) -> str:
    if popup.status in ("draft", "paused", "expired"):
        return popup.status
    if popup.ends_at is not None and popup.ends_at <= now:
        return "expired"
    if popup.starts_at is not None and popup.starts_at > now:
        return "scheduled"
    return "active"


def audience_matches(audience: str, *, is_authenticated: bool, is_paid: bool) -> bool:
    if audience == "all":
        return True
    if audience == "guest":
        return not is_authenticated
    if audience == "authenticated":
        return is_authenticated
    if audience == "free":
        return (not is_authenticated) or (not is_paid)
    if audience == "paid":
        return is_authenticated and is_paid
    return False


def page_matches(targets: list[str] | None, page_path: str) -> bool:
    if not targets or "*" in targets:
        return True
    norm_page = "/" + (page_path or "/").strip().lstrip("/")
    for raw in targets:
        t = "/" + (raw or "").strip().lstrip("/")
        if t == "/*" or t == norm_page or norm_page.startswith(t.rstrip("/") + "/"):
            return True
    return False


def device_matches(device_target: str, device_type: str) -> bool:
    if device_target == "all":
        return True
    return device_target == device_type


def hash_viewer_key(raw_key: str) -> str:
    return hashlib.sha256((raw_key or "anonymous").encode("utf-8")).hexdigest()


async def save_promotion_creative(media_root: Path, file: UploadFile) -> tuple[str, str]:
    """Validate and save an uploaded creative image under <media_root>/promotions/."""
    filename = file.filename or "creative.png"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ApiError(422, "invalid_media_type", "Only PNG, JPG, JPEG, and WEBP images are supported.")
    data = await file.read()
    if not data:
        raise ApiError(422, "empty_upload", "Uploaded image file is empty.")
    if len(data) > MAX_CREATIVE_BYTES:
        raise ApiError(413, "file_too_large", "Image creative must be 10 MB or smaller.")

    target_dir = (media_root / "promotions").resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    key = f"promo-{uuid4().hex}{ext}"
    (target_dir / key).write_bytes(data)
    content_type = file.content_type or ("image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg")
    return key, content_type


async def record_promotion_event(
    db: AsyncSession,
    *,
    entity_type: str,
    entity_id: UUID,
    event_type: str,
    viewer_key: str,
    is_authenticated: bool,
    device_type: str,
    page_path: str,
) -> None:
    db.add(
        PromotionAnalyticsEvent(
            entity_type=entity_type,
            entity_id=entity_id,
            event_type=event_type,
            viewer_key_hash=hash_viewer_key(viewer_key),
            is_authenticated=is_authenticated,
            device_type=device_type if device_type in ("desktop", "mobile", "tablet") else "desktop",
            page_path=(page_path or "/")[:120],
            created_at=utcnow(),
        )
    )


async def summarize_entity_analytics(
    db: AsyncSession,
    entity_type: str,
    entity_ids: list[UUID],
) -> dict[UUID, dict[str, Any]]:
    if not entity_ids:
        return {}
    rows = (
        await db.execute(
            select(
                PromotionAnalyticsEvent.entity_id,
                PromotionAnalyticsEvent.event_type,
                func.count(PromotionAnalyticsEvent.id),
                func.count(func.distinct(PromotionAnalyticsEvent.viewer_key_hash)),
            )
            .where(
                PromotionAnalyticsEvent.entity_type == entity_type,
                PromotionAnalyticsEvent.entity_id.in_(entity_ids),
            )
            .group_by(PromotionAnalyticsEvent.entity_id, PromotionAnalyticsEvent.event_type)
        )
    ).all()

    summary: dict[UUID, dict[str, Any]] = {
        eid: {"impressions": 0, "unique_viewers": 0, "clicks": 0, "dismissals": 0, "ctr_percent": 0.0}
        for eid in entity_ids
    }
    for eid, ev_type, cnt, uniq in rows:
        bucket = summary[eid]
        if ev_type == "impression":
            bucket["impressions"] = int(cnt)
            bucket["unique_viewers"] = int(uniq)
        elif ev_type == "click":
            bucket["clicks"] = int(cnt)
        elif ev_type == "dismiss":
            bucket["dismissals"] = int(cnt)
    for bucket in summary.values():
        imp = bucket["impressions"]
        bucket["ctr_percent"] = round((bucket["clicks"] / imp) * 100.0, 2) if imp > 0 else 0.0
    return summary
