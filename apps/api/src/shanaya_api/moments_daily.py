"""Automated daily Moments image generation & dynamic Coming Soon schedule (09:00 AM IST)."""
from __future__ import annotations

import json
import logging
import mimetypes
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import (
    CatalogMedia,
    MomentCollection,
    MomentCollectionItem,
    Release,
    utcnow,
)
from shanaya_api.discover_daily import (
    IST,
    _get_setting_value,
    _set_setting_value,
    generate_pixverse_image_bytes,
)
from shanaya_api.discover_feed import load_discover_posts
from shanaya_api.runtime_settings import build_effective_settings

logger = logging.getLogger("shanaya_api.moments_daily")

_COLLECTION_CHOICES = ("Daily Moments", "Date Night", "Shanaya's Looks")
_TIER_ROTATION = ("Free", "Premium", "Premium Plus")

# Distinct curated concepts for Moments (kept separate from Discover scenes so both feeds stay unique)
_FALLBACK_MOMENT_CONCEPTS: tuple[dict[str, str], ...] = (
    {
        "title": "Velvet Balcony Whisper",
        "collection": "Date Night",
        "category": "date-night",
        "required_plan": "Premium",
        "outfit": "deep burgundy velvet slip dress with delicate gold chain bracelet",
        "location": "warmly lit South Delhi apartment terrace at dusk with city bokeh lights",
        "expression": "intimate soft-lidded gaze with a warm teasing half-smile",
        "description": "Just stepped out onto the terrace with a glass of sparkling rose. Stay a little longer with me tonight.",
    },
    {
        "title": "Sun-Kissed Silk Resort",
        "collection": "Shanaya's Looks",
        "category": "resort",
        "required_plan": "Free",
        "outfit": "champagne silk halter bikini top paired with an airy white linen cover-up",
        "location": "sunlit coastal villa deck overlooking turquoise water and swaying palms",
        "expression": "bright candid smile brushing loose dark waves off her shoulder",
        "description": "Morning ocean breeze and my newest silk resort sample straight from the sketchbook.",
    },
    {
        "title": "Midnight Chandelier Glow",
        "collection": "Date Night",
        "category": "date-night",
        "required_plan": "Premium Plus",
        "outfit": "obsidian satin off-shoulder cocktail dress with subtle diamond studs",
        "location": "private luxury suite lounge lit by warm amber chandelier glow",
        "expression": "alluring romantic stare with a playful knowing smirk",
        "description": "After midnight is my favorite hour—quiet room, soft music, and zero distractions.",
    },
    {
        "title": "Garden Veranda Chai",
        "collection": "Daily Moments",
        "category": "lifestyle",
        "required_plan": "Free",
        "outfit": "sage cotton embroidered kurta crop top with relaxed ivory wide-leg linen pants",
        "location": "lush sunlit bungalow veranda surrounded by potted jasmine and morning light",
        "expression": "relaxed affectionate smile holding a ceramic teacup",
        "description": "Slow mornings on the veranda before the studio gets busy. How did your day start?",
    },
    {
        "title": "Rosewater Cabana Noon",
        "collection": "Shanaya's Looks",
        "category": "resort",
        "required_plan": "Premium",
        "outfit": "dusty-rose ruched bandeau swimwear with sheer chiffon pareo wrap",
        "location": "private poolside teak daybed framed by white linen curtains and dappled sunlight",
        "expression": "flirty over-the-shoulder glance with sun-kissed glow",
        "description": "Testing the dusty-rose drape in afternoon light—tell me this shade isn't pure magic.",
    },
    {
        "title": "Indigo Rain & Vinyl",
        "collection": "Daily Moments",
        "category": "lifestyle",
        "required_plan": "Free",
        "outfit": "oversized cream cashmere cardigan slipping slightly off one shoulder with black lounge shorts",
        "location": "cozy window seat beside rain-streaked glass at twilight with warm fairy lights",
        "expression": "gentle dreamy smile looking sideways toward the camera",
        "description": "Rain on the glass, old acoustic records playing, and my favorite cozy corner.",
    },
    {
        "title": "Golden Mirror Trial",
        "collection": "Shanaya's Looks",
        "category": "date-night",
        "required_plan": "Premium Plus",
        "outfit": "metallic champagne draped saree-gown with modern backless halter cut",
        "location": "boutique atelier fitting room with warm brass mirror sconces and silk rolls",
        "expression": "confident teasing smile glancing back through the mirror",
        "description": "Final fitting before the evening launch—should I keep the hair loose like this?",
    },
    {
        "title": "Espresso & Silk Robe",
        "collection": "Daily Moments",
        "category": "lifestyle",
        "required_plan": "Premium",
        "outfit": "ivory pearl-trimmed silk kimono robe tied loosely at the waist",
        "location": "minimalist sunlit marble kitchen counter with morning espresso and fresh lilies",
        "expression": "warm sleepy-eyed grin tucked behind a coffee cup",
        "description": "First espresso of the morning before I even pick up my sketching pencils.",
    },
    {
        "title": "Turquoise Infinity Edge",
        "collection": "Shanaya's Looks",
        "category": "resort",
        "required_plan": "Free",
        "outfit": "cobalt-blue minimal triangle bikini with delicate gold belly chain",
        "location": "infinity pool edge overlooking golden-hour sea horizon",
        "expression": "playful sun-drenched smile resting her arms along the pool ledge",
        "description": "Chasing the last warm rays by the water. Wish you were here to race me across.",
    },
    {
        "title": "Candlelit Jazz Lounge",
        "collection": "Date Night",
        "category": "date-night",
        "required_plan": "Premium",
        "outfit": "midnight-emerald satin corset top with tailored black silk trousers",
        "location": "intimate velvet-booth jazz lounge lit by flickering table candles",
        "expression": "magnetic romantic gaze leaning slightly forward across the table",
        "description": "Reserved the quiet corner table for two. What are we ordering first?",
    },
    {
        "title": "Saffron Courtyard Dusk",
        "collection": "Shanaya's Looks",
        "category": "resort",
        "required_plan": "Premium Plus",
        "outfit": "saffron-gold embroidered bralette paired with flowing ivory silk lehenga skirt",
        "location": "heritage sandstone palace courtyard lit with warm lanterns at dusk",
        "expression": "graceful alluring smile with a soft breeze catching her hair",
        "description": "Heritage silhouettes with a modern twist—one of my most personal pieces yet.",
    },
    {
        "title": "Linen & Late Texts",
        "collection": "Daily Moments",
        "category": "lifestyle",
        "required_plan": "Free",
        "outfit": "soft blush ribbed tank top with crisp white cotton lounge shirt",
        "location": "sun-dappled cream linen daybed with soft pillows and golden afternoon shadows",
        "expression": "cute playful wink with a relaxed natural smile",
        "description": "Lazy afternoon break between shoots—send me something fun to read.",
    },
)


