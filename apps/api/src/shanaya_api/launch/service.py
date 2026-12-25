"""Core service for Automatic Launch Management, state machine, timezone math, and image optimization."""
from __future__ import annotations

import base64
import io
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.core.settings import Settings
from shanaya_api.db.models import LaunchConfig, utcnow

MAX_LAUNCH_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_PIXEL_COUNT = 64_000_000
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}
DERIVATIVE_WIDTHS = (480, 768, 1080, 1440, 2048)

_HTML_TAG_RE = re.compile(r"<[^>]*>")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Short-lived in-process gate cache, strictly bounded by launch timestamp
_gate_cache: tuple[float, dict[str, Any]] | None = None


def invalidate_launch_gate_cache() -> None:
    global _gate_cache
    _gate_cache = None


def sanitize_plain_text(value: str | None, *, max_len: int = 240, default: str = "") -> str:
    cleaned = _HTML_TAG_RE.sub("", value or "")
    cleaned = _CONTROL_RE.sub("", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return default
    return cleaned[:max_len]


def resolve_utc_datetime(launch_date: str, launch_time: str, tz_name: str) -> datetime:
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ApiError(422, "invalid_timezone", f"Unsupported IANA timezone: {tz_name}") from exc

    if not re.match(r"^\d{4}-\d{2}-\d{2}$", (launch_date or "").strip()):
        raise ApiError(422, "invalid_launch_date", "Launch date must be in YYYY-MM-DD format.")
    if not re.match(r"^\d{2}:\d{2}(:\d{2})?$", (launch_time or "").strip()):
        raise ApiError(422, "invalid_launch_time", "Launch time must be in HH:MM format.")

    time_part = launch_time.strip()
    if len(time_part) == 5:
        time_part = f"{time_part}:00"
    try:
        local_dt = datetime.fromisoformat(f"{launch_date.strip()}T{time_part}").replace(tzinfo=tz)
    except ValueError as exc:
        raise ApiError(422, "invalid_launch_datetime", "Invalid launch date or time.") from exc
    return local_dt.astimezone(timezone.utc)


def default_launch_datetime_utc(settings: Settings) -> datetime:
    try:
        dt = datetime.fromisoformat(settings.launch_default_timestamp)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(settings.launch_default_timezone))
        return dt.astimezone(timezone.utc)
    except Exception:
        return resolve_utc_datetime(
            settings.launch_default_date,
            settings.launch_default_time,
            settings.launch_default_timezone,
        )


def default_draft_payload(settings: Settings) -> dict[str, Any]:
    return {
        "enabled": False,
        "launch_date": settings.launch_default_date,
        "launch_time": settings.launch_default_time,
        "display_timezone": settings.launch_default_timezone,
        "headline": "Something special is coming… ♡",
        "subtitle": "Bas thoda sa intezaar… 6 baje milte hain! ❤️",
        "secondary_text": "Your private world is almost here.",
        "countdown_enabled": True,
        "automatic_launch_enabled": True,
        "automatic_redirect_enabled": True,
        "text_alignment": "center",
        "overlay_opacity": 0.45,
        "image_storage_key": None,
        "image_metadata": {},
        "focal_point_x": 50.0,
        "focal_point_y": 50.0,
    }


def format_launch_label(dt_utc: datetime, tz_name: str, now_utc: datetime | None = None) -> str:
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    local_dt = dt_utc.astimezone(tz)
    now_local = (now_utc or utcnow()).astimezone(tz)
    tz_abbr = local_dt.tzname() or tz_name
    if tz_name == "Asia/Kolkata" and tz_abbr in ("+0530", "IST"):
        tz_abbr = "IST"
    time_str = local_dt.strftime("%-I:%M %p") if hasattr(local_dt, "strftime") else local_dt.strftime("%I:%M %p")
    # Portable %-I replacement for cross-platform consistency
    hour_12 = local_dt.hour % 12 or 12
    ampm = "AM" if local_dt.hour < 12 else "PM"
    time_str = f"{hour_12}:{local_dt.minute:02d} {ampm}"
    if local_dt.date() == now_local.date():
        return f"GOING LIVE TODAY AT {time_str} {tz_abbr}"
    date_str = local_dt.strftime("%d %b %Y").upper()
    return f"GOING LIVE ON {date_str} AT {time_str} {tz_abbr}"


