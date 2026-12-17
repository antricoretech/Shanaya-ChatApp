"""Daily 12:15 AM IST Discover post generator (Gemini primary + PixVerse fallback)."""
from __future__ import annotations

import base64
import json
import logging
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select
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


def _resolve_face_ref_path(settings: Settings) -> Path | None:
    candidates = []
    face_ref = getattr(settings, "persona_face_ref", None)
    if face_ref and not str(face_ref).startswith(("http://", "https://")):
        candidates.append(Path(str(face_ref)))
    root = Path(__file__).resolve().parents[4]
    candidates.extend(
        [
            root / "public" / "shanaya-portrait.jpg",
            root / "public" / "shanaya-home-1.jpg",
        ]
    )
    for p in candidates:
        if p.is_file():
            return p
    return None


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


async def _plan_daily_scene(gemini_api_key: str | None, recent_titles: list[str]) -> dict[str, str]:
    if gemini_api_key:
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
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_api_key}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
            if resp.status_code == 200:
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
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
            logger.warning("discover_daily.scene_plan_gemini_fallback", extra={"error": str(exc)})

    unused = [s for s in _FALLBACK_SCENES if s["title"] not in recent_titles]
    return dict(random.choice(unused or list(_FALLBACK_SCENES)))


async def _generate_with_gemini(
    gemini_api_key: str,
    model: str,
    image_prompt: str,
    face_ref_path: Path | None,
) -> tuple[bytes | None, str, str]:
    parts: list[dict[str, Any]] = []
    if face_ref_path is not None:
        raw_ref = face_ref_path.read_bytes()
        mime = "image/png" if face_ref_path.suffix.lower() == ".png" else "image/jpeg"
        parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(raw_ref).decode("ascii")}})
        parts.append(
            {
                "text": (
                    "Generate a realistic, high-fashion editorial portrait photograph of the EXACT same woman "
                    "from the reference image (preserve her exact facial structure, eyes, brows, and warm Indian skin tone). "
                    f"Scene details: {image_prompt}. Vertical 3:4 portrait framing, natural lighting, photorealistic, no text or watermarks."
                )
            }
        )
    else:
        parts.append({"text": f"Photorealistic 3:4 vertical portrait of a 22-year-old Indian woman: {image_prompt}. No text or watermarks."})

    candidate_models: list[str] = []
    for m in (model, "gemini-2.5-flash-image", "gemini-3.1-flash-image-preview", "gemini-2.0-flash-preview-image-generation"):
        if m and m not in candidate_models:
            candidate_models.append(m)

    last_err = "No image returned"
    for cand_model in candidate_models:
        try:
            async with httpx.AsyncClient(timeout=50.0) as client:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{cand_model}:generateContent?key={gemini_api_key}",
                    json={
                        "contents": [{"parts": parts}],
                        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
                    },
                )
            if resp.status_code != 200:
                err_msg = ""
                try:
                    err_msg = resp.json().get("error", {}).get("message", "")[:160]
                except Exception:
                    err_msg = resp.text[:160]
                last_err = f"{cand_model} HTTP {resp.status_code}: {err_msg}"
                logger.warning("discover_daily.gemini_image_http_error", extra={"model": cand_model, "status": resp.status_code})
                if resp.status_code in (400, 404):
                    continue
                return None, "", last_err
            candidates = resp.json().get("candidates") or []
            for cand in candidates:
                for part in (cand.get("content") or {}).get("parts") or []:
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        mime_type = str(inline.get("mimeType") or inline.get("mime_type") or "image/jpeg")
                        ext = ".png" if "png" in mime_type else ".webp" if "webp" in mime_type else ".jpg"
                        return base64.b64decode(inline["data"]), ext, ""
            last_err = f"{cand_model} returned no image part"
        except Exception as exc:
            last_err = f"{cand_model} error: {exc}"
            logger.warning("discover_daily.gemini_image_exception", extra={"model": cand_model, "error": str(exc)})
    return None, "", last_err


async def generate_and_save_daily_discover_post(
    db: AsyncSession,
    settings: Settings,
    *,
    force_status: str | None = None,
) -> dict[str, Any]:
    """Generate one fresh Discover photo post using Gemini (primary) with PixVerse fallback."""
    media_root = settings.media_storage_dir.resolve()
    posts = load_discover_posts(media_root)
    recent_titles = [str(p.get("title", "")) for p in posts[:15]]

    gemini_key = await _get_setting_value(db, settings, "gemini_api_key")
    gemini_model = await _get_setting_value(db, settings, "gemini_image_model", "gemini-2.5-flash-image")
    auto_publish = bool(await _get_setting_value(db, settings, "discover_daily_auto_publish", True))

    scene = await _plan_daily_scene(gemini_key, recent_titles)
    full_prompt = f"Wearing {scene['outfit']}, in a {scene['location']}, with a {scene['expression']}."
    face_path = _resolve_face_ref_path(settings)

    dest = upload_dir(media_root)
    out_filename: str | None = None
    provider_used: str | None = None

    gemini_err = "No Gemini API key configured"
    if gemini_key:
        raw_bytes, ext, gemini_err = await _generate_with_gemini(str(gemini_key), str(gemini_model), full_prompt, face_path)
        if raw_bytes is not None:
            out_filename = f"{uuid4().hex}{ext}"
            (dest / out_filename).write_bytes(raw_bytes)
            provider_used = "gemini"

    if out_filename is None:
        # Automatic fallback to PixVerse
        try:
            conv_id = uuid4()
            pix_res = await generate_chat_image(full_prompt, settings, conv_id, aspect_ratio="3:4")
            if pix_res and pix_res.get("filename"):
                gen_file = media_root / "generated" / str(conv_id) / pix_res["filename"]
                if gen_file.is_file():
                    ext = gen_file.suffix or ".jpg"
                    out_filename = f"{uuid4().hex}{ext}"
                    (dest / out_filename).write_bytes(gen_file.read_bytes())
                    provider_used = "pixverse"
        except Exception as pix_exc:
            logger.warning("discover_daily.pixverse_fallback_error", extra={"error": str(pix_exc)})

    if out_filename is None:
        raise ApiError(
            502,
            "daily_discover_generation_failed",
            f"Daily Discover image failed. Gemini: {gemini_err}. PixVerse fallback also failed (check PixVerse session/mode in Settings).",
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
