"""Idempotently add original synthetic local catalog cards and sample releases."""
import asyncio
import os
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from shanaya_api.core.resources import build_resources
from shanaya_api.core.settings import load_settings
from shanaya_api.db.models import CatalogMedia, Release, utcnow

ITEMS = (
    ("10000000-0000-4000-8000-000000000001", "Golden Hour", "Shanaya’s Looks", "photo", "Premium", "Warm light and an unhurried afternoon.", "#b46b62", "#f2c490", None),
    ("10000000-0000-4000-8000-000000000002", "After Dark", "Date Night", "photo", "Premium Plus", "An evening of style and stories.", "#302642", "#9275a8", None),
    ("10000000-0000-4000-8000-000000000003", "Rose Garden", "Daily Moments", "photo", "Free", "A little softness for your day.", "#9c536e", "#edb6b0", None),
    ("10000000-0000-4000-8000-000000000004", "City Lights", "Date Night", "photo", "Premium", "A cinematic city evening.", "#303d61", "#e9a779", None),
    ("10000000-0000-4000-8000-000000000005", "Sunday Diary", "Daily Moments", "photo", "Premium", "A quiet Sunday diary.", "#69745b", "#d1b17c", None),
    ("10000000-0000-4000-8000-000000000006", "Soft Focus", "Shanaya’s Looks", "photo", "Premium Plus", "An abstract editorial still life.", "#744d63", "#dd9f9c", None),
)
RELEASES = (
    ("20000000-0000-4000-8000-000000000001", "Moonlit Stories", "Photo collection", "Stories", "2026-11-18T19:00:00+05:30", "Premium", "A collection of moonlit scenes and little mysteries.", ITEMS[0][0]),
    ("20000000-0000-4000-8000-000000000002", "Velvet Evenings", "Video diary", "Video Diaries", "2026-11-24T20:00:00+05:30", "Premium Plus", "A cinematic evening release.", ITEMS[1][0]),
    ("20000000-0000-4000-8000-000000000003", "Letters at Dawn", "Photo collection", "Stories", "2026-12-02T18:30:00+05:30", "Free", "A gentle early-morning story.", ITEMS[2][0]),
)

FEATURED_MOMENT_PHOTOS = (
    ("10000000-0000-4000-8000-000000000101", "Jaipur Courtyard Silk", "Shanaya’s Looks", "Free", "Morning sunlight through sandstone arches and breezy chikankari—my favorite way to start the week.", "shanaya-moment-01.jpg"),
    ("10000000-0000-4000-8000-000000000102", "Udaipur Lakeside Breeze", "Daily Moments", "Premium", "Lake breeze, emerald silk, and nowhere I'd rather be right now.", "shanaya-moment-02.jpg"),
    ("10000000-0000-4000-8000-000000000103", "Amber Fort Twilight", "Date Night", "Premium Plus", "Lanterns coming alive at dusk—tell me, would you join me up here tonight?", "shanaya-moment-03.jpg"),
    ("10000000-0000-4000-8000-000000000104", "Goa Villa Crochet", "Daily Moments", "Free", "Salt air, Portuguese tiles, and a little coastal mischief before noon.", "shanaya-moment-04.jpg"),
    ("10000000-0000-4000-8000-000000000105", "Malabar Sunset Drape", "Shanaya’s Looks", "Premium", "Draping six yards of sunset silk with a modern silhouette—yay or obsessed?", "shanaya-moment-05.jpg"),
    ("10000000-0000-4000-8000-000000000106", "Monsoon Chai Veranda", "Daily Moments", "Free", "Rain on the leaves and hot chai in hand—the only thing missing is you across the table.", "shanaya-moment-06.jpg"),
    ("10000000-0000-4000-8000-000000000107", "Atelier Swatch Muse", "Shanaya’s Looks", "Free", "Between fittings and silk swatches in my studio—guess which shade is winning?", "shanaya-moment-07.jpg"),
    ("10000000-0000-4000-8000-000000000108", "Lodhi Garden Stroll", "Daily Moments", "Premium", "Caught in afternoon sunbeams between studio errands. How's your day treating you?", "shanaya-moment-08.jpg"),
    ("10000000-0000-4000-8000-000000000109", "Khan Market Espresso", "Date Night", "Premium", "Ordered two espressos out of habit—looks like you owe me a coffee date.", "shanaya-moment-09.jpg"),
)


def svg(title: str, first: str, second: str) -> bytes:
    safe = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1050" role="img" aria-label="Original synthetic illustration: {safe}">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{first}"/><stop offset="1" stop-color="{second}"/></linearGradient><radialGradient id="r"><stop stop-color="#fff2df" stop-opacity=".86"/><stop offset="1" stop-color="#fff2df" stop-opacity="0"/></radialGradient></defs>
