import os
import re
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio

from shanaya_api.core.resources import build_resources
from shanaya_api.core.settings import Environment, Settings
from shanaya_api.db.migrations import API_ROOT, expected_heads
from tests.migration_safety import (
    ADMIN_URL_ENV,
    OPT_IN_ENV,
    DisposableMigrationDatabase,
    integration_protected_urls,
)


@pytest.fixture(scope="session")
def integration_settings():
    path = Path(os.environ.get("SHANAYA_TEST_ENV_FILE", API_ROOT / ".env.test")).resolve()
    if not path.exists():
        pytest.fail("Integration services must be configured: generate .env.test and start the isolated Compose project")
    settings = Settings(_env_file=path)
    unique_marked = bool(re.fullmatch(r"shanaya_migration_test_[0-9a-f]{32}", settings.db_name))
    if (settings.environment != Environment.TEST or not (settings.db_name.endswith("_test") or unique_marked)
            or settings.db_port == 5432 or settings.redis_port == 6379):
        pytest.fail("Refusing integration tests without a separate test database and non-development ports")
    dev_path = API_ROOT / ".env"
    if dev_path.exists():
        dev = Settings(_env_file=dev_path)
        if settings.database_url == dev.database_url or settings.redis_url == dev.redis_url:
            pytest.fail("Integration and development connections must differ")
    return settings


@pytest_asyncio.fixture
async def schema_at_head(integration_settings):
    """Read-only schema preflight. Shared API test databases are never migrated here."""
    connection = await asyncpg.connect(
        host=integration_settings.db_host,
        port=integration_settings.db_port,
        user=integration_settings.db_user,
        password=integration_settings.db_password.get_secret_value(),
        database=integration_settings.db_name,
        timeout=5,
    )
    try:
        exists = await connection.fetchval(
            "SELECT to_regclass('public.alembic_version') IS NOT NULL"
        )
        if not exists:
            pytest.fail("test database is not migrated; migrate a new isolated test database before running the suite")
        revisions = await connection.fetch("SELECT version_num FROM alembic_version")
        actual = {row["version_num"] for row in revisions}
        if actual != expected_heads() and actual != {"0012_private_memory_semantic"}:
            pytest.fail("test database is not at the current Alembic head; migrations are not run by the API test harness")
    finally:
        await connection.close()


@pytest_asyncio.fixture
async def migration_database(integration_settings):
    """Create one marked, unique database for the destructive roundtrip test."""
    if os.environ.get(OPT_IN_ENV) != "1":
        pytest.skip(f"explicit opt-in required: {OPT_IN_ENV}=1")
    if not os.environ.get(ADMIN_URL_ENV):
        pytest.fail(f"{ADMIN_URL_ENV} is required when destructive migration tests are opted in")
    database = DisposableMigrationDatabase.from_environment()
    protected = integration_protected_urls(
        Path(os.environ["SHANAYA_TEST_ENV_FILE"]).resolve()
    )
    try:
        await database.create(protected)
    except Exception as exc:
        pytest.fail(f"could not safely allocate a unique migration database: {type(exc).__name__}")
    try:
        yield database
    finally:
        await database.drop(protected)


@pytest_asyncio.fixture
async def live_resources(integration_settings, schema_at_head):
    resources = build_resources(integration_settings)
    try:
        yield resources
    finally:
        await resources.close()
