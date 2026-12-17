"""Daily 12:15 AM IST Discover post generator using PixVerse (face-consistent)."""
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
from shanaya_api.discover_feed import load_discover_posts, new_post_id, now_iso, save_discover_posts, upload_dir
from shanaya_api.inference.image_gen import generate_chat_image
from shanaya_api.runtime_settings import decrypt_secret

logger = logging.getLogger("shanaya_api.discover_daily")

IST = timezone(timedelta(hours=5, minutes=30))

_FALLBACK_SCENES = (
    {
        "title": "Sunlit Linen & Sketchbooks",
        "outfit": "breezy ivory linen wrap dress with delicate gold hoop earrings",
        "location": "sunlit South Delhi design studio surrounded by silk fabric swatches",
        "expression": "warm candid smile holding an iced herbal tea",
        "caption": "Morning light in the studio always brings the best swimwear silhouettes. Which fabric palette should I drape next?",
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


async def _plan_daily_scene(settings: Settings, recent_titles: list[str]) -> dict[str, str]:
    api_key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else ""
    base_url = str(getattr(settings, "llm_base_url", "") or "").rstrip("/")
    model = str(getattr(settings, "llm_model", "") or "")
    if api_key and base_url and model:
        prompt = (
            "Create ONE fresh daily Instagram-style Discover post concept for Shanaya Mehra "
            "(22-year-old luxury bikini & resort wear designer based in South Delhi). "
            f"Avoid repeating these recent titles: {recent_titles[:12]}. "
            "Return STRICT JSON with keys: title, outfit, location, expression, caption, audio_label, chat_prompt. "
            "Keep caption warm, playful, 1-2 short sentences (romantic/editorial, non-explicit). "
            "Keep title 3-5 words."
        )
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "response_format": {"type": "json_object"},
                        "max_tokens": 300,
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
            logger.warning("discover_daily.scene_plan_llm_fallback", extra={"error": str(exc)})

    unused = [s for s in _FALLBACK_SCENES if s["title"] not in recent_titles]
    return dict(random.choice(unused or list(_FALLBACK_SCENES)))


async def generate_and_save_daily_discover_post(
    db: AsyncSession,
    settings: Settings,
    *,
    force_status: str | None = None,
) -> dict[str, Any]:
    """Generate one fresh Discover photo post using PixVerse (face-consistent)."""
    media_root = settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    recent_titles = [str(p.get("title", "")) for p in posts[:15]]

    auto_publish = bool(await _get_setting_value(db, settings, "discover_daily_auto_publish", True))
    scene = await _plan_daily_scene(settings, recent_titles)
    full_prompt = f"Wearing {scene['outfit']}, in a {scene['location']}, with a {scene['expression']}."

    dest = upload_dir(media_root)
    out_filename: str | None = None
    provider_used = "pixverse"

    try:
        conv_id = uuid4()
        pix_res = await generate_chat_image(full_prompt, settings, conv_id, aspect_ratio="3:4")
        if pix_res and pix_res.get("filename"):
            gen_file = media_root / "generated" / str(conv_id) / pix_res["filename"]
            if gen_file.is_file():
                ext = gen_file.suffix or ".jpg"
                out_filename = f"{uuid4().hex}{ext}"
                (dest / out_filename).write_bytes(gen_file.read_bytes())
                provider_used = str(pix_res.get("model_used") or "pixverse")
    except Exception as pix_exc:
        logger.warning("discover_daily.pixverse_error", extra={"error": str(pix_exc)})

    if out_filename is None:
        raise ApiError(
            502,
            "daily_discover_generation_failed",
            "PixVerse could not generate today's Discover image. Verify Image Provider Mode = pixverse and active PixVerse session.",
        )

    status = force_status or ("published" if auto_publish else "draft")
    post = {
        "id": new_post_id(),
        "title": scene["title"],
        "caption": scene["caption"],
        "kind": "photo",
        "media_urls": [f"/api/v1/discover/media/{out_filename}"],
        "audio_url": None,
        "audio_label": scene["audio_label"],
        "chat_prompt": scene["chat_prompt"],
        "likes": 0,
        "status": status,
        "provider_used": provider_used,
        "created_at": now_iso(),
    }
    posts.insert(0, post)
    save_discover_posts(media_root, posts)
    return post


async def maybe_run_daily_discover_job(resources, settings: Settings) -> bool:
    """Run once per IST day at or after 12:15 AM IST when discover_daily_enabled is True."""
    now_ist = datetime.now(IST)
    if now_ist.hour == 0 and now_ist.minute < 15:
        return False
    today_ist = now_ist.strftime("%Y-%m-%d")

    async with resources.sessions() as db, db.begin():
        enabled = bool(await _get_setting_value(db, settings, "discover_daily_enabled", False))
        if not enabled:
            return False
        last_run = await _get_setting_value(db, settings, "discover_daily_last_run_ist", "")
        if last_run == today_ist:
            return False
        try:
            await generate_and_save_daily_discover_post(db, settings)
            await _set_setting_value(db, "discover_daily_last_run_ist", today_ist)
            return True
        except Exception as exc:
            logger.error("discover_daily.scheduled_run_failed", extra={"error": str(exc)})
            return False
