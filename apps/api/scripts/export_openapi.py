"""Deterministic contract export; no environment files or services required."""
import json
import sys
from pathlib import Path

from shanaya_api.core.settings import Settings
from shanaya_api.main import create_app

settings = Settings(_env_file=None, environment="test", db_user="contract",
                    db_name="contract", db_password="unused-offline",
                    redis_password="unused-offline", cors_origins=[])
document = json.dumps(create_app(settings).openapi(), indent=2, sort_keys=True) + "\n"
destination = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "contracts/openapi.json"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(document)
