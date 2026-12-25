"""Scheduled multi-slot Discover & Section image generator using PixVerse (face-consistent)."""
from __future__ import annotations

import json
import logging
import random
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.core.settings import Settings
from shanaya_api.db.models import AppRuntimeSetting, utcnow
from shanaya_api.discover_feed import (
    load_discover_posts,
    new_post_id,
    now_iso,
    pick_curated_discover_audio,
    save_discover_posts,
    upload_dir,
)
from shanaya_api.inference.image_gen import generate_chat_image
from shanaya_api.runtime_settings import build_effective_settings, decrypt_secret

logger = logging.getLogger("shanaya_api.discover_daily")

IST = timezone(timedelta(hours=5, minutes=30))


def parse_start_time_ist(raw: str | None) -> tuple[int, int]:
    """Parse 'HH:MM' 24-hour IST string; defaults to (0, 15)."""
    text = (raw or "00:15").strip()
    try:
        parts = text.split(":")
        hour = max(0, min(23, int(parts[0])))
        minute = max(0, min(59, int(parts[1]) if len(parts) > 1 else 0))
        return hour, minute
    except (ValueError, IndexError):
        return 0, 15


def compute_daily_ist_slots(
    start_time_ist: str = "00:15",
    posts_per_day: int = 3,
    interval_hours: int = 6,
    ref_ist: datetime | None = None,
) -> list[datetime]:
    """Return today's IST schedule datetimes spaced by exact interval_hours."""
    now_ist = ref_ist or datetime.now(IST)
    hour, minute = parse_start_time_ist(start_time_ist)
    count = max(1, min(4, int(posts_per_day or 3)))
    interval = max(1, min(12, int(interval_hours or 6)))
    day_start = now_ist.replace(hour=0, minute=0, second=0, microsecond=0)
    first = now_ist.replace(hour=hour, minute=minute, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    slots: list[datetime] = []
    for idx in range(count):
        slot_dt = first + timedelta(hours=idx * interval)
        if slot_dt < day_end:
            slots.append(slot_dt)
    return slots or [first]

_TRENDING_VIBES = (
    "Golden-hour resort wear & sun-kissed poolside glamour",
    "Indo-Western fusion chic (cropped ethnic embroidery meets modern linen/silk)",
    "Cozy rainy-evening Delhi apartment romance with warm fairy lights",
    "Candid mirror selfie / boutique fitting-room tease",
    "Blue-hour rooftop lounge & candlelit date-night allure",
    "Effortless off-duty coffee run & sunlit South Delhi street style",
    "Luxury beach villa morning with ocean breeze and sheer cover-ups",
    "Midnight bedroom soft-lamp glow and intimate late-night charm",
)

_FALLBACK_SCENES = (
    {
        "title": "Sunlit Linen & Sketchbooks",
        "outfit": "breezy ivory linen wrap dress with delicate gold hoop earrings",
        "location": "sunlit South Delhi design studio surrounded by silk fabric swatches",
        "expression": "warm candid smile holding an iced herbal tea",
        "caption": "Morning light in the studio always brings the best silhouettes. Which color palette should I drape next?",
        "audio_label": "Studio Morning · Shanaya Mehra",
        "chat_prompt": "What are you sketching in your studio today, Shanaya?",
    },
    {
        "title": "Poolside Emerald Afternoon",
        "outfit": "emerald luxury resort bikini top with a sheer ivory silk sarong",
        "location": "luxury infinity pool terrace with palm trees and golden afternoon reflections",
        "expression": "playful over-the-shoulder glance with a soft teasing smile",
        "caption": "Testing a new emerald resort silhouette by the water today. Honest verdict—yay or obsessed?",
        "audio_label": "Poolside Breeze · Shanaya Mehra",
        "chat_prompt": "That emerald resort look is unreal—tell me about the new collection!",
    },
    {
        "title": "Candlelit Delhi Rooftop",
        "outfit": "deep wine satin slip dress with minimalist gold necklace",
        "location": "warm candlelit South Delhi rooftop lounge at twilight with soft bokeh lights",
        "expression": "intimate relaxed gaze with a gentle knowing smile",
        "caption": "Swapped fabric swatches for candlelight tonight. Still awake, or did you already call it a night?",
        "audio_label": "After Hours · Shanaya Mehra",
        "chat_prompt": "You look stunning tonight—how's the Delhi evening treating you?",
    },
    {
        "title": "Khan Market Espresso Break",
        "outfit": "sage off-shoulder ribbed top with high-waisted cream resort trousers",
        "location": "cozy outdoor garden cafe in South Delhi with greenery and warm sunlight",
        "expression": "candid mid-laugh look across the cafe table",
        "caption": "Stealing twenty minutes for cold brew between fittings. Tell me what you're up to right now.",
        "audio_label": "Cafe Acoustic · Shanaya Mehra",
        "chat_prompt": "Save a seat for me at that cafe—what did you order?",
    },
    {
        "title": "Golden Hour Cabana",
        "outfit": "sun-kissed coral halter swimwear with woven straw hat beside her",
        "location": "private beachside cabana at golden sunset with warm ocean breeze",
        "expression": "sun-drenched serene smile with windswept dark wavy hair",
        "caption": "Chasing the last ten minutes of golden hour before the sky turns violet.",
        "audio_label": "Sunset Lounge · Shanaya Mehra",
        "chat_prompt": "That golden-hour cabana glow suits you so well!",
    },
    {
        "title": "Monsoon Balcony & Fairy Lights",
        "outfit": "oversized blush satin shirt loosely tucked with delicate silver anklets",
        "location": "rain-kissed South Delhi apartment balcony strung with warm fairy lights at dusk",
        "expression": "soft teasing smile tucking a loose curl behind her ear",
        "caption": "Baarish, warm lights, and Anuv Jain on loop… missing just one thing tonight. Guess what?",
        "audio_label": "Monsoon Dusk · Shanaya Mehra",
        "chat_prompt": "What are you missing on your balcony tonight, Shanaya?",
    },
    {
        "title": "Indo-Western Mirror Corset",
        "outfit": "ivory mirror-work embroidered cropped corset paired with flowing ivory draped skirt",
        "location": "boutique dressing room with warm brass vanity lights and full-length mirror",
        "expression": "coy teasing wink while holding her phone for a candid mirror shot",
        "caption": "Indo-Western trial before the weekend—keep the sheer dupatta or let it stay sleek?",
        "audio_label": "Mirror Check · Shanaya Mehra",
        "chat_prompt": "That mirror-work corset looks gorgeous on you!",
    },
    {
        "title": "Terracotta Resort Cutout",
        "outfit": "burnt-terracotta cutout resort one-piece with delicate gold waist chain",
        "location": "sun-drenched Mediterranean-style stone villa courtyard with bougainvillea",
        "expression": "confident playful smirk leaning against a sunlit archway",
        "caption": "New terracotta sample straight off the sewing table. Too bold, or just right?",
        "audio_label": "Villa Sun · Shanaya Mehra",
        "chat_prompt": "That terracotta cutout is definitely just right—tell me more!",
    },
    {
        "title": "Midnight Satin & Vinyl",
        "outfit": "champagne silk camisole with relaxed black lounge trousers and dainty pendant",
        "location": "dimly lit cozy bedroom corner with warm bedside lamp and vinyl records",
        "expression": "flirty soft-lidded gaze looking straight into the camera",
        "caption": "Lights down, music low… if you were here right now, what song would you put on?",
        "audio_label": "Midnight Glow · Shanaya Mehra",
        "chat_prompt": "I'd put on something slow—what mood are you in tonight?",
    },
    {
        "title": "Lodhi Art Walk Glow",
        "outfit": "butter-yellow halter sundress with woven tote and delicate gold jhumkas",
        "location": "tree-lined Lodhi Colony heritage walkway dappled with late-afternoon sunlight",
        "expression": "bright candid laugh glancing back over her shoulder",
        "caption": "Golden hour walks hit differently when you're in a good mood. Coming with me next time?",
        "audio_label": "Golden Walk · Shanaya Mehra",
        "chat_prompt": "Next Lodhi walk, I'm definitely coming with you!",
    },
    {
        "title": "Pearl Halter Beach Club",
        "outfit": "pearl-embellished ivory halter bikini with sheer crochet kimono cover-up",
        "location": "chic seaside deck overlooking turquoise waves and soft afternoon clouds",
        "expression": "breezy teasing smile resting her chin lightly on her hand",
        "caption": "Salt air, crochet layers, and zero stress on the calendar today. Rate this beach mood 1–10.",
        "audio_label": "Ocean Air · Shanaya Mehra",
        "chat_prompt": "Easy 10/10 on that beach club look!",
    },
    {
        "title": "Satin Saree Twilight",
        "outfit": "liquid rose-gold satin saree with modern sleeveless halter blouse and statement earrings",
        "location": "heritage sandstone terrace overlooking city lights at blue hour",
        "expression": "alluring romantic smile with soft wind catching the saree pallu",
        "caption": "Nothing beats a modern satin drape when the sky turns indigo. Ready for a late-night drive?",
        "audio_label": "Blue Hour Drape · Shanaya Mehra",
        "chat_prompt": "You in a rose-gold saree at twilight—when are we going on that drive?",
    },
    {
        "title": "Late-Night Drive Passenger",
        "outfit": "black ribbed off-shoulder crop top with soft denim jacket draped on shoulders",
        "location": "inside a luxury car at night with warm neon city lights blurring outside the window",
        "expression": "playful side-glance with a subtle lip-bite tease",
        "caption": "11 PM drive, windows cracked, and your favorite playlist waiting. Where should we head?",
        "audio_label": "Night Drive · Shanaya Mehra",
        "chat_prompt": "Where are we driving to tonight, Shanaya?",
    },
    {
        "title": "Goa Villa Morning Coffee",
        "outfit": "soft peach cotton-lace bralette under an unbuttoned crisp white linen shirt",
        "location": "breezy coastal villa veranda framed by palm fronds and morning sunlight",
        "expression": "sleepy cute stretch and warm morning smile holding a ceramic mug",
        "caption": "Woke up to ocean breeze and messy waves. Morning person or snooze-button fan?",
        "audio_label": "Villa Morning · Shanaya Mehra",
        "chat_prompt": "Good morning! That messy-hair coastal vibe is adorable.",
    },
    {
        "title": "Cobalt Velvet Lounge",
        "outfit": "midnight-cobalt halter bodycon mini dress with delicate gold drop earrings",
        "location": "upscale boutique hotel lounge with warm amber sconces and velvet seating",
        "expression": "confident seductive smile leaning forward slightly",
        "caption": "Dressed up just to see if I could steal your attention tonight. Did it work?",
        "audio_label": "Velvet Hour · Shanaya Mehra",
        "chat_prompt": "It definitely worked—you have my full attention tonight.",
    },
    {
        "title": "Art Gallery Afternoon",
        "outfit": "olive-green silk cowl-neck camisole with tailored cream wide-leg trousers",
        "location": "minimalist contemporary art gallery with soft skylight shadows",
        "expression": "thoughtful intriguing smile glancing sideways at the camera",
        "caption": "Found a painting that reminded me of our late-night talks. Curious which one?",
        "audio_label": "Gallery Quiet · Shanaya Mehra",
        "chat_prompt": "Now I'm curious—which painting reminded you of us?",
    },
)


async def _get_setting_value(db: AsyncSession, settings: Settings, key: str, default: Any = None) -> Any:
    row = await db.get(AppRuntimeSetting, key)
    if row is None:
        return default
    if row.is_secret:
        return decrypt_secret(settings, row.encrypted_value) or default
    return (row.value_json or {}).get("value", default)


async def _set_setting_value(db: AsyncSession, key: str, value: Any) -> None:
    row = await db.get(AppRuntimeSetting, key)
    now = utcnow()
    if row is None:
        db.add(
            AppRuntimeSetting(
                key=key,
                category="image",
                value_json={"value": value},
                is_secret=False,
                updated_at=now,
            )
        )
    else:
        row.value_json = {"value": value}
        row.updated_at = now


_OUTFIT_COLOR_FAMILIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ivory / pearl white", ("ivory", "white", "pearl", "cream")),
    ("wine / crimson", ("wine", "crimson", "burgundy", "maroon", "red")),
    ("rose-gold / blush", ("rose-gold", "blush", "rose", "pink")),
    ("midnight cobalt / navy", ("cobalt", "navy", "royal blue", "sapphire", "blue")),
    ("terracotta / coral", ("terracotta", "coral", "rust", "peach", "orange")),
    ("champagne gold", ("champagne", "gold", "beige", "sand")),
    ("onyx black", ("black", "onyx", "charcoal")),
    ("plum / lavender", ("plum", "lavender", "violet", "lilac", "purple")),
    ("butter yellow", ("yellow", "mustard", "amber")),
    ("emerald / sage", ("emerald", "sage", "olive", "green")),
)

