"""Local membership plan definitions and private development overrides."""

from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from typing import Any


@dataclass(frozen=True)
class Plan:
    code: str
    label: str
    price_inr: int
    photos: int
    videos: int
    features: tuple[str, ...]


DEFAULT_PLANS = (
    Plan("free", "Free", 0, 3, 1, ("AI chat preview", "3 photo previews per month", "1 video preview per month", "Release calendar")),
    Plan("premium", "Premium", 399, 20, 5, ("Extended AI chat", "20 photo unlocks per month", "5 video unlocks per month", "Premium collections")),
    Plan("premium_plus", "Premium Plus", 799, 60, 15, ("Extended AI chat", "60 photo unlocks per month", "15 video unlocks per month", "All eligible collections")),
)
_DEFAULT_BY_CODE = {plan.code: plan for plan in DEFAULT_PLANS}
CONFIG_SCHEMA_VERSION = 1


class PlanConfigurationError(ValueError):
    """A local plan override is unsafe or invalid."""


def _current_uid() -> int:
    return os.geteuid() if hasattr(os, "geteuid") else os.getuid()


def _require_owner_only_file(path: Path) -> None:
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or path.is_symlink():
        raise PlanConfigurationError("Plan configuration must be a regular non-symlink file.")
    if info.st_uid != _current_uid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise PlanConfigurationError("Plan configuration must be owned by the current user with owner-only permissions (0600).")


@dataclass(frozen=True)
class PlanCatalog:
    plans: tuple[Plan, ...]

    @property
    def by_code(self) -> dict[str, Plan]:
        return {plan.code: plan for plan in self.plans}

    @property
    def by_label(self) -> dict[str, Plan]:
        return {plan.label: plan for plan in self.plans}

    def effective(self, subscription) -> Plan:
        if (subscription is None or subscription.status != "active"
                or subscription.current_period_end <= datetime.now(timezone.utc)):
            return self.by_code["free"]
        return self.by_code.get(subscription.plan_code, self.by_code["free"])


DEFAULT_CATALOG = PlanCatalog(DEFAULT_PLANS)
# Compatibility exports for code that needs the untouched approved defaults.
PLANS = DEFAULT_PLANS
PLAN_BY_CODE = _DEFAULT_BY_CODE
PLAN_BY_LABEL = {plan.label: plan for plan in DEFAULT_PLANS}


def default_plan_config_path() -> Path:
    if sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
    else:
        root = Path.home() / ".local" / "share" / "shanaya" / "local-product"
    return root / "membership-plans.json"


def _validated_overrides(document: Any) -> dict[str, dict[str, int]]:
    if not isinstance(document, dict) or set(document) != {"schema_version", "plans"}:
        raise PlanConfigurationError("Plan configuration must contain only schema_version and plans.")
    if document["schema_version"] != CONFIG_SCHEMA_VERSION:
        raise PlanConfigurationError("Unsupported plan configuration version.")
    values = document["plans"]
    if not isinstance(values, dict) or values.keys() - _DEFAULT_BY_CODE.keys():
        raise PlanConfigurationError("Plan configuration contains an unknown plan.")
    result: dict[str, dict[str, int]] = {}
    for code, override in values.items():
        if not isinstance(override, dict) or not override or override.keys() - {"price_inr", "photos", "videos"}:
            raise PlanConfigurationError(f"Invalid override for {code}.")
        checked: dict[str, int] = {}
        for name, value in override.items():
            if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 100_000:
                raise PlanConfigurationError(f"{code}.{name} must be an integer between 0 and 100000.")
            checked[name] = value
        price = checked.get("price_inr", _DEFAULT_BY_CODE[code].price_inr)
        if (code == "free" and price != 0) or (code != "free" and price == 0):
            raise PlanConfigurationError("The Free plan must remain zero-priced; paid plans need a positive display example.")
        result[code] = checked
    return result


def read_plan_overrides(path: Path | None = None) -> dict[str, dict[str, int]]:
    config_path = (path or default_plan_config_path()).expanduser()
    if not config_path.exists():
        return {}
    _require_owner_only_file(config_path)
    try:
        return _validated_overrides(json.loads(config_path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PlanConfigurationError("Plan configuration could not be read safely.") from exc


def load_plan_catalog(path: Path | None = None) -> PlanCatalog:
    """Load an optional owner-only local override, otherwise use approved defaults."""
    config_path = (path or default_plan_config_path()).expanduser()
    overrides = read_plan_overrides(config_path)
    plans = []
    for default in DEFAULT_PLANS:
        plan = replace(default, **overrides.get(default.code, {}))
        photo_word = "preview" if plan.code == "free" else "unlock"
        video_word = photo_word
        photo_word += "s" if plan.photos != 1 else ""
        video_word += "s" if plan.videos != 1 else ""
        features = (
            plan.features[0],
            f"{plan.photos} photo {photo_word} per month",
            f"{plan.videos} video {video_word} per month",
            *plan.features[3:],
        )
        plans.append(replace(plan, features=features))
    return PlanCatalog(tuple(plans))


def write_plan_overrides(path: Path, overrides: dict[str, dict[str, int]]) -> None:
    """Atomically write a validated owner-only local configuration file."""
    config_path = path.expanduser()
    if config_path.is_symlink():
        raise PlanConfigurationError("Refusing to replace a symlinked plan configuration.")
    if config_path.exists():
        _require_owner_only_file(config_path)
    document = {"schema_version": CONFIG_SCHEMA_VERSION, "plans": overrides}
    _validated_overrides(document)
    config_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    parent_info = config_path.parent.stat()
    if not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_uid != _current_uid():
        raise PlanConfigurationError("Plan configuration directory must be owned by the current user.")
    config_path.parent.chmod(0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{config_path.name}.", dir=config_path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2, sort_keys=True)
            stream.write("\n")
        temporary.chmod(0o600)
        temporary.replace(config_path)
    finally:
        temporary.unlink(missing_ok=True)


def effective_plan(subscription, catalog: PlanCatalog = DEFAULT_CATALOG) -> Plan:
    return catalog.effective(subscription)
