"""Fail-closed helpers for isolated destructive Alembic tests.

This module is test-only. It never selects an application or development DB as
a fallback and only drops a database created and marked by the current fixture.
"""
from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
import uuid
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path
from typing import Any, Callable

import asyncpg
from sqlalchemy.engine import URL, make_url

from shanaya_api.core.settings import Settings
from shanaya_api.db.migrations import API_ROOT


OPT_IN_ENV = "SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS"
ADMIN_URL_ENV = "SHANAYA_MIGRATION_TEST_ADMIN_URL"
DATABASE_PREFIX = "shanaya_migration_test_"
MARKER_PREFIX = "shanaya-disposable-migration:v1:"


class UnsafeMigrationTarget(RuntimeError):
    """The configured target is not proven disposable and owned by this run."""


@dataclass(frozen=True)
class Endpoint:
    host: str
    port: int
    database: str
    username: str

    def same_database(self, other: "Endpoint") -> bool:
        return (self.host, self.port, self.database) == (other.host, other.port, other.database)

    @classmethod
    def from_url(cls, value: str | URL) -> "Endpoint":
        url = make_url(value) if isinstance(value, str) else value
        if url.drivername not in {"postgresql+asyncpg", "postgresql"}:
            raise UnsafeMigrationTarget("migration endpoint must use PostgreSQL")
        if not url.host or url.port is None or not url.database or not url.username:
            raise UnsafeMigrationTarget("migration endpoint needs explicit host, port, database, and role")
        if url.query:
            raise UnsafeMigrationTarget("migration endpoint query options are not accepted")
        try:
            is_local = url.host == "localhost" or ip_address(url.host).is_loopback
        except ValueError:
            is_local = False
        if not is_local:
            raise UnsafeMigrationTarget("migration database must be reached through a loopback host")
        # Collapse loopback aliases for identity comparisons: localhost and
        # 127.0.0.1 still reach the same local listener and database.
        return cls("loopback", url.port, url.database, url.username)


def validate_destructive_target(
    *,
    configured_url: str | URL,
    expected_url: str | URL,
    expected_database: str,
    expected_marker: str,
    observed_database: str | None,
    observed_oid: str | None,
    expected_oid: str | None,
    observed_marker: str | None,
    created_by_this_run: bool,
    protected_urls: tuple[str | URL, ...] = (),
) -> None:
    """Reject every target not freshly created, identity-matched, and marked."""
    target = Endpoint.from_url(configured_url)
    expected = Endpoint.from_url(expected_url)
    if target != expected:
        raise UnsafeMigrationTarget("configured migration target differs from this run's allocated target")
    if target.port == 5432:
        raise UnsafeMigrationTarget("default PostgreSQL port is forbidden for destructive migration tests")
    if not re.fullmatch(r"shanaya_migration_test_[0-9a-f]{32}", expected_database):
        raise UnsafeMigrationTarget("migration database name is not a unique run identifier")
    if target.database != expected_database or observed_database != expected_database:
        raise UnsafeMigrationTarget("observed database identity does not match this run's target")
    if not created_by_this_run:
        raise UnsafeMigrationTarget("pre-existing databases are never disposable migration targets")
    if expected_oid is None or observed_oid is None or observed_oid != expected_oid:
        raise UnsafeMigrationTarget("database OID does not match the newly allocated database")
    if not expected_marker.startswith(MARKER_PREFIX) or observed_marker != expected_marker:
        raise UnsafeMigrationTarget("database ownership marker is missing or incorrect")
    for value in protected_urls:
        if Endpoint.from_url(value).same_database(target):
            raise UnsafeMigrationTarget("migration target overlaps a protected database")


def destructive_migration_enabled(env: dict[str, str] | None = None) -> bool:
    source = os.environ if env is None else env
    return source.get(OPT_IN_ENV) == "1"


def build_alembic_environment(
    *,
    base_environment: dict[str, str],
    settings: Settings,
    admin_url: URL,
    database_name: str,
    test_env_file: Path,
) -> dict[str, str]:
    """Pin Alembic's resolved config to this run's database, without CLI secrets."""
    result = dict(base_environment)
    result["SHANAYA_ENV_FILE"] = str(test_env_file.resolve())
    result["SHANAYA_ENVIRONMENT"] = "test"
    result["SHANAYA_DB_HOST"] = admin_url.host or ""
    result["SHANAYA_DB_PORT"] = str(admin_url.port)
    result["SHANAYA_DB_NAME"] = database_name
    result["SHANAYA_DB_USER"] = settings.db_user
    result["SHANAYA_DB_PASSWORD"] = settings.db_password.get_secret_value()
    result["SHANAYA_POSTGRES_USER"] = admin_url.username or ""
    result["SHANAYA_POSTGRES_PASSWORD"] = admin_url.password or ""
    # The target is explicit; these names must not influence migration routing.
    result.pop("DATABASE_URL", None)
    return result