async def get_or_create_launch_config(db: AsyncSession, settings: Settings) -> LaunchConfig:
    row = await db.scalar(select(LaunchConfig).where(LaunchConfig.config_key == "default"))
    if row is not None:
        return row
    dt_utc = default_launch_datetime_utc(settings)
    draft = default_draft_payload(settings)
    now = utcnow()
    row = LaunchConfig(
        id=uuid4(),
        config_key="default",
        enabled=False,
        status="draft",
        launch_datetime_utc=dt_utc,
        display_timezone=settings.launch_default_timezone,
        headline=draft["headline"],
        subtitle=draft["subtitle"],
        secondary_text=draft["secondary_text"],
        countdown_enabled=True,
        automatic_launch_enabled=True,
        automatic_redirect_enabled=True,
        text_alignment="center",
        overlay_opacity=0.45,
        image_storage_key=None,
        image_metadata={},
        focal_point_x=50.0,
        focal_point_y=50.0,
        draft_config=draft,
        draft_version=1,
        published_version=0,
        updated_at=now,
    )
    db.add(row)
    await db.flush()
    return row


def compute_effective_state(row: LaunchConfig, now: datetime) -> dict[str, Any]:
    """Derive deterministic launch gate state from persisted config + authoritative server time."""
    if row.emergency_closed:
        return {
            "status": "emergency_closed",
            "launched": False,
            "public_available": False,
            "gate_active": True,
            "next_action": "Admin emergency re-open required",
            "auto_released_now": False,
        }

    if row.launch_completed_at is not None:
        return {
            "status": "live",
            "launched": True,
            "public_available": True,
            "gate_active": False,
            "next_action": "None — launch completed",
            "auto_released_now": False,
        }

    if not row.enabled or row.published_version == 0:
        return {
            "status": "draft" if row.published_version == 0 else "scheduled",
            "launched": False,
            "public_available": True,
            "gate_active": False,
            "next_action": "Enable & publish launch gate to activate prelaunch" if row.published_version == 0 else "Gate disabled — app is publicly accessible",
            "auto_released_now": False,
        }

    if row.automatic_launch_enabled and now >= row.launch_datetime_utc:
        return {
            "status": "live",
            "launched": True,
            "public_available": True,
            "gate_active": False,
            "next_action": "None — automatic release triggered",
            "auto_released_now": True,
        }

    return {
        "status": "prelaunch_active",
        "launched": False,
        "public_available": False,
        "gate_active": True,
        "next_action": (
            f"Automatic release at {row.launch_datetime_utc.isoformat()}"
            if row.automatic_launch_enabled
            else "Manual admin release required (automatic launch disabled)"
        ),
        "auto_released_now": False,
    }


