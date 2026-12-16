import json
from pathlib import Path
import stat

import pytest

from shanaya_api.membership.plans import (
    DEFAULT_CATALOG,
    PlanConfigurationError,
    load_plan_catalog,
    read_plan_overrides,
    write_plan_overrides,
)
from shanaya_api.main import create_app


def test_default_plan_catalog_preserves_approved_tier_values():
    assert [(p.code, p.label, p.price_inr, p.photos, p.videos) for p in DEFAULT_CATALOG.plans] == [
        ("free", "Free", 0, 3, 1),
        ("premium", "Premium", 399, 20, 5),
        ("premium_plus", "Premium Plus", 799, 60, 15),
    ]


def test_owner_only_override_changes_runtime_values_but_not_tier_identity(tmp_path: Path):
    path = tmp_path / "membership-plans.json"
    write_plan_overrides(path, {"premium": {"price_inr": 499, "photos": 22}})

    catalog = load_plan_catalog(path)
    premium = catalog.by_code["premium"]
    assert (premium.label, premium.price_inr, premium.photos, premium.videos) == ("Premium", 499, 22, 5)
    assert premium.features[1:3] == ("22 photo unlocks per month", "5 video unlocks per month")
    assert catalog.by_label["Premium Plus"].code == "premium_plus"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert read_plan_overrides(path) == {"premium": {"price_inr": 499, "photos": 22}}


def test_application_factory_loads_local_plan_override(settings, tmp_path: Path):
    path = tmp_path / "membership-plans.json"
    write_plan_overrides(path, {"premium_plus": {"videos": 18}})
    from shanaya_api.core.settings import Environment
    app = create_app(settings.model_copy(update={
        "environment": Environment.DEVELOPMENT,
        "membership_plan_config_path": path,
    }))
    assert app.state.plan_catalog.by_code["premium_plus"].videos == 18


def test_non_development_application_ignores_local_plan_override(settings, tmp_path: Path):
    path = tmp_path / "membership-plans.json"
    write_plan_overrides(path, {"premium": {"photos": 999}})
    app = create_app(settings.model_copy(update={"membership_plan_config_path": path}))
    assert app.state.plan_catalog.by_code["premium"].photos == 20


def test_missing_file_uses_approved_defaults(tmp_path: Path):
    assert load_plan_catalog(tmp_path / "missing.json") == DEFAULT_CATALOG


@pytest.mark.parametrize("document", [
    {"schema_version": 1, "plans": {"ultra": {"photos": 1}}},
    {"schema_version": 1, "plans": {"premium": {"label": "Changed"}}},
    {"schema_version": 1, "plans": {"free": {"price_inr": 10}}},
    {"schema_version": 1, "plans": {"premium": {"price_inr": 0}}},
    {"schema_version": 1, "plans": {"premium": {"videos": -1}}},
    {"schema_version": 1, "plans": {"premium": {"photos": True}}},
])
def test_invalid_override_fails_closed(tmp_path: Path, document):
    path = tmp_path / "membership-plans.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    path.chmod(0o600)
    with pytest.raises(PlanConfigurationError):
        load_plan_catalog(path)


def test_group_or_world_readable_override_is_rejected(tmp_path: Path):
    path = tmp_path / "membership-plans.json"
    path.write_text('{"schema_version":1,"plans":{}}', encoding="utf-8")
    path.chmod(0o644)
    with pytest.raises(PlanConfigurationError, match="owner-only"):
        load_plan_catalog(path)


def test_symlinked_plan_configuration_is_rejected(tmp_path: Path):
    target = tmp_path / "target.json"
    target.write_text('{"schema_version":1,"plans":{}}', encoding="utf-8")
    target.chmod(0o600)
    link = tmp_path / "membership-plans.json"
    link.symlink_to(target)
    with pytest.raises(PlanConfigurationError, match="symlink"):
        load_plan_catalog(link)
