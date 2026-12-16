"""Owner-local configuration for existing development membership tiers."""

import argparse
import json
import os
from pathlib import Path
import sys

API_ROOT = Path(__file__).resolve().parents[1]
if sys.platform == "darwin":
    _state = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
else:
    _state = Path.home() / ".local" / "share" / "shanaya" / "local-product"
os.environ.setdefault("SHANAYA_ENV_FILE", str(_state / ".env"))
sys.path.insert(0, str(API_ROOT / "src"))

from shanaya_api.core.settings import Environment, load_settings
from shanaya_api.membership.plans import (
    PlanConfigurationError,
    default_plan_config_path,
    load_plan_catalog,
    read_plan_overrides,
    write_plan_overrides,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Configure local display prices and usage limits for existing plans.")
    parser.add_argument("action", choices=("show", "set", "reset"))
    parser.add_argument("plan", nargs="?", choices=("free", "premium", "premium_plus"))
    parser.add_argument("--price-inr", type=int)
    parser.add_argument("--photos", type=int)
    parser.add_argument("--videos", type=int)
    return parser


def execute(args) -> int:
    settings = load_settings()
    if settings.environment != Environment.DEVELOPMENT:
        raise SystemExit("Membership plan configuration is restricted to local development.")
    path = settings.membership_plan_config_path.expanduser()
    expected = default_plan_config_path().parent.resolve()
    if path.name != "membership-plans.json" or path.parent.resolve() != expected:
        raise SystemExit("Plan configuration must remain in the private local application-support directory.")
    if args.action == "show":
        catalog = load_plan_catalog(path)
        print(json.dumps({"source": str(path), "plans": [
            {"code": p.code, "name": p.label, "price_inr_example": p.price_inr,
             "photo_unlocks_per_period": p.photos, "video_unlocks_per_period": p.videos,
             "features": list(p.features)} for p in catalog.plans]}, indent=2))
        return 0
    if args.plan is None:
        raise SystemExit(f"{args.action} requires a plan code.")
    if args.action == "set" and all(value is None for value in (args.price_inr, args.photos, args.videos)):
        raise SystemExit("set requires at least one of --price-inr, --photos, or --videos.")
    overrides = read_plan_overrides(path)
    if args.action == "reset":
        overrides.pop(args.plan, None)
    else:
        values = overrides.setdefault(args.plan, {})
        for key in ("price_inr", "photos", "videos"):
            value = getattr(args, key)
            if value is not None:
                values[key] = value
    write_plan_overrides(path, overrides)
    catalog = load_plan_catalog(path)
    selected = catalog.by_code[args.plan]
    print(json.dumps({"updated": args.plan, "price_inr_example": selected.price_inr,
                      "photo_unlocks_per_period": selected.photos,
                      "video_unlocks_per_period": selected.videos,
                      "restart_required": True}, indent=2))
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.action == "show" and args.plan is not None:
        parser.error("show takes no plan code")
    if args.action != "show" and args.plan is None:
        parser.error(f"{args.action} requires a plan code")
    if args.action == "reset" and any(value is not None for value in (args.price_inr, args.photos, args.videos)):
        parser.error("reset does not accept plan values")
    try:
        return execute(args)
    except (PlanConfigurationError, OSError) as exc:
        print(f"Plan configuration stopped ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