def _image_urls_for(storage_key: str | None, metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not storage_key:
        return {"master_url": None, "variants": {}, "blur_data_url": None}
    meta = metadata or {}
    variants_map: dict[str, str] = {}
    for w_str, fname in (meta.get("variants") or {}).items():
        variants_map[str(w_str)] = f"/api/v1/public/launch-media/{storage_key}/{fname}"
    master_fname = meta.get("master_file") or "master.webp"
    return {
        "master_url": f"/api/v1/public/launch-media/{storage_key}/{master_fname}",
        "variants": variants_map,
        "blur_data_url": meta.get("blur_data_url"),
    }


def build_public_launch_payload(row: LaunchConfig, now: datetime) -> dict[str, Any]:
    state = compute_effective_state(row, now)
    media = _image_urls_for(row.image_storage_key, row.image_metadata)
    return {
        "launchAt": row.launch_datetime_utc.isoformat(),
        "serverNow": now.isoformat(),
        "displayTimezone": row.display_timezone,
        "launched": state["launched"],
        "publicAvailable": state["public_available"],
        "status": state["status"],
        "countdownEnabled": bool(row.countdown_enabled),
        "automaticRedirectEnabled": bool(row.automatic_redirect_enabled),
        "headline": row.headline,
        "subtitle": row.subtitle,
        "secondaryText": row.secondary_text,
        "launchTimeLabel": format_launch_label(row.launch_datetime_utc, row.display_timezone, now),
        "textAlignment": row.text_alignment,
        "overlayOpacity": float(row.overlay_opacity),
        "focalPointX": float(row.focal_point_x),
        "focalPointY": float(row.focal_point_y),
        "imageUrl": media["master_url"],
        "imageVariants": media["variants"],
        "imageWidth": (row.image_metadata or {}).get("width"),
        "imageHeight": (row.image_metadata or {}).get("height"),
        "blurDataUrl": media["blur_data_url"],
        "publishedVersion": row.published_version,
    }


def build_admin_launch_payload(row: LaunchConfig, now: datetime) -> dict[str, Any]:
    state = compute_effective_state(row, now)
    draft = dict(row.draft_config or {})
    draft_media = _image_urls_for(draft.get("image_storage_key"), draft.get("image_metadata"))
    pub_media = _image_urls_for(row.image_storage_key, row.image_metadata)
    remaining_seconds = max(0, int((row.launch_datetime_utc - now).total_seconds()))
    return {
        "id": str(row.id),
        "status": state["status"],
        "launched": state["launched"],
        "public_available": state["public_available"],
        "gate_active": state["gate_active"],
        "next_action": state["next_action"],
        "server_now": now.isoformat(),
        "remaining_seconds": remaining_seconds,
        "published": {
            "enabled": row.enabled,
            "launch_datetime_utc": row.launch_datetime_utc.isoformat(),
            "display_timezone": row.display_timezone,
            "launch_time_label": format_launch_label(row.launch_datetime_utc, row.display_timezone, now),
            "headline": row.headline,
            "subtitle": row.subtitle,
            "secondary_text": row.secondary_text,
            "countdown_enabled": row.countdown_enabled,
            "automatic_launch_enabled": row.automatic_launch_enabled,
            "automatic_redirect_enabled": row.automatic_redirect_enabled,
            "text_alignment": row.text_alignment,
            "overlay_opacity": row.overlay_opacity,
            "image_storage_key": row.image_storage_key,
            "image_metadata": row.image_metadata or {},
            "image_url": pub_media["master_url"],
            "image_variants": pub_media["variants"],
            "blur_data_url": pub_media["blur_data_url"],
            "focal_point_x": row.focal_point_x,
            "focal_point_y": row.focal_point_y,
            "published_version": row.published_version,
            "published_at": row.published_at.isoformat() if row.published_at else None,
            "published_by": row.published_by,
            "launch_completed_at": row.launch_completed_at.isoformat() if row.launch_completed_at else None,
        },
        "draft": {
            **draft,
            "image_url": draft_media["master_url"],
            "image_variants": draft_media["variants"],
            "blur_data_url": draft_media["blur_data_url"],
            "draft_version": row.draft_version,
        },
        "emergency_closed": row.emergency_closed,
        "emergency_reason": row.emergency_reason,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "updated_by": row.updated_by,
    }


async def get_cached_gate_status(db: AsyncSession, settings: Settings, *, now: datetime | None = None) -> dict[str, Any]:
    """Fast gate lookup for middleware, strictly bounded by launch_datetime_utc."""
    global _gate_cache
    current_mono = time.monotonic()
    if now is None and _gate_cache is not None:
        expires_mono, cached = _gate_cache
        if current_mono < expires_mono:
            return cached

    actual_now = now or utcnow()
    row = await get_or_create_launch_config(db, settings)
    state = compute_effective_state(row, actual_now)
    if state["auto_released_now"] and row.launch_completed_at is None:
        row.launch_completed_at = actual_now
        row.status = "live"
        row.updated_at = actual_now
        await db.commit()

    payload = build_public_launch_payload(row, actual_now)
    if now is None:
        ttl = 2.0
        if not state["public_available"] and row.automatic_launch_enabled:
            secs_left = max(0.0, (row.launch_datetime_utc - actual_now).total_seconds())
            ttl = min(2.0, secs_left)
        _gate_cache = (current_mono + ttl, payload)
    return payload


async def process_and_store_launch_image(media_root: Path, file: UploadFile) -> tuple[str, dict[str, Any]]:
    """Validate uploaded image bytes with Pillow, strip EXIF, generate responsive WebP variants."""
    data = await file.read()
    if not data:
        raise ApiError(422, "empty_upload", "Uploaded image file is empty.")
    if len(data) > MAX_LAUNCH_IMAGE_BYTES:
        raise ApiError(413, "file_too_large", "Launch image must be 10 MB or smaller.")

    try:
        with Image.open(io.BytesIO(data)) as verify_img:
            verify_img.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ApiError(422, "invalid_image", "Uploaded file is not a valid JPG, PNG, or WebP image.") from exc

    try:
        with Image.open(io.BytesIO(data)) as raw_img:
            orig_format = (raw_img.format or "").upper()
            if orig_format not in ALLOWED_PIL_FORMATS:
                raise ApiError(422, "unsupported_image_format", "Only JPG, PNG, and WebP images are supported.")
            img = ImageOps.exif_transpose(raw_img)
            orig_w, orig_h = img.size
            if orig_w < 64 or orig_h < 64:
                raise ApiError(422, "image_too_small", "Image dimensions must be at least 64 × 64 pixels.")
            if orig_w * orig_h > MAX_PIXEL_COUNT:
                raise ApiError(422, "image_too_large", "Image pixel count exceeds 64 megapixels.")

            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

            asset_key = f"launch-{uuid4().hex[:16]}"
            asset_dir = (media_root / "launch" / asset_key).resolve()
            asset_dir.mkdir(parents=True, exist_ok=True)

            # Save master WebP (capped at 2048px on longest edge if larger, never upscaled)
            master = img.copy()
            if max(orig_w, orig_h) > 2048:
                master.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            master_path = asset_dir / "master.webp"
            master.save(master_path, format="WEBP", quality=90, method=6)
            master_w, master_h = master.size

            variants: dict[str, str] = {}
            for target_w in DERIVATIVE_WIDTHS:
                if target_w <= orig_w:
                    ratio = target_w / orig_w
                    target_h = max(1, round(orig_h * ratio))
                    resized = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
                    fname = f"{target_w}.webp"
                    resized.save(asset_dir / fname, format="WEBP", quality=84, method=5)
                    variants[str(target_w)] = fname

            # Tiny blur placeholder (32px) for instant zero-CLS background
            blur_img = img.copy()
            blur_img.thumbnail((32, 32), Image.Resampling.BILINEAR)
            blur_buf = io.BytesIO()
            blur_img.save(blur_buf, format="WEBP", quality=50)
            blur_data_url = f"data:image/webp;base64,{base64.b64encode(blur_buf.getvalue()).decode('ascii')}"
    except ApiError:
        raise
    except Exception as exc:
        raise ApiError(422, "image_processing_failed", "Could not process the uploaded image.") from exc

    aspect_ratio = round(orig_w / orig_h, 3)
    warnings: list[str] = []
    if abs(aspect_ratio - 1.0) > 0.08:
        warnings.append(
            f"Image aspect ratio is {orig_w}×{orig_h} (non-square). It will be framed with contained scaling and background extension."
        )
    if min(orig_w, orig_h) < 1024:
        warnings.append(
            f"Image resolution ({orig_w}×{orig_h}) is below the recommended 2048×2048 px."
        )

    metadata: dict[str, Any] = {
        "width": orig_w,
        "height": orig_h,
        "master_width": master_w,
        "master_height": master_h,
        "original_format": orig_format.lower(),
        "size_bytes": len(data),
        "aspect_ratio": aspect_ratio,
        "variants": variants,
        "master_file": "master.webp",
        "blur_data_url": blur_data_url,
        "warning": " ".join(warnings) if warnings else None,
    }
    return asset_key, metadata


def delete_launch_asset(media_root: Path, asset_key: str | None) -> None:
    if not asset_key or not re.match(r"^launch-[a-f0-9]{16}$", asset_key):
        return
    target = (media_root / "launch" / asset_key).resolve()
    root = (media_root / "launch").resolve()
    if target.is_dir() and root in target.parents:
        shutil.rmtree(target, ignore_errors=True)