<rect width="900" height="1050" fill="url(#g)"/><circle cx="665" cy="260" r="280" fill="url(#r)"/><path d="M0 760 Q220 610 430 770 T900 720 V1050 H0Z" fill="#181521" fill-opacity=".56"/><path d="M50 870 Q280 720 520 870 T900 840" fill="none" stroke="#f4d7d2" stroke-opacity=".35" stroke-width="4"/><circle cx="140" cy="190" r="5" fill="#fff1df"/><circle cx="300" cy="280" r="3" fill="#fff1df"/><circle cx="780" cy="510" r="4" fill="#fff1df"/><text x="68" y="950" fill="#fff4ed" font-family="Georgia,serif" font-size="58">{safe}</text><text x="72" y="996" fill="#f4d7d2" font-family="sans-serif" font-size="18" letter-spacing="4">SYNTHETIC LOCAL PREVIEW</text></svg>'''.encode()


async def seed() -> tuple[int, int]:
    settings = load_settings()
    root: Path = settings.media_storage_dir.expanduser().resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    root.chmod(0o700)
    resources = build_resources(settings)
    media_count = release_count = 0
    try:
        async with resources.sessions() as db, db.begin():
            repo_public_dir = Path(__file__).resolve().parents[5] / "public"
            moments_dest_dir = root / "moments"
            moments_dest_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            base_photo_map = {
                "10000000-0000-4000-8000-000000000001": "shanaya-discover-1.jpg",
                "10000000-0000-4000-8000-000000000002": "shanaya-home-4.jpg",
                "10000000-0000-4000-8000-000000000003": "shanaya-discover-5.jpg",
                "10000000-0000-4000-8000-000000000004": "shanaya-discover-4.jpg",
                "10000000-0000-4000-8000-000000000005": "shanaya-home-2.jpg",
                "10000000-0000-4000-8000-000000000006": "shanaya-home-1.jpg",
            }
            for raw in ITEMS:
                identifier, title, collection, kind, plan, description, color_a, color_b, duration = raw
                real_name = base_photo_map.get(identifier)
                real_src = (repo_public_dir / real_name) if real_name else None
                if real_src is not None and real_src.is_file():
                    key = f"moments/{real_name}"
                    dest_file = root / key
                    if not dest_file.exists():
                        dest_file.write_bytes(real_src.read_bytes())
                    ctype = "image/jpeg"
                    is_synth = False
                    prov = "Shanaya editorial portrait"
                else:
                    key = f"synthetic-{identifier[-12:]}.svg"
                    path = root / key
                    if not path.exists():
                        content = svg(title, color_a, color_b)
                        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                        with os.fdopen(descriptor, "wb") as stream:
                            stream.write(content)
                    ctype = "image/svg+xml"
                    is_synth = True
                    prov = "Original synthetic local-development SVG illustration"

                existing = await db.get(CatalogMedia, UUID(identifier))
                if existing is None:
                    db.add(CatalogMedia(id=UUID(identifier), title=title, collection=collection, kind=kind,
                        required_plan=plan, category=collection, description=description,
                        preview_asset_key=key, full_asset_key=key, content_type=ctype, duration=duration,
                        status="published", synthetic=is_synth, provenance=prov,
                        created_at=utcnow(), updated_at=utcnow()))
                    media_count += 1
                elif not is_synth and (existing.content_type == "image/svg+xml" or existing.synthetic):
                    existing.preview_asset_key = key
                    existing.full_asset_key = key
                    existing.content_type = ctype
                    existing.synthetic = False
                    existing.provenance = prov
                    existing.updated_at = utcnow()

            # Fix any existing image-only CatalogMedia rows that were still tagged as video
            video_rows = (await db.scalars(select(CatalogMedia).where(CatalogMedia.kind == "video"))).all()
            for vrow in video_rows:
                asset_name = (vrow.full_asset_key or vrow.preview_asset_key or "").lower()
                is_video_file = asset_name.endswith((".mp4", ".webm", ".mov"))
                if not is_video_file:
                    vrow.kind = "photo"
                    vrow.duration = None
                    if vrow.collection == "Video Diaries":
                        new_col = "Daily Moments" if vrow.title == "Sunday Diary" else "Date Night"
                        vrow.collection = new_col
                        vrow.category = new_col
                    vrow.updated_at = utcnow()
            await db.flush()
            repo_moments_dir = Path(__file__).resolve().parents[5] / "public" / "moments"
            moments_dest_dir = root / "moments"
            moments_dest_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            base_ts = utcnow()
            for idx, raw in enumerate(FEATURED_MOMENT_PHOTOS):
                identifier, title, collection, plan, description, filename = raw
                src_file = repo_moments_dir / filename
                if not src_file.is_file():
                    continue
                asset_key = f"moments/{filename}"
                dest_file = root / asset_key
                if not dest_file.exists():
                    dest_file.write_bytes(src_file.read_bytes())
                existing = await db.get(CatalogMedia, UUID(identifier))
                if existing is None:
                    ts = base_ts + timedelta(seconds=idx)
                    db.add(CatalogMedia(
                        id=UUID(identifier),
                        title=title,
                        collection=collection,
                        kind="photo",
                        required_plan=plan,
                        category=collection,
                        description=description,
                        preview_asset_key=asset_key,
                        full_asset_key=asset_key,
                        content_type="image/jpeg",
                        duration=None,
                        status="published",
                        synthetic=False,
                        provenance="Gemini Indo-Western editorial portrait",
                        created_at=ts,
                        updated_at=ts,
                    ))
                    media_count += 1
            await db.flush()
            for raw in RELEASES:
                identifier, title, kind, category, release_at, plan, description, media_id = raw
                existing = await db.get(Release, UUID(identifier))
                if existing is None:
                    media = await db.get(CatalogMedia, UUID(media_id))
                    db.add(Release(id=UUID(identifier), title=title, kind=kind, category=category,
                        release_at=datetime.fromisoformat(release_at), required_plan=plan, description=description,
                        hero_asset_key=media.preview_asset_key if media else None, status="scheduled", synthetic=True,
                        provenance="Original synthetic local-development announcement", created_at=utcnow(), updated_at=utcnow()))
                    release_count += 1
    finally:
        await resources.close()
    return media_count, release_count


if __name__ == "__main__":
    added_media, added_releases = asyncio.run(seed())
    print(f"Added {added_media} synthetic media records and {added_releases} synthetic release records. Existing content was preserved.")
