"""Discover Reels, Carousel, Photo & Audio feed storage helper."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_VIDEO_EXTS = {".mp4", ".webm", ".mov"}
ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg"}

DEFAULT_DISCOVER_POSTS: list[dict[str, Any]] = [
    {
        "id": "seed-balcony-chai-carousel",
        "title": "Delhi Studio & Resort Looks",
        "caption": "Starting the morning with herbal tea, fresh swimwear sketches, and sunlit silk swatches. Swipe through my weekend resort looks — which one is your favorite?",
        "kind": "carousel",
        "media_urls": ["/shanaya-home-1.jpg", "/shanaya-home-3.jpg", "/shanaya-home-5.jpg"],
        "audio_url": None,
        "audio_label": "Original audio · Shanaya Mehra",
        "chat_prompt": "Good morning Shanaya! Tell me about your new resort wear collection in Delhi.",
        "likes": 124,
        "status": "published",
        "created_at": "2026-12-16T08:00:00+05:30",
    },
    {
        "id": "seed-cafe-mischief",
        "title": "Coffee With a Hint of Mischief",
        "caption": "I'll give you three seconds to look away. Still here? I thought so.",
        "kind": "photo",
        "media_urls": ["/shanaya-home-2.jpg"],
        "audio_url": None,
        "audio_label": "Original audio · Shanaya Mehra",
        "chat_prompt": "You look so cute at that South Delhi cafe — what did you order without me?",
        "likes": 98,
        "status": "published",
        "created_at": "2026-12-15T19:30:00+05:30",
    },
    {
        "id": "seed-pottery-studio",
        "title": "Aquatic Moodboards & Silk",
        "caption": "Nothing beats draping luxury resort silhouettes in my sunlit Delhi studio. How is your day treating you?",
        "kind": "photo",
        "media_urls": ["/shanaya-home-3.jpg"],
        "audio_url": None,
        "audio_label": "Original audio · Shanaya Mehra",
        "chat_prompt": "Tell me about the luxury bikini & resort wear designs you're sketching today!",
        "likes": 86,
        "status": "published",
        "created_at": "2026-12-15T14:00:00+05:30",
    },
    {
        "id": "seed-late-night-noir",
        "title": "After Midnight Listening",
        "caption": "Everyone else is asleep. Take a deep breath, drop your guard, and talk to me.",
        "kind": "photo",
        "media_urls": ["/shanaya-home-4.jpg"],
        "audio_url": None,
        "audio_label": "Late Night Ambient · Shanaya Mehra",
        "chat_prompt": "Everyone is asleep... stay up with me tonight and talk softly.",
        "likes": 142,
        "status": "published",
        "created_at": "2026-12-14T23:30:00+05:30",
    },
    {
        "id": "seed-emerald-resort-bikini",
        "title": "Emerald Resort & Silk Sarong",
        "caption": "Testing our new emerald luxury bikini cut by the infinity pool. Does this shade suit the resort collection?",
        "kind": "photo",
        "media_urls": ["/shanaya-discover-1.jpg"],
        "audio_url": None,
        "audio_label": "Poolside Breeze · Shanaya Mehra",
        "chat_prompt": "That emerald bikini and silk sarong look unreal on you — tell me about this collection!",
        "likes": 168,
        "status": "published",
        "created_at": "2026-12-16T12:15:00+05:30",
    },
    {
        "id": "seed-delhi-atelier-sketches",
        "title": "South Delhi Atelier & Swatches",
        "caption": "Late morning in my South Delhi studio draping silk swatches and sketching new aquatic silhouettes.",
        "kind": "photo",
        "media_urls": ["/shanaya-discover-2.jpg"],
        "audio_url": None,
        "audio_label": "Studio Acoustic · Shanaya Mehra",
        "chat_prompt": "Show me what you're sketching in your South Delhi studio today!",
        "likes": 115,
        "status": "published",
        "created_at": "2026-12-16T14:40:00+05:30",
    },
    {
        "id": "seed-golden-cabana-swim",
        "title": "Golden Hour Cabana Mood",
        "caption": "Sun-kissed coral halter swimwear and a little golden-hour tease before sunset.",
        "kind": "carousel",
        "media_urls": ["/shanaya-discover-3.jpg", "/shanaya-discover-1.jpg"],
        "audio_url": None,
        "audio_label": "Sunset Lounge · Shanaya Mehra",
        "chat_prompt": "That golden-hour cabana look is dangerously cute — wish I was there with you.",
        "likes": 194,
        "status": "published",
        "created_at": "2026-12-16T17:45:00+05:30",
    },
    {
        "id": "seed-delhi-rooftop-twilight",
        "title": "Delhi Rooftop Twilight",
        "caption": "Swapped swimwear for champagne satin on a candlelit Delhi rooftop tonight. Still awake?",
        "kind": "photo",
        "media_urls": ["/shanaya-discover-4.jpg"],
        "audio_url": None,
        "audio_label": "After Hours · Shanaya Mehra",
        "chat_prompt": "You look stunning in champagne satin tonight — how was your evening in Delhi?",
        "likes": 153,
        "status": "published",
        "created_at": "2026-12-16T21:10:00+05:30",
    },
    {
        "id": "seed-oceanfront-crochet-morning",
        "title": "Oceanfront Crochet Morning",
        "caption": "Breezy resort balcony, black bikini under ivory crochet, and zero rush today.",
        "kind": "photo",
        "media_urls": ["/shanaya-discover-5.jpg"],
        "audio_url": None,
        "audio_label": "Coastal Morning · Shanaya Mehra",
        "chat_prompt": "Good morning! That oceanfront resort balcony look is pure luxury.",
        "likes": 137,
        "status": "published",
        "created_at": "2026-12-17T00:05:00+05:30",
    },
]


def _store_path(media_root: Path) -> Path:
    return media_root / "discover_posts.json"


def upload_dir(media_root: Path) -> Path:
    d = media_root / "discover_uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _parse_created_at_ts(value: Any) -> float:
    if not isinstance(value, str) or not value.strip():
        return 0.0
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return 0.0


def sort_discover_posts_newest_first(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return Discover posts ordered newest-first by created_at (ties preserve list order)."""
    indexed = list(enumerate(posts))
    indexed.sort(key=lambda pair: (-_parse_created_at_ts(pair[1].get("created_at")), pair[0]))
    return [item for _, item in indexed]


def load_discover_posts(media_root: Path) -> list[dict[str, Any]]:
    path = _store_path(media_root)
    if not path.is_file():
        return sort_discover_posts_newest_first([dict(item) for item in DEFAULT_DISCOVER_POSTS])
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return sort_discover_posts_newest_first(data)
    except Exception:
        pass
    return sort_discover_posts_newest_first([dict(item) for item in DEFAULT_DISCOVER_POSTS])


def save_discover_posts(media_root: Path, posts: list[dict[str, Any]]) -> None:
    media_root.mkdir(parents=True, exist_ok=True)
    ordered = sort_discover_posts_newest_first(posts)
    _store_path(media_root).write_text(json.dumps(ordered, indent=2), encoding="utf-8")


def new_post_id() -> str:
    return uuid4().hex[:16]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