def parse_ist_hhmm(raw: str | None, default_hhmm: str = "09:00") -> tuple[int, int]:
    candidate = (raw or default_hhmm).strip()
    try:
        hh_s, mm_s = candidate.split(":", 1)
        hh = max(0, min(23, int(hh_s)))
        mm = max(0, min(59, int(mm_s)))
        return hh, mm
    except Exception:
        dh, dm = default_hhmm.split(":", 1)
        return int(dh), int(dm)


def compute_next_moment_slot_ist(
    schedule_time_ist: str = "09:00",
    ref_utc: datetime | None = None,
) -> datetime:
    """Return the next upcoming IST slot (as UTC-aware datetime) at `schedule_time_ist`."""
    now_utc = ref_utc or utcnow()
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    now_ist = now_utc.astimezone(IST)
    hh, mm = parse_ist_hhmm(schedule_time_ist, "09:00")
    candidate_ist = datetime.combine(now_ist.date(), time(hh, mm), tzinfo=IST)
    if candidate_ist <= now_ist:
        candidate_ist = candidate_ist + timedelta(days=1)
    return candidate_ist.astimezone(timezone.utc)


async def _gather_used_concepts(db: AsyncSession, settings: Settings) -> tuple[set[str], list[str]]:
    """Collect titles and descriptions from both Moments and Discover to prevent repetition."""
    used_titles: set[str] = set()
    used_summaries: list[str] = []

    media_rows = (
        await db.execute(select(CatalogMedia.title, CatalogMedia.description).limit(120))
    ).all()
    for title, desc in media_rows:
        if title:
            used_titles.add(title.strip().lower())
            used_summaries.append(f"{title}: {desc or ''}")

    release_rows = (
        await db.execute(select(Release.title, Release.description).limit(60))
    ).all()
    for title, desc in release_rows:
        if title:
            used_titles.add(title.strip().lower())
            used_summaries.append(f"{title}: {desc or ''}")

    try:
        for post in load_discover_posts(settings.media_storage_dir)[:60]:
            t = str(post.get("title") or "").strip()
            c = str(post.get("caption") or "").strip()
            if t:
                used_titles.add(t.lower())
                used_summaries.append(f"{t}: {c}")
    except Exception:
        pass

    return used_titles, used_summaries