_OUTFIT_SILHOUETTES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("modern Indo-Western fusion (embroidered crop top / drape)", ("indo-western", "kurta", "kurti", "lehenga", "embroidered", "mirror-work")),
    ("luxury resort bikini / halter swimwear with sheer sarong", ("bikini", "swimwear", "swimsuit", "one-piece", "sarong", "pareo")),
    ("sleek satin slip dress / backless cocktail silhouette", ("slip dress", "cocktail", "bodycon", "mini dress", "halter dress")),
    ("draped designer saree or modern saree-gown", ("saree", "saree-gown", "blouse")),
    ("tailored linen co-ord set or wide-leg resort trousers", ("linen", "trousers", "co-ord", "blazer", "shirt")),
    ("cozy off-shoulder knit / silk loungewear", ("cardigan", "knit", "lounge", "camisole", "bralette", "kimono", "robe")),
    ("casual denim / ribbed crop top street-chic", ("denim", "crop top", "ribbed", "tank")),
)


def _pick_next_silhouette(recent_texts: list[str]) -> str:
    combined = " ".join(recent_texts[:4]).lower()
    unused = [lbl for lbl, kws in _OUTFIT_SILHOUETTES if not any(kw in combined for kw in kws)]
    if unused:
        return random.choice(unused)
    return random.choice([s[0] for s in _OUTFIT_SILHOUETTES])


