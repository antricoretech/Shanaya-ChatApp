"""Destructive migration coverage on a separately allocated database only."""
import asyncpg
import pytest

from shanaya_api.db.models import APP_TABLES
from shanaya_api.db.migrations import expected_heads

pytestmark = pytest.mark.integration


async def row_counts(settings):
    connection = await asyncpg.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password.get_secret_value(),
        database=settings.db_name,
    )
    try:
        tables = set(await connection.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public'"))
        table_names = {row["tablename"] for row in tables}
        counts = {}
        for name in ("users", "conversations", "messages", "generations"):
            if name in table_names:
                counts[name] = await connection.fetchval(f'SELECT count(*) FROM "{name}"')
        return counts
    finally:
        await connection.close()


async def migration_tables(database):
    connection = await asyncpg.connect(**database._connect_kwargs(database.url))
    try:
        rows = await connection.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        return {row["tablename"] for row in rows}
    finally:
        await connection.close()


@pytest.mark.asyncio
async def test_migration_roundtrip_is_fresh_marked_and_preserves_protected_database(
    migration_database, integration_settings
):
    database = migration_database
    protected_url = integration_settings.database_url
    assert database.url.database != integration_settings.db_name
    before = await row_counts(integration_settings)
    identity = await database.verify((protected_url,))
    assert identity["database_name"] == database.database_name
    assert identity["marker"] == database.marker

    await database.run("upgrade", "head", (protected_url,))
    assert await migration_tables(database) == APP_TABLES | {"alembic_version"}

    await database.run("downgrade", "base", (protected_url,))
    connection = await asyncpg.connect(**database._connect_kwargs(database.url))
    try:
        assert await connection.fetchval("SELECT count(*) FROM alembic_version") == 0
    finally:
        await connection.close()

    await database.run("upgrade", "head", (protected_url,))
    connection = await asyncpg.connect(**database._connect_kwargs(database.url))
    try:
        revisions = {row["version_num"] for row in await connection.fetch("SELECT version_num FROM alembic_version")}
    finally:
        await connection.close()
    assert revisions == expected_heads()
    assert await migration_tables(database) == APP_TABLES | {"alembic_version"}
    assert await row_counts(integration_settings) == before