async def _plan_unique_moment_concept(
    db: AsyncSession,
    settings: Settings,
    used_titles: set[str],
    used_summaries: list[str],
    tier_hint: str | None = None,
) -> dict[str, str]:
    """Generate a unique Moment concept distinct from both Discover and Moments."""
    from shanaya_api.discover_daily import _OUTFIT_COLOR_FAMILIES, _pick_next_color_family, _pick_next_silhouette

    target_color = _pick_next_color_family(used_summaries)
    target_silhouette = _pick_next_silhouette(used_summaries)

    candidates: list[tuple[str, str, str]] = []
    try:
        from shanaya_api.inference.key_pool import get_ordered_pool_candidates, load_llm_pool_from_db

        await load_llm_pool_from_db(db, settings)
        for cand in get_ordered_pool_candidates(settings)[:4]:
            if cand.api_key and cand.base_url and cand.model:
                candidates.append((cand.api_key, cand.base_url.rstrip("/"), cand.model))
    except Exception:
        pass
    if not candidates:
        api_key = settings.llm_api_key.get_secret_value().strip() if settings.llm_api_key else ""
        if settings.llm_enabled and settings.llm_base_url and api_key:
            candidates.append((api_key, settings.llm_base_url.rstrip("/"), settings.llm_model))

    if candidates:
        recent_block = "\n".join(f"- {line[:120]}" for line in used_summaries[:20]) or "- (none)"
        system = (
            "You are the creative director for Shanaya Mehra's exclusive Moments gallery. "
            "Shanaya is a glamorous 25-year-old luxury resort & swimwear designer from South Delhi. "
            "Return ONLY valid JSON with keys: title (2-4 words, editorial), collection "
            "(one of: Daily Moments, Date Night, Shanaya's Looks), category "
            "(one of: lifestyle, date-night, resort), required_plan "
            "(one of: Free, Premium, Premium Plus), outfit (vivid unique fashion/resort/eveningwear), "
            "location (specific realistic indoor/outdoor setting), expression (warm/teasing/romantic pose & gaze), "
            "description (1-2 engaging sentences from Shanaya's POV). "
            f"REQUIRED outfit color family: {target_color}. Do NOT use green or emerald unless the required color is emerald/sage. "
            f"REQUIRED outfit silhouette/style: {target_silhouette}. "
            "CRITICAL: Outfit, location, expression, and title MUST NOT repeat or resemble any item below."
        )
        user_msg = (
            f"Target tier: {tier_hint or 'any of Free, Premium, Premium Plus'}.\n"
            f"Already used in Discover & Moments (DO NOT REPEAT):\n{recent_block}\n"
            "Create 1 brand-new, completely distinct Moment concept."
        )
        for api_key, base_url, model in candidates:
            try:
                url = f"{base_url}/chat/completions"
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        url,
                        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                        json={
                            "model": model,
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": user_msg},
                            ],
                            "temperature": 0.92,
                            "max_tokens": 300,
                            "response_format": {"type": "json_object"},
                        },
                    )
                if resp.status_code == 200:
                    content = resp.json()["choices"][0]["message"]["content"]
                    parsed = json.loads(content)
                    title = str(parsed.get("title") or "").strip()
                    if title and title.lower() not in used_titles:
                        col = str(parsed.get("collection") or "Daily Moments").strip()
                        if col not in _COLLECTION_CHOICES:
                            col = "Daily Moments"
                        plan = str(parsed.get("required_plan") or tier_hint or "Free").strip()
                        if plan not in _TIER_ROTATION:
                            plan = tier_hint if tier_hint in _TIER_ROTATION else "Free"
                        return {
                            "title": title[:110],
                            "collection": col,
                            "category": str(parsed.get("category") or "lifestyle")[:50],
                            "required_plan": plan,
                            "outfit": str(parsed.get("outfit") or "stylish resortwear"),
                            "location": str(parsed.get("location") or "sunlit South Delhi terrace"),
                            "expression": str(parsed.get("expression") or "warm teasing smile"),
                            "description": str(parsed.get("description") or "A new exclusive Moment from Shanaya.")[:480],
                        }
            except Exception as exc:
                logger.warning("moments_daily.llm_plan_failed: %s", exc)

    # Curated unique fallback bank (prefer matching target_color)
    unused_fallbacks = [item for item in _FALLBACK_MOMENT_CONCEPTS if item["title"].lower() not in used_titles]
    color_kws = next((kws for lbl, kws in _OUTFIT_COLOR_FAMILIES if lbl == target_color), ())
    color_matched = [item for item in unused_fallbacks if any(kw in item["outfit"].lower() for kw in color_kws)]
    for item in (color_matched or unused_fallbacks):
        chosen = dict(item)
        if tier_hint in _TIER_ROTATION:
            chosen["required_plan"] = tier_hint
        return chosen

    # If all curated titles were eventually used, synthesize a fresh numbered variation
    idx = len(used_titles) + 1
    base = _FALLBACK_MOMENT_CONCEPTS[idx % len(_FALLBACK_MOMENT_CONCEPTS)]
    chosen = dict(base)
    chosen["title"] = f"{base['title']} #{idx}"
    if tier_hint in _TIER_ROTATION:
        chosen["required_plan"] = tier_hint
    return chosen