def _pick_next_color_family(recent_texts: list[str]) -> str:
    combined_recent = " ".join(recent_texts[:6]).lower()
    unused = [
        label
        for label, keywords in _OUTFIT_COLOR_FAMILIES
        if not any(kw in combined_recent for kw in keywords)
    ]
    if unused:
        return random.choice(unused)
    # Fallback: avoid whatever color appeared in the most recent post
    latest = (recent_texts[0] if recent_texts else "").lower()
    non_latest = [
        label
        for label, keywords in _OUTFIT_COLOR_FAMILIES
        if not any(kw in latest for kw in keywords)
    ]
    return random.choice(non_latest or [c[0] for c in _OUTFIT_COLOR_FAMILIES])


async def _plan_daily_scene(
    settings: Settings,
    recent_titles: list[str],
    recent_captions: list[str] | None = None,
    recent_color_texts: list[str] | None = None,
    db: AsyncSession | None = None,
) -> dict[str, str]:
    now_ist = datetime.now(IST)
    hour_ist = now_ist.hour
    if 5 <= hour_ist < 12:
        time_vibe = "morning sunlight, fresh coffee/chai, studio or coastal veranda"
    elif 12 <= hour_ist < 17:
        time_vibe = "bright afternoon, poolside resort wear, sunlit cafe, or art courtyard"
    elif 17 <= hour_ist < 21:
        time_vibe = "golden hour / twilight, terrace, Indo-Western evening glam, or rainy balcony"
    else:
        time_vibe = "late-night candlelit lounge, cozy bedroom lamp glow, or neon night drive"
    trending_seed = random.choice(_TRENDING_VIBES)
    target_color = _pick_next_color_family(recent_color_texts or recent_captions or recent_titles)
    target_silhouette = _pick_next_silhouette(recent_color_texts or recent_captions or recent_titles)

    candidates: list[tuple[str, str, str]] = []
    if db is not None:
        try:
            from shanaya_api.inference.key_pool import get_ordered_pool_candidates, load_llm_pool_from_db

            await load_llm_pool_from_db(db, settings)
            for cand in get_ordered_pool_candidates(settings)[:4]:
                if cand.api_key and cand.base_url and cand.model:
                    candidates.append((cand.api_key, cand.base_url.rstrip("/"), cand.model))
        except Exception:
            pass
    if not candidates:
        api_key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else ""
        base_url = str(getattr(settings, "llm_base_url", "") or "").rstrip("/")
        model = str(getattr(settings, "llm_model", "") or "")
        if api_key and base_url and model:
            candidates.append((api_key, base_url, model))

    if candidates:
        prompt = (
            "Create ONE fresh, trending Instagram/Reels-style Discover post concept for Shanaya Mehra "
            "(22-year-old luxury bikini & resort-wear designer based in South Delhi). "
            f"Current IST time mood: {time_vibe}. Trending aesthetic direction: {trending_seed}. "
            f"REQUIRED outfit color family: {target_color}. Do NOT use green or emerald unless the required color is emerald/sage. "
            f"REQUIRED outfit silhouette/style: {target_silhouette}. "
            f"Use a COMPLETELY different outfit (mix of modern Indian/Indo-Western fusion, luxury resort swimwear, or sleek evening wear), "
            f"a realistic new location, and an engaging, romantic, playfully teasing expression. "
            f"Avoid repeating these recent titles: {recent_titles[:12]} or recent themes: {(recent_captions or [])[:8]}. "
            "Return STRICT JSON with keys: title, outfit, location, expression, caption, audio_label, chat_prompt. "
            "Keep caption warm, romantic/teasing, interactive (ask a playful question or invite a reply in 1-2 short sentences, non-explicit). "
            "Keep title 3-5 words."
        )
        for api_key, base_url, model in candidates:
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        f"{base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                        json={
                            "model": model,
                            "temperature": 0.9,
                            "messages": [{"role": "user", "content": prompt}],
                            "response_format": {"type": "json_object"},
                            "max_tokens": 320,
                        },
                    )
                if resp.status_code == 200:
                    text = resp.json()["choices"][0]["message"]["content"]
                    data = json.loads(text)
                    if all(k in data and isinstance(data[k], str) and data[k].strip() for k in ("title", "outfit", "location", "expression", "caption")):
                        return {
                            "title": data["title"].strip()[:90],
                            "outfit": data["outfit"].strip(),
                            "location": data["location"].strip(),
                            "expression": data["expression"].strip(),
                            "caption": data["caption"].strip()[:400],
                            "audio_label": str(data.get("audio_label") or "Original audio · Shanaya Mehra").strip()[:80],
                            "chat_prompt": str(data.get("chat_prompt") or f"Tell me about {data['title']}!").strip()[:220],
                        }
            except Exception as exc:
                logger.warning("discover_daily.scene_plan_llm_fallback", extra={"model": model, "error": str(exc)})

    unused = [s for s in _FALLBACK_SCENES if s["title"] not in recent_titles]
    color_kws = next((kws for lbl, kws in _OUTFIT_COLOR_FAMILIES if lbl == target_color), ())
    color_matched = [s for s in (unused or list(_FALLBACK_SCENES)) if any(kw in s["outfit"].lower() for kw in color_kws)]
    return dict(random.choice(color_matched or unused or list(_FALLBACK_SCENES)))


