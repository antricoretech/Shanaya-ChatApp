import importlib.util
from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "catalog_admin.py"
_SPEC = importlib.util.spec_from_file_location("shanaya_catalog_admin_cli", _SCRIPT)
assert _SPEC and _SPEC.loader
catalog_admin = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(catalog_admin)


def test_catalog_operator_refuses_production():
    with pytest.raises(SystemExit, match="restricted to development and test"):
        catalog_admin.require_local_catalog_environment(catalog_admin.Environment.PRODUCTION)


@pytest.mark.parametrize("environment", [catalog_admin.Environment.DEVELOPMENT, catalog_admin.Environment.TEST])
def test_catalog_operator_accepts_local_environments(environment):
    catalog_admin.require_local_catalog_environment(environment)


@pytest.mark.parametrize(
    ("synthetic", "provenance"),
    [
        (False, "Original synthetic local-development illustration"),
        (True, "External content, rights pending"),
    ],
)
def test_catalog_mutation_refuses_non_original_records(synthetic, provenance):
    item = type("CatalogRecord", (), {"synthetic": synthetic, "provenance": provenance})()
    with pytest.raises(SystemExit, match="Only original synthetic"):
        catalog_admin.require_original_synthetic(item)


def test_catalog_mutation_accepts_original_synthetic_records():
    item = type("CatalogRecord", (), {
        "synthetic": True,
        "provenance": "Original synthetic local-development SVG illustration",
    })()
    catalog_admin.require_original_synthetic(item)


def _retry_fixtures(**overrides):
    release = SimpleNamespace(
        synthetic=True,
        provenance="Original synthetic local-development announcement",
        status="scheduled",
    )
    user = SimpleNamespace(status="active")
    reminder = SimpleNamespace(status="failed")
    for key, value in overrides.items():
        target, attribute = key.split("__", 1)
        setattr({"release": release, "user": user, "reminder": reminder}[target], attribute, value)
    return reminder, release, user


def test_failed_synthetic_reminder_can_be_retried_without_outbox():
    catalog_admin.validate_reminder_retry(*_retry_fixtures(), outbox_exists=False)


@pytest.mark.parametrize(
    ("overrides", "outbox_exists", "message"),
    [
        ({"reminder__status": "queued"}, False, "Only failed reminder"),
        ({}, True, "still has an outbox"),
        ({"user__status": "deactivated"}, False, "unavailable or inactive"),
        ({"release__status": "archived"}, False, "not available"),
        ({"release__synthetic": False}, False, "Only original synthetic"),
    ],
)
def test_reminder_retry_requires_failed_local_synthetic_job(overrides, outbox_exists, message):
    with pytest.raises(SystemExit, match=message):
        catalog_admin.validate_reminder_retry(
            *_retry_fixtures(**overrides), outbox_exists=outbox_exists
        )


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
def test_reminder_retry_accepts_loopback_smtp(host):
    catalog_admin.require_loopback_smtp(host)


def test_reminder_retry_refuses_external_smtp():
    with pytest.raises(SystemExit, match="loopback SMTP"):
        catalog_admin.require_loopback_smtp("mail.example.com")


def test_reminder_status_omits_owner_and_recipient_fields():
    reminder_id, release_id = uuid4(), uuid4()
    reminder = SimpleNamespace(
        id=reminder_id, owner_id=uuid4(), status="failed", attempts=5,
        due_at=datetime.now(timezone.utc), email="private@example.com",
    )
    release = SimpleNamespace(id=release_id, title="Synthetic release")
    result = catalog_admin.reminder_status_output(reminder, release)
    assert set(result) == {"reminder_id", "release_id", "release_title", "status", "attempts", "due_at"}
    assert "private@example.com" not in repr(result)


def test_synthetic_media_manifest_preserves_existing_plan_names_and_rejects_extra_fields():
    manifest = catalog_admin.SyntheticMediaManifest.model_validate({
        "title": "Velvet Garden",
        "collection": "Moments",
        "category": "Stories",
        "required_plan": "Premium Plus",
        "description": "An original synthetic local illustration.",
    })
    assert manifest.required_plan == "Premium Plus"
    with pytest.raises(Exception):
        catalog_admin.SyntheticMediaManifest.model_validate({
            "title": "New Tier Test",
            "collection": "Moments",
            "category": "Stories",
            "required_plan": "Ultra",
            "description": "Invalid plan names are rejected.",
        })
    with pytest.raises(Exception):
        catalog_admin.SyntheticMediaManifest.model_validate({
            "title": "Unknown Field",
            "collection": "Moments",
            "category": "Stories",
            "description": "Extra fields are rejected.",
            "external_asset_url": "https://example.invalid/asset.svg",
        })


def test_synthetic_media_manifest_accepts_only_safe_hex_colors():
    with pytest.raises(Exception):
        catalog_admin.SyntheticMediaManifest.model_validate({
            "title": "Unsafe Color",
            "collection": "Moments",
            "category": "Stories",
            "description": "Colors are inserted into SVG paint attributes.",
            "color_start": "red\" onload=alert(1)",
        })


def test_synthetic_svg_escapes_operator_supplied_title():
    content = catalog_admin.synthetic_svg('A "quoted" & gentle <moment>', "#112233", "#aabbcc").decode()
    assert '&quot;quoted&quot; &amp; gentle &lt;moment&gt;' in content
    assert "onload=alert" not in content


def test_synthetic_release_manifest_requires_timezone_and_existing_tier():
    data = {
        "title": "Letters at Dawn",
        "kind": "Photo collection",
        "category": "Stories",
        "release_at": "2026-11-24T20:00:00+05:30",
        "required_plan": "Free",
        "description": "Original fictional local announcement.",
        "hero_media_id": str(uuid4()),
    }
    assert catalog_admin.SyntheticReleaseManifest.model_validate(data).release_at.utcoffset().total_seconds() != 0
    data["release_at"] = "2026-11-24T20:00:00"
    with pytest.raises(Exception):
        catalog_admin.SyntheticReleaseManifest.model_validate(data)


def test_manifest_loader_refuses_invalid_and_unavailable_files(tmp_path):
    manifest = tmp_path / "media.json"
    manifest.write_text(json.dumps({"title": "", "extra": True}))
    with pytest.raises(SystemExit, match="invalid or unavailable"):
        catalog_admin.load_manifest(str(manifest), catalog_admin.SyntheticMediaManifest)
    with pytest.raises(SystemExit, match="invalid or unavailable"):
        catalog_admin.load_manifest(str(tmp_path / "missing.json"), catalog_admin.SyntheticMediaManifest)