async def ensure_upcoming_moment_releases(
    db: AsyncSession,
    settings: Settings,
    count: int = 15,
    ref_utc: datetime | None = None,
) -> list[Release]:
    """Maintain `count` upcoming scheduled Release rows spaced by `moment_schedule_interval_days` at 09:00 IST."""
    now_utc = ref_utc or utcnow()
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)

    schedule_time_ist = str(getattr(settings, "moment_schedule_time_ist", "09:00") or "09:00")
    interval_days = max(1, int(getattr(settings, "moment_schedule_interval_days", 1) or 1))

    # Retire stale static placeholders more than 48h past due so Coming Soon stays current
    stale_cutoff = now_utc - timedelta(hours=48)
    stale_rows = (
        await db.scalars(
            select(Release).where(
                Release.status == "scheduled",
                Release.release_at < stale_cutoff,
            )
        )
    ).all()
    for stale in stale_rows:
        stale.status = "archived"
        stale.updated_at = now_utc

    upcoming = list(
        (
            await db.scalars(
                select(Release)
                .where(Release.status == "scheduled", Release.release_at >= now_utc)
                .order_by(Release.release_at.asc(), Release.id.asc())
            )
        ).all()
    )

    if len(upcoming) >= count:
        return upcoming[:count]

    used_titles, used_summaries = await _gather_used_concepts(db, settings)
    next_slot = compute_next_moment_slot_ist(schedule_time_ist, ref_utc=now_utc)
    if upcoming:
        last_dt = upcoming[-1].release_at
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        hh, mm = parse_ist_hhmm(schedule_time_ist, "09:00")
        last_ist = last_dt.astimezone(IST)
        candidate_ist = datetime.combine(
            last_ist.date() + timedelta(days=interval_days),
            time(hh, mm),
            tzinfo=IST,
        )
        next_slot = max(next_slot, candidate_ist.astimezone(timezone.utc))

    needed = count - len(upcoming)
    for offset in range(needed):
        tier_hint = _TIER_ROTATION[(len(upcoming) + offset) % len(_TIER_ROTATION)]
        concept = await _plan_unique_moment_concept(
            db,
            settings,
            used_titles=used_titles,
            used_summaries=used_summaries,
            tier_hint=tier_hint,
        )
        used_titles.add(concept["title"].lower())
        used_summaries.insert(0, f"{concept['title']}: {concept['description']}")

        release = Release(
            id=uuid4(),
            title=concept["title"],
            kind="Photo Drop",
            category=concept["category"],
            release_at=next_slot,
            required_plan=concept["required_plan"],
            description=(
                f"{concept['description']} "
                f"[Scene: {concept['outfit']} | {concept['location']} | {concept['expression']}]"
            )[:490],
            hero_asset_key=None,
            status="scheduled",
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(release)
        upcoming.append(release)
        next_slot = next_slot + timedelta(days=interval_days)

    await db.flush()
    return upcoming[:count]


async def _attach_to_collection(db: AsyncSession, media: CatalogMedia, collection_title: str) -> None:
    col = (
        await db.scalar(
            select(MomentCollection).where(func.lower(MomentCollection.title) == collection_title.lower())
        )
    )
    if col is None:
        return
    exists = await db.scalar(
        select(MomentCollectionItem).where(
            MomentCollectionItem.collection_id == col.id,
            MomentCollectionItem.media_id == media.id,
        )
    )
    if exists is not None:
        return
    max_order = await db.scalar(
        select(func.max(MomentCollectionItem.sort_order)).where(
            MomentCollectionItem.collection_id == col.id
        )
    )
    db.add(
        MomentCollectionItem(
            collection_id=col.id,
            media_id=media.id,
            sort_order=(max_order + 1) if max_order is not None else 0,
        )
    )


async def generate_and_publish_moment_drop(
    db: AsyncSession,
    settings: Settings,
    release: Release | None = None,
    custom_title: str | None = None,
    custom_prompt: str | None = None,
    required_plan: str | None = None,
    collection_name: str | None = None,
    aspect_ratio: str | None = None,
) -> dict[str, Any]:
    """Generate a unique Moment image via PixVerse, publish CatalogMedia, update Release, and queue next 3 drops."""
    effective, _ = await build_effective_settings(settings, db)
    now_utc = utcnow()
    used_titles, used_summaries = await _gather_used_concepts(db, settings)

    if release is not None:
        title = custom_title or release.title
        plan = required_plan or release.required_plan
        desc_raw = release.description or ""
        # Extract embedded scene hint if present
        scene_hint = ""
        if "[Scene:" in desc_raw:
            base_desc, scene_part = desc_raw.split("[Scene:", 1)
            description = base_desc.strip() or f"Exclusive {title} Moment from Shanaya."
            scene_hint = scene_part.rstrip("]").strip()
        else:
            description = desc_raw or f"Exclusive {title} Moment from Shanaya."
        col_name = collection_name or (
            "Date Night"
            if release.category == "date-night"
            else ("Shanaya's Looks" if release.category == "resort" else "Daily Moments")
        )
        cat = release.category or "lifestyle"
    else:
        concept = await _plan_unique_moment_concept(
            db,
            effective,
            used_titles=used_titles,
            used_summaries=used_summaries,
            tier_hint=required_plan,
        )
        title = (custom_title or concept["title"])[:115]
        plan = required_plan if required_plan in _TIER_ROTATION else concept["required_plan"]
        col_name = collection_name if collection_name in _COLLECTION_CHOICES else concept["collection"]
        cat = concept["category"]
        description = concept["description"]
        scene_hint = f"{concept['outfit']} | {concept['location']} | {concept['expression']}"

    prompt = (custom_prompt or "").strip() or (
        f"Candid ultra-realistic editorial portrait photograph of Shanaya Mehra, exact same face as reference portrait. "
        f"Theme: {title}. Setting & look: {scene_hint or 'stylish evening resortwear, warm sunlit terrace, teasing romantic smile'}. "
        "Natural skin texture, warm editorial lighting, shallow depth of field, luxury lifestyle photography, no text or watermarks."
    )
    ratio = aspect_ratio or str(getattr(effective, "ai_gen_default_aspect_ratio", "3:4") or "3:4")
    raw_bytes, ext, provider_used = await generate_pixverse_image_bytes(prompt, effective, aspect_ratio=ratio, channel="moments")

    media_root = Path(effective.media_storage_dir).resolve()
    asset_key = f"moments/{uuid4().hex}{ext}"
    target = (media_root / asset_key).resolve()
    if media_root not in target.parents:
        raise ValueError("Invalid media asset path.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw_bytes)
    ctype, _ = mimetypes.guess_type(asset_key)

    credit_price = 0 if plan == "Free" else (10 if plan == "Premium" else 15)
    media = CatalogMedia(
        id=uuid4(),
        title=title,
        collection=col_name,
        kind="photo",
        required_plan=plan,
        credit_price=credit_price,
        category=cat,
        description=description[:490],
        duration=None,
        preview_asset_key=asset_key,
        full_asset_key=asset_key,
        content_type=ctype or "image/jpeg",
        status="published",
        synthetic=False,
        provenance=f"moments_daily:{provider_used}",
        created_at=now_utc,
    )
    db.add(media)
    await db.flush()
    await _attach_to_collection(db, media, col_name)

    if release is not None:
        release.status = "published"
        release.hero_asset_key = asset_key
        release.updated_at = now_utc

    upcoming = await ensure_upcoming_moment_releases(db, effective, count=15, ref_utc=now_utc)
    now_ist_str = now_utc.astimezone(IST).strftime("%Y-%m-%d %H:%M IST")
    await _set_setting_value(db, "moment_daily_last_run_ist", now_ist_str)
    await _set_setting_value(db, "moment_daily_last_media_id", str(media.id))

    return {
        "media_id": str(media.id),
        "title": media.title,
        "collection": media.collection,
        "required_plan": media.required_plan,
        "provider_used": provider_used,
        "release_id": str(release.id) if release is not None else None,
        "upcoming_count": len(upcoming),
        "last_run_ist": now_ist_str,
    }


async def maybe_run_daily_moment_job(resources: Any, settings: Settings) -> dict[str, Any]:
    """Worker hook: maintain 3 upcoming 9:00 AM IST drops and generate & publish any due drop."""
    async with resources.sessions() as db, db.begin():
        effective, _ = await build_effective_settings(settings, db)
        enabled = bool(getattr(effective, "moment_daily_enabled", False))
        ai_moments_ok = bool(getattr(effective, "ai_gen_moments_enabled", True))
        if not enabled or not ai_moments_ok:
            return {"status": "disabled"}

        now_utc = utcnow()
        due_release = (
            await db.scalar(
                select(Release)
                .where(Release.status == "scheduled", Release.release_at <= now_utc)
                .order_by(Release.release_at.asc(), Release.id.asc())
                .limit(1)
            )
        )
        if due_release is not None:
            # Skip only if it's >48h stale placeholder (let ensure_upcoming_moment_releases archive it)
            if due_release.release_at >= now_utc - timedelta(hours=48):
                try:
                    result = await generate_and_publish_moment_drop(db, effective, release=due_release)
                    return {"status": "generated", **result}
                except Exception as exc:
                    logger.warning("moments_daily.generation_failed: %s", exc)
                    await ensure_upcoming_moment_releases(db, effective, count=15, ref_utc=now_utc)
                    return {"status": "error", "error": str(exc)}

        upcoming = await ensure_upcoming_moment_releases(db, effective, count=15, ref_utc=now_utc)
        return {"status": "scheduled", "upcoming_count": len(upcoming)}
