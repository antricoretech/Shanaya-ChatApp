"""Owner-local controls for the synthetic development catalog."""
import argparse
import asyncio
import html
import ipaddress
import json
import os
import re
import sys
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = API_ROOT.parent.parent
if sys.platform == "darwin":
    _state = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
else:
    _state = Path.home() / ".local" / "share" / "shanaya" / "local-product"
os.environ.setdefault("SHANAYA_ENV_FILE", str(_state / ".env"))
sys.path.insert(0, str(API_ROOT / "src"))

from shanaya_api.core.resources import build_resources
from shanaya_api.core.settings import Environment, load_settings
from shanaya_api.db.models import CatalogMedia, EmailOutbox, Release, ReleaseReminder, User, utcnow

PLANS = Literal["Free", "Premium", "Premium Plus"]


class SyntheticMediaManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    collection: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=60)
    required_plan: PLANS = "Free"
    description: str = Field(min_length=1, max_length=500)
    color_start: str = "#744d63"
    color_end: str = "#dd9f9c"

    @field_validator("color_start", "color_end")
    @classmethod
    def hex_color_only(cls, value: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError("colors must use #RRGGBB format")
        return value.lower()


class SyntheticReleaseManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    kind: str = Field(min_length=1, max_length=60)
    category: str = Field(min_length=1, max_length=60)
    release_at: AwareDatetime
    required_plan: PLANS = "Free"
    description: str = Field(min_length=1, max_length=500)
    hero_media_id: UUID


def asset_exists(root: Path, key: str | None) -> bool:
    if not key or Path(key).name != key:
        return False
    path = (root / key).resolve()
    return root.resolve() in path.parents and path.is_file()


def require_local_catalog_environment(environment: Environment) -> None:
    if environment == Environment.PRODUCTION:
        raise SystemExit("Catalog operator commands are restricted to development and test environments.")


def require_original_synthetic(item: CatalogMedia | Release) -> None:
    if not item.synthetic or not item.provenance.startswith("Original synthetic local-development"):
        raise SystemExit("Only original synthetic local-development catalog records can be changed by this tool.")


def require_loopback_smtp(host: str) -> None:
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = host.lower() == "localhost"
    if not loopback:
        raise SystemExit("Reminder retries require a loopback SMTP host such as local Mailpit.")


def validate_reminder_retry(reminder, release, user, *, outbox_exists: bool) -> None:
    if reminder.status != "failed":
        raise SystemExit("Only failed reminder jobs can be retried.")
    if outbox_exists:
        raise SystemExit("Reminder still has an outbox entry; retry was not queued.")
    if user is None or user.status != "active":
        raise SystemExit("Reminder owner is unavailable or inactive; retry was not queued.")
    if release is None or release.status not in {"scheduled", "published"}:
        raise SystemExit("Reminder release is not available; retry was not queued.")
    require_original_synthetic(release)


def reminder_status_output(reminder, release) -> dict[str, str | int]:
    return {
        "reminder_id": str(reminder.id),
        "release_id": str(release.id),
        "release_title": release.title,
        "status": reminder.status,
        "attempts": reminder.attempts,
        "due_at": reminder.due_at.isoformat(),
    }


def load_manifest(path_value: str, schema: type[BaseModel]):
    try:
        return schema.model_validate(json.loads(Path(path_value).expanduser().read_text(encoding="utf-8")))
    except Exception:
        raise SystemExit("Synthetic catalog manifest is invalid or unavailable; no record was created.") from None


def synthetic_svg(title: str, color_start: str, color_end: str) -> bytes:
    safe = html.escape(title, quote=True)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1050" role="img" aria-label="Original synthetic illustration: {safe}">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{color_start}"/><stop offset="1" stop-color="{color_end}"/></linearGradient></defs>
<rect width="900" height="1050" fill="url(#g)"/><circle cx="665" cy="260" r="250" fill="#fff2df" fill-opacity=".38"/><path d="M0 760 Q220 610 430 770 T900 720 V1050 H0Z" fill="#181521" fill-opacity=".56"/><text x="68" y="940" fill="#fff4ed" font-family="Georgia,serif" font-size="48">{safe}</text><text x="72" y="994" fill="#f4d7d2" font-family="sans-serif" font-size="18" letter-spacing="4">SYNTHETIC LOCAL PREVIEW</text></svg>'''.encode()


async def execute(action: str, identifier: str | None) -> None:
    settings = load_settings()
    require_local_catalog_environment(settings.environment)
    if action == "seed":
        from shanaya_api.catalog.seed import seed
        media_count, release_count = await seed()
        print(f"Added {media_count} synthetic media records and {release_count} synthetic release records. Existing content was preserved.")
        return
    root = settings.media_storage_dir.expanduser().resolve()
    media_manifest = load_manifest(identifier or "", SyntheticMediaManifest) if action == "add-media" else None
    release_manifest = load_manifest(identifier or "", SyntheticReleaseManifest) if action == "add-release" else None
    resources = build_resources(settings)
    retry_queued = False
    created_asset: Path | None = None
    completion_message = "Catalog operation completed."
    try:
        async with resources.sessions() as db, db.begin():
            if action == "add-media":
                assert isinstance(media_manifest, SyntheticMediaManifest)
                root.mkdir(mode=0o700, parents=True, exist_ok=True)
                root.chmod(0o700)
                media_id = uuid4()
                asset_key = f"operator-synthetic-{media_id.hex}.svg"
                asset_path = root / asset_key
                descriptor = os.open(asset_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                created_asset = asset_path
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(synthetic_svg(media_manifest.title, media_manifest.color_start, media_manifest.color_end))
                db.add(CatalogMedia(
                    id=media_id, title=media_manifest.title, collection=media_manifest.collection,
                    kind="photo", required_plan=media_manifest.required_plan,
                    category=media_manifest.category, description=media_manifest.description,
                    preview_asset_key=asset_key, full_asset_key=asset_key,
                    content_type="image/svg+xml", status="draft", synthetic=True,
                    provenance="Original synthetic local-development operator SVG",
                ))
                completion_message = f"Created synthetic media draft {media_id}."
            elif action == "add-release":
                assert isinstance(release_manifest, SyntheticReleaseManifest)
                media = await db.get(CatalogMedia, release_manifest.hero_media_id)
                if media is None:
                    raise SystemExit("Hero media not found; release was not created.")
                require_original_synthetic(media)
                if media.content_type != "image/svg+xml" or not asset_exists(root, media.preview_asset_key):
                    raise SystemExit("Hero asset is unavailable; release was not created.")
                release_id = uuid4()
                db.add(Release(
                    id=release_id, title=release_manifest.title, kind=release_manifest.kind,
                    category=release_manifest.category, release_at=release_manifest.release_at,
                    required_plan=release_manifest.required_plan, description=release_manifest.description,
                    hero_asset_key=media.preview_asset_key, status="draft", synthetic=True,
                    provenance="Original synthetic local-development operator announcement",
                ))
                completion_message = f"Created synthetic release draft {release_id}."
            elif action == "list-reminders":
                query = select(ReleaseReminder, Release).join(
                    Release, Release.id == ReleaseReminder.release_id
                ).order_by(ReleaseReminder.due_at, ReleaseReminder.id).limit(200)
                if identifier:
                    query = query.where(ReleaseReminder.status == identifier)
                rows = (await db.execute(query)).all()
                for reminder, release in rows:
                    print(reminder_status_output(reminder, release))
                return
            elif action == "retry-reminder":
                require_loopback_smtp(settings.smtp_host)
                key = UUID(identifier or "")
                reminder = await db.get(ReleaseReminder, key)
                if reminder is None:
                    raise SystemExit("Reminder job not found.")
                release = await db.get(Release, reminder.release_id)
                user = await db.get(User, reminder.owner_id)
                outbox_exists = (await db.scalar(
                    select(EmailOutbox.id).where(EmailOutbox.reminder_id == reminder.id).limit(1)
                )) is not None
                validate_reminder_retry(reminder, release, user, outbox_exists=outbox_exists)
                reminder.status = "pending"
                reminder.attempts = 0
                reminder.due_at = utcnow()
                retry_queued = True
            elif action == "list":
                media = (await db.scalars(select(CatalogMedia).order_by(CatalogMedia.created_at, CatalogMedia.id))).all()
                releases = (await db.scalars(select(Release).order_by(Release.release_at, Release.id))).all()
                for item in media:
                    print(f"media\t{item.id}\t{item.status}\t{item.required_plan}\t{item.title}\tsynthetic={item.synthetic}")
                for item in releases:
                    print(f"release\t{item.id}\t{item.status}\t{item.required_plan}\t{item.title}\tsynthetic={item.synthetic}")
                return
            else:
                key = UUID(identifier or "")
                if action.endswith("media"):
                    item = await db.get(CatalogMedia, key)
                    if item is None:
                        raise SystemExit("Media record not found.")
                    require_original_synthetic(item)
                    if action == "publish-media":
                        if item.content_type != "image/svg+xml" or not asset_exists(root, item.preview_asset_key) or not asset_exists(root, item.full_asset_key):
                            raise SystemExit("Preview/full assets are missing or unsupported; record was not published.")
                        item.status = "published"
                    else:
                        item.status = "archived"
                else:
                    item = await db.get(Release, key)
                    if item is None:
                        raise SystemExit("Release record not found.")
                    require_original_synthetic(item)
                    if action == "publish-release":
                        if not asset_exists(root, item.hero_asset_key):
                            raise SystemExit("Only synthetic releases with a verified local poster can be published.")
                        item.status = "scheduled"
                    else:
                        item.status = "archived"
        if retry_queued:
            print("Failed synthetic reminder queued for the local worker.")
        else:
            print(completion_message)
    except BaseException:
        if created_asset is not None:
            created_asset.unlink(missing_ok=True)
        raise
    finally:
        await resources.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage synthetic local Shanaya catalog records.")
    parser.add_argument("action", choices=("seed", "list", "list-reminders", "retry-reminder", "add-media", "add-release", "publish-media", "archive-media", "publish-release", "archive-release"))
    parser.add_argument("id", nargs="?", help="record UUID, reminder status filter, or manifest path depending on action")
    args = parser.parse_args()
    if args.action in {"list", "seed"} and args.id is not None:
        parser.error("list and seed take no ID")
    if args.action == "list-reminders" and args.id not in {None, "pending", "queued", "sent", "failed"}:
        parser.error("list-reminders accepts only pending, queued, sent, or failed as its optional filter")
    if args.action not in {"list", "seed", "list-reminders"} and args.id is None:
        parser.error("this action requires an ID")
    try:
        asyncio.run(execute(args.action, args.id))
        return 0
    except SystemExit:
        raise
    except Exception as exc:
        print(f"Catalog operation stopped ({type(exc).__name__}); no external content was ingested.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
