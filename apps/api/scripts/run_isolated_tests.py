"""Run API tests with config read from one explicit private test env file.

This keeps shell-level SHANAYA_* variables from silently overriding the file's
database identity. The migration admin URL is read from that file and injected
only into the child test process; credentials are never printed or passed on
the command line.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

API_ROOT = Path(__file__).resolve().parents[1]
TEST_ENV = "SHANAYA_TEST_ENV_FILE"
OPT_IN = "SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS"
ADMIN_URL = "SHANAYA_MIGRATION_TEST_ADMIN_URL"


def test_environment(source: dict[str, str], env_file: Path) -> dict[str, str]:
    """Return a clean test process environment with no ambient DB overrides."""
    result = {key: value for key, value in source.items() if not key.startswith("SHANAYA_")}
    result[TEST_ENV] = str(env_file.resolve())
    if source.get(OPT_IN) == "1":
        result[OPT_IN] = "1"
        config = dotenv_values(env_file)
        admin = source.get(ADMIN_URL) or config.get(ADMIN_URL)
        if not admin:
            raise ValueError(f"{ADMIN_URL} is required when destructive migration tests are opted in")
        result[ADMIN_URL] = str(admin)
    return result


def main() -> int:
    env_value = os.environ.get(TEST_ENV)
    if not env_value:
        raise SystemExit(f"Set {TEST_ENV} to the private test settings file")
    env_file = Path(env_value).resolve()
    if not env_file.is_file():
        raise SystemExit("The configured private test settings file does not exist")
    try:
        env = test_environment(dict(os.environ), env_file)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    args = sys.argv[1:] or ["tests"]
    return subprocess.run([sys.executable, "-m", "pytest", *args], cwd=API_ROOT, env=env, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
