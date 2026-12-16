"""Run backend or Playwright tests against a fresh, marked PostgreSQL DB.

Uses the same fail-closed database ownership helper as disposable migration
tests. Existing development and shared test databases are protected and never
migrated by this runner.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from redis.asyncio import Redis
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
sys.path.insert(0, str(API / "src"))
sys.path.insert(0, str(API / "tests"))

from migration_safety import (  # noqa: E402
    DisposableMigrationDatabase,
    integration_protected_urls,
)
from shanaya_api.core.settings import Environment, Settings  # noqa: E402


def read_env(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text().splitlines():
        item = line.strip()
        if not item or item.startswith("#") or "=" not in item:
            continue
        key, value = item.split("=", 1)
        result[key.strip()] = value.strip().strip("\"'")
    return result


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser(description=__doc__)
    value.add_argument("--env-file", type=Path, default=API / ".env.test")
    value.add_argument("--suite", choices=("api", "browser"), default="browser")
    value.add_argument("--config", default="playwright.config.ts")
    value.add_argument("test_args", nargs=argparse.REMAINDER,
                       help="optional pytest targets/options for API runs or Playwright arguments for browser runs")
    return value


async def run(args: argparse.Namespace) -> int:
    env_path = args.env_file.resolve()
    if not env_path.is_file():
        raise RuntimeError("The private browser test environment file is missing.")
    values = read_env(env_path)
    settings = Settings(_env_file=env_path)
    if settings.environment != Environment.TEST or not settings.db_name.endswith("_test"):
        raise RuntimeError("Refusing browser tests: the base environment must target a *_test database.")
    if settings.private_memory_enabled or settings.private_memory_semantic_enabled or settings.knowledge_rag_enabled:
        raise RuntimeError("Refusing regression tests with private memory or RAG enabled.")
    if settings.db_port == 5432 or settings.redis_port == 6379:
        raise RuntimeError("Refusing browser tests on default PostgreSQL or Redis ports.")
    if not values.get("SHANAYA_POSTGRES_USER") or not values.get("SHANAYA_POSTGRES_PASSWORD"):
        raise RuntimeError("The private test environment is missing its PostgreSQL admin credentials.")
    mailpit_port = values.get("SHANAYA_MAILPIT_UI_PORT")
    if not mailpit_port or not mailpit_port.isdigit():
        raise RuntimeError("The private test environment is missing its Mailpit UI port.")

    admin_url = URL.create(
        "postgresql+asyncpg",
        username=values["SHANAYA_POSTGRES_USER"],
        password=values["SHANAYA_POSTGRES_PASSWORD"],
        host=settings.db_host,
        port=settings.db_port,
        database="postgres",
    )
    protected = integration_protected_urls(env_path)

    # The migration helper accepts only explicitly opted-in, loopback,
    # uniquely named databases and verifies its per-run comment marker and OID.
    os.environ["SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS"] = "1"
    os.environ["SHANAYA_MIGRATION_TEST_ADMIN_URL"] = admin_url.render_as_string(hide_password=False)
    os.environ["SHANAYA_TEST_ENV_FILE"] = str(env_path)
    database = DisposableMigrationDatabase.from_environment()
    try:
        await database.create(protected)
        await database.run("upgrade", "head", protected)

        redis = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
        try:
            await redis.ping()
        finally:
            await redis.aclose()
        mailpit_url = f"http://127.0.0.1:{mailpit_port}"
        import httpx
        response = httpx.get(f"{mailpit_url}/api/v1/info", timeout=3)
        response.raise_for_status()

        with tempfile.TemporaryDirectory(prefix="shanaya-isolated-test-env-") as temporary:
            private_dir = Path(temporary)
            private_dir.chmod(0o700)
            test_env = private_dir / "browser.env"
            lines = env_path.read_text().splitlines()
            replaced = 0
            output: list[str] = []
            for line in lines:
                if line.startswith("SHANAYA_DB_NAME="):
                    output.append(f"SHANAYA_DB_NAME={database.database_name}")
                    replaced += 1
                else:
                    output.append(line)
            if replaced != 1:
                raise RuntimeError("The base test environment must define SHANAYA_DB_NAME exactly once.")
            test_env.write_text("\n".join(output) + "\n")
            test_env.chmod(0o600)

            child_env = {
                **os.environ,
                "SHANAYA_ENV_FILE": str(test_env),
                "SHANAYA_TEST_ENV_FILE": str(test_env),
            }
            if args.suite == "browser":
                child_env["SHANAYA_MAILPIT_URL"] = mailpit_url
                command = ["npx", "playwright", "test", "--config", args.config]
            else:
                # The runner's opt-in only creates its per-run database. Keep
                # destructive roundtrip and live-model tests explicitly skipped
                # unless their own controls are requested in another task.
                child_env.pop("SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS", None)
                child_env.pop("SHANAYA_MIGRATION_TEST_ADMIN_URL", None)
                targets = [item for item in args.test_args if item != "--"] or ["apps/api/tests"]
                command = ["uv", "run", "--project", "apps/api", "--locked", "pytest", *targets]
            if args.suite == "browser":
                command.extend(item for item in args.test_args if item != "--")
            print(f"{args.suite} tests use fresh marked database {database.database_name} (OID {database.database_oid}).", flush=True)
            result = subprocess.run(command, cwd=ROOT, env=child_env, check=False)
    finally:
        if database.created:
            try:
                await database.drop(protected)
                print("Dropped only the fresh per-run browser database after marker/OID verification.")
            except Exception as exc:
                print(f"The marked per-run database was preserved because safe cleanup could not be verified ({type(exc).__name__}).", file=sys.stderr)
                raise
    return result.returncode


def main() -> int:
    args = parser().parse_args()
    try:
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"Isolated browser runner stopped safely: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
