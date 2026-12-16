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
]


def _store_path(media_root: Path) -> Path:
    return media_root / "discover_posts.json"


def upload_dir(media_root: Path) -> Path:
    d = media_root / "discover_uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_discover_posts(media_root: Path) -> list[dict[str, Any]]:
    path = _store_path(media_root)
    if not path.is_file():
        return [dict(item) for item in DEFAULT_DISCOVER_POSTS]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return [dict(item) for item in DEFAULT_DISCOVER_POSTS]


def save_discover_posts(media_root: Path, posts: list[dict[str, Any]]) -> None:
    media_root.mkdir(parents=True, exist_ok=True)
    _store_path(media_root).write_text(json.dumps(posts, indent=2), encoding="utf-8")


def new_post_id() -> str:
    return uuid4().hex[:16]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