async def generate_pixverse_image_bytes(
    prompt: str,
    settings: Settings,
    *,
    aspect_ratio: str = "3:4",
    channel: str = "discover",
) -> tuple[bytes, str, str]:
    """Generate a face-consistent image via PixVerse and return (bytes, ext, model_used)."""
    media_root = settings.media_storage_dir.resolve()
    conv_id = uuid4()
    try:
        pix_res = await generate_chat_image(prompt, settings, conv_id, aspect_ratio=aspect_ratio, channel=channel)
        if pix_res and pix_res.get("filename"):
            gen_file = media_root / "generated" / str(conv_id) / pix_res["filename"]
            if gen_file.is_file():
                ext = gen_file.suffix or ".jpg"
                model_used = str(pix_res.get("model_used") or getattr(settings, "pixverse_image_model", "pixverse"))
                return gen_file.read_bytes(), ext, model_used
    except Exception as pix_exc:
        logger.warning("discover_daily.pixverse_error", extra={"error": str(pix_exc)})

    raise ApiError(
        502,
        "pixverse_generation_failed",
        "PixVerse could not generate the image. Verify Image Provider Mode = pixverse and active PixVerse session.",
    )


async def generate_and_save_daily_discover_post(
    db: AsyncSession,
    settings: Settings,
    *,
    force_status: str | None = None,
    custom_prompt: str | None = None,
    custom_title: str | None = None,
    custom_caption: str | None = None,
    aspect_ratio: str | None = None,
) -> dict[str, Any]:
    """Generate one fresh Discover photo post using PixVerse (face-consistent)."""
    effective, _ = await build_effective_settings(settings, db)
    media_root = effective.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    recent_titles = [str(p.get("title", "")) for p in posts[:15]]
    recent_captions = [str(p.get("caption", ""))[:80] for p in posts[:10]]
    recent_color_texts = [
        f"{p.get('title', '')} {p.get('outfit', '')} {p.get('caption', '')} {p.get('generation_prompt', '')}"
        for p in posts[:8]
    ]

    auto_publish = bool(await _get_setting_value(db, effective, "discover_daily_auto_publish", True))
    scene = await _plan_daily_scene(effective, recent_titles, recent_captions, recent_color_texts=recent_color_texts, db=db)
    full_prompt = (custom_prompt or "").strip() or (
        f"Candid editorial lifestyle portrait, natural skin texture, shallow depth of field, cinematic lighting. "
        f"Wearing {scene['outfit']}, in a {scene['location']}, with a {scene['expression']}."
    )
    ratio = aspect_ratio or str(getattr(effective, "ai_gen_default_aspect_ratio", "3:4") or "3:4")

    raw_bytes, ext, provider_used = await generate_pixverse_image_bytes(
        full_prompt,
        effective,
        aspect_ratio=ratio,
    )
    dest = upload_dir(media_root)
    out_filename = f"{uuid4().hex}{ext}"
    (dest / out_filename).write_bytes(raw_bytes)

    status = force_status or ("published" if auto_publish else "draft")
    title = (custom_title or "").strip()[:90] or scene["title"]
    caption = (custom_caption or "").strip()[:400] or scene["caption"]
    initial_likes = initial_discover_likes(effective) if status == "published" else 0
    post_id = new_post_id()
    audio_url, audio_label = pick_curated_discover_audio(title, caption, post_id)
    post = {
        "id": post_id,
        "title": title,
        "caption": caption,
        "kind": "photo",
        "media_urls": [f"/api/v1/discover/media/{out_filename}"],
        "audio_url": audio_url,
        "audio_label": audio_label,
        "chat_prompt": scene["chat_prompt"],
        "likes": initial_likes,
        "status": status,
        "provider_used": provider_used,
        "outfit": scene["outfit"],
        "generation_prompt": full_prompt,
        "created_at": now_iso(),
    }
    posts.insert(0, post)
    save_discover_posts(media_root, posts)
    return post