def run_alembic_once(
    *,
    direction: str,
    revision: str,
    env: dict[str, str],
    runner: Callable[..., Any] = subprocess.run,
) -> None:
    """Run one fixed migration command. A failure is surfaced without retry/fallback."""
    if (direction, revision) not in {("upgrade", "head"), ("downgrade", "base")}:
        raise UnsafeMigrationTarget("only the registered roundtrip commands are permitted")
    try:
        result = runner(
            [sys.executable, "-m", "alembic", direction, revision],
            cwd=API_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise RuntimeError("migration process could not be started; no fallback was attempted") from exc
    if result.returncode:
        raise RuntimeError("migration command failed; no retry or alternate endpoint was attempted")


class DisposableMigrationDatabase:
    """A per-run database guarded by a persistent PostgreSQL database comment."""

    def __init__(self, admin_url: URL, settings: Settings, test_env_file: Path):
        self.admin_url = admin_url
        self.settings = settings
        self.test_env_file = test_env_file
        self.run_id = uuid.uuid4().hex
        self.database_name = f"{DATABASE_PREFIX}{self.run_id}"
        self.marker = f"{MARKER_PREFIX}{self.run_id}"
        self.url = admin_url.set(database=self.database_name)
        self.created = False
        self.database_oid: str | None = None

    @classmethod
    def from_environment(cls) -> "DisposableMigrationDatabase":
        if not destructive_migration_enabled():
            raise UnsafeMigrationTarget(f"set {OPT_IN_ENV}=1 to opt in to disposable migration tests")
        raw_url = os.environ.get(ADMIN_URL_ENV)
        if not raw_url:
            raise UnsafeMigrationTarget(f"{ADMIN_URL_ENV} is required; no database fallback is available")
        admin_url = make_url(raw_url)
        endpoint = Endpoint.from_url(admin_url)
        if endpoint.database != "postgres":
            raise UnsafeMigrationTarget("admin URL must connect to the postgres maintenance database")
        if admin_url.password is None:
            raise UnsafeMigrationTarget("migration admin URL must contain an explicit password")
        if endpoint.port == 5432:
            raise UnsafeMigrationTarget("default PostgreSQL port is forbidden for migration tests")
        env_path_value = os.environ.get("SHANAYA_TEST_ENV_FILE")
        if not env_path_value:
            raise UnsafeMigrationTarget("SHANAYA_TEST_ENV_FILE is required for test-only settings")
        test_env_file = Path(env_path_value).resolve()
        if not test_env_file.is_file():
            raise UnsafeMigrationTarget("test settings file is unavailable")
        settings = Settings(_env_file=test_env_file)
        return cls(admin_url, settings, test_env_file)

    async def create(self, protected_urls: tuple[str | URL, ...] = ()) -> None:
        admin = self._connect_kwargs(self.admin_url)
        connection = await asyncpg.connect(**admin)
        try:
            exists = await connection.fetchval(
                "SELECT EXISTS (SELECT 1 FROM pg_database WHERE datname = $1)", self.database_name
            )
            if exists:
                raise UnsafeMigrationTarget("unique migration database unexpectedly exists")
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]{0,62}", self.settings.db_user):
                raise UnsafeMigrationTarget("application database role name is not a safe identifier")
            # Names and comment values are generated from a fixed prefix and a
            # lowercase UUID; no user-controlled SQL fragments enter here.
            await connection.execute(f'CREATE DATABASE "{self.database_name}" OWNER "{self.settings.db_user}"')
            self.created = True
            await connection.execute(
                f"COMMENT ON DATABASE \"{self.database_name}\" IS '{self.marker}'"
            )
            await self.verify(protected_urls)
        finally:
            await connection.close()

    @staticmethod
    def _connect_kwargs(url: URL) -> dict[str, Any]:
        return {
            "host": url.host,
            "port": url.port,
            "user": url.username,
            "password": url.password,
            "database": url.database,
            "timeout": 5,
        }

    async def verify(self, protected_urls: tuple[str | URL, ...] = ()) -> dict[str, str | None]:
        connection = await asyncpg.connect(**self._connect_kwargs(self.url))
        try:
            row = await connection.fetchrow(
                """SELECT current_database() AS database_name,
                          current_user AS role_name,
                          current_setting('port') AS server_port,
                          inet_server_addr()::text AS server_address,
                          d.oid::text AS database_oid,
                          shobj_description(d.oid, 'pg_database') AS marker
                   FROM pg_database AS d WHERE d.datname = current_database()"""
            )
            identity = dict(row)
            identity["role_name"] = str(identity["role_name"])
            identity["server_port"] = str(identity["server_port"])
            if self.database_oid is None:
                self.database_oid = identity["database_oid"]
            validate_destructive_target(
                configured_url=self.url,
                expected_url=self.url,
                expected_database=self.database_name,
                expected_marker=self.marker,
                observed_database=identity["database_name"],
                observed_oid=identity["database_oid"],
                expected_oid=self.database_oid,
                observed_marker=identity["marker"],
                created_by_this_run=self.created,
                protected_urls=protected_urls,
            )
            return identity
        finally:
            await connection.close()

    def alembic_env(self) -> dict[str, str]:
        return build_alembic_environment(
            base_environment=os.environ,
            settings=self.settings,
            admin_url=self.admin_url,
            database_name=self.database_name,
            test_env_file=self.test_env_file,
        )

    async def run(self, direction: str, revision: str,
                   protected_urls: tuple[str | URL, ...] = ()) -> None:
        await self.verify(protected_urls)
        await asyncio.to_thread(
            run_alembic_once,
            direction=direction,
            revision=revision,
            env=self.alembic_env(),
        )
        # Verify the connection target again after the subprocess has exited.
        await self.verify(protected_urls)

    async def drop(self, protected_urls: tuple[str | URL, ...] = ()) -> None:
        # Cleanup is allowed only for a database that still proves this run's
        # unique comment marker and OID. Never use DROP ... IF EXISTS/FORCE.
        await self.verify(protected_urls)
        connection = await asyncpg.connect(**self._connect_kwargs(self.admin_url))
        try:
            await connection.execute(f'DROP DATABASE "{self.database_name}"')
            self.created = False
        finally:
            await connection.close()


def integration_protected_urls(test_env_file: Path) -> tuple[URL, ...]:
    settings = Settings(_env_file=test_env_file)
    return (settings.database_url,)
