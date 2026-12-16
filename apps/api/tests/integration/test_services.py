import asyncio
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text

from shanaya_api.cache.redis import redis_available
from shanaya_api.core.resources import build_resources
from shanaya_api.db.session import get_database_session
from shanaya_api.main import create_app
from shanaya_api.db.migrations import expected_heads

pytestmark = pytest.mark.integration


async def fetch(settings, path="/v1/ready"):
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(path)
        assert app.state.resources.engine.pool.checkedout() == 0
    assert not hasattr(app.state, "resources")
    return response


async def test_postgres_17_and_non_superuser(live_resources):
    async with live_resources.engine.connect() as connection:
        version = int(await connection.scalar(text("SHOW server_version_num")))
        assert 170000 <= version < 180000
        assert await connection.scalar(text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")) is False


async def test_explicit_commit_rollback_and_session_cleanup(live_resources):
    table = "test_session_" + uuid4().hex
    async with live_resources.engine.begin() as connection:
        await connection.execute(text(f"CREATE TABLE {table} (id integer PRIMARY KEY)"))
    try:
        dependency = get_database_session(live_resources)
        session = await anext(dependency)
        await session.execute(text(f"INSERT INTO {table} VALUES (1)"))
        await dependency.aclose()
        async with live_resources.engine.connect() as connection:
            assert await connection.scalar(text(f"SELECT count(*) FROM {table}")) == 0

        dependency = get_database_session(live_resources)
        session = await anext(dependency)
        await session.execute(text(f"INSERT INTO {table} VALUES (2)"))
        await session.commit()
        await dependency.aclose()

        dependency = get_database_session(live_resources)
        session = await anext(dependency)
        await session.execute(text(f"INSERT INTO {table} VALUES (3)"))
        with pytest.raises(RuntimeError):
            await dependency.athrow(RuntimeError("test rollback"))
        async with live_resources.engine.connect() as connection:
            assert await connection.scalar(text(f"SELECT count(*) FROM {table}")) == 1
        assert live_resources.engine.pool.checkedout() == 0
    finally:
        async with live_resources.engine.begin() as connection:
            await connection.execute(text(f"DROP TABLE {table}"))


async def test_concurrent_sessions_are_separate(live_resources):
    async def query():
        dependency = get_database_session(live_resources)
        session = await anext(dependency)
        try:
            pid = await session.scalar(text("SELECT pg_backend_pid()"))
            await session.execute(text("SELECT pg_sleep(0.03)"))
            return id(session), pid
        finally:
            await dependency.aclose()

    first, second = await asyncio.gather(query(), query())
    assert first[0] != second[0]
    assert first[1] != second[1]
    assert live_resources.engine.pool.checkedout() == 0


async def test_real_redis_roundtrip(live_resources):
    key = "shanaya:test:" + uuid4().hex
    try:
        assert await live_resources.redis.ping()
        await live_resources.redis.set(key, "isolated-test", ex=10)
        assert await live_resources.redis.get(key) == "isolated-test"
        assert 0 < await live_resources.redis.ttl(key) <= 10
    finally:
        await live_resources.redis.delete(key)


async def test_readiness_all_services(integration_settings, schema_at_head):
    response = await fetch(integration_settings)
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok", "migrations": "ok", "redis": "ok"}}


async def test_readiness_rejects_wrong_migration(integration_settings, live_resources):
    async with live_resources.engine.begin() as connection:
        await connection.execute(text("UPDATE alembic_version SET version_num='test_not_current'"))
    try:
        response = await fetch(integration_settings)
        assert response.status_code == 503
        assert {"code": "not_current", "location": ["migrations"]} in response.json()["error"]["details"]
    finally:
        async with live_resources.engine.begin() as connection:
            await connection.execute(text("UPDATE alembic_version SET version_num=:revision"), {"revision": next(iter(expected_heads()))})


async def test_database_connection_failure(integration_settings, schema_at_head):
    response = await fetch(integration_settings.model_copy(update={"db_port": 1, "dependency_timeout": 0.2}))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "not_ready"


@pytest.mark.parametrize("required,status,label", [(False, 200, "degraded"), (True, 503, "not_ready")])
async def test_redis_outage_policy(integration_settings, schema_at_head, required, status, label):
    response = await fetch(integration_settings.model_copy(update={"redis_port": 1, "redis_required": required, "dependency_timeout": 0.2}))
    assert response.status_code == status
    assert (response.json()["status"] if status == 200 else response.json()["error"]["code"]) == label


async def test_redis_authentication_failure(integration_settings):
    settings = integration_settings.model_copy(update={"redis_password": integration_settings.redis_password.__class__("intentionally-incorrect-test-password")})
    resources = build_resources(settings)
    try:
        assert await redis_available(resources.redis, 0.5) is False
    finally:
        await resources.close()


async def test_health_with_real_unreachable_dependencies(integration_settings):
    response = await fetch(integration_settings.model_copy(update={"db_port": 1, "redis_port": 1}), "/v1/health")
    assert response.status_code == 200