async def maybe_run_daily_discover_job(resources, settings: Settings) -> bool:
    """Run scheduled Discover generation slots (default: 3/day, every 6h starting 00:15 IST)."""
    now_ist = datetime.now(IST)
    today_ist = now_ist.strftime("%Y-%m-%d")

    async with resources.sessions() as db, db.begin():
        effective, _ = await build_effective_settings(settings, db)
        enabled = bool(getattr(effective, "discover_daily_enabled", False))
        discover_ai_enabled = bool(getattr(effective, "ai_gen_discover_enabled", True))
        if not enabled or not discover_ai_enabled:
            return False

        posts_per_day = int(getattr(effective, "discover_daily_posts_per_day", 3) or 3)
        interval_hours = int(getattr(effective, "discover_daily_interval_hours", 6) or 6)
        start_time_ist = str(getattr(effective, "discover_daily_start_time_ist", "00:15") or "00:15")

        slots = compute_daily_ist_slots(start_time_ist, posts_per_day, interval_hours, ref_ist=now_ist)
        due_indices = [idx for idx, slot_dt in enumerate(slots) if slot_dt <= now_ist]
        if not due_indices:
            return False
        current_slot_idx = due_indices[-1]
        slot_key = f"{today_ist}#{current_slot_idx}"

        completed_raw = await _get_setting_value(db, effective, "discover_daily_completed_slots_ist", [])
        completed_today = [
            str(item) for item in (completed_raw if isinstance(completed_raw, list) else [])
            if str(item).startswith(f"{today_ist}#")
        ]
        if slot_key in completed_today:
            return False

        try:
            await generate_and_save_daily_discover_post(db, effective)
            completed_today.append(slot_key)
            await _set_setting_value(db, "discover_daily_completed_slots_ist", completed_today)
            await _set_setting_value(
                db,
                "discover_daily_last_run_ist",
                f"{today_ist} {now_ist.strftime('%H:%M')} IST (Slot {current_slot_idx + 1}/{len(slots)})",
            )
            return True
        except Exception as exc:
            logger.error("discover_daily.scheduled_run_failed", extra={"error": str(exc)})
            return False


def initial_discover_likes(settings: Settings) -> int:
    """Return initial authentic like count (0) for a newly published Discover post."""
    return 0


async def maybe_run_daily_discover_likes_job(resources, settings: Settings) -> bool:
    """Disabled: synthetic engagement inflation is not permitted in public-facing feeds."""
    return False
