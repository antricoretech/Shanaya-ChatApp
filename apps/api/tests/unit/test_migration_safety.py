import sys

import pytest
from sqlalchemy.engine import URL

from tests.migration_safety import (
    DATABASE_PREFIX,
    MARKER_PREFIX,
    ADMIN_URL_ENV,
    OPT_IN_ENV,
    UnsafeMigrationTarget,
    DisposableMigrationDatabase,
    build_alembic_environment,
    destructive_migration_enabled,
    run_alembic_once,
    validate_destructive_target,
)
from shanaya_api.core.settings import Settings
from scripts.run_isolated_tests import test_environment as build_test_environment


RUN_ID = "a" * 32
DATABASE = f"{DATABASE_PREFIX}{RUN_ID}"
MARKER = f"{MARKER_PREFIX}{RUN_ID}"
URL_VALUE = URL.create("postgresql+asyncpg", username="migration", password="unit-only", host="127.0.0.1", port=56439, database=DATABASE)


def validate(**overrides):
    arguments = {
        "configured_url": URL_VALUE,
        "expected_url": URL_VALUE,
        "expected_database": DATABASE,
        "expected_marker": MARKER,
        "observed_database": DATABASE,
        "observed_oid": "12345",
        "expected_oid": "12345",
        "observed_marker": MARKER,
        "created_by_this_run": True,
        "protected_urls": (),
    }
    arguments.update(overrides)
    return validate_destructive_target(**arguments)


def test_correctly_marked_new_database_is_accepted():
    assert validate() is None


def test_missing_disposable_database_marker_blocks_teardown():
    with pytest.raises(UnsafeMigrationTarget, match="marker"):
        validate(observed_marker=None)


def test_incorrect_disposable_database_marker_blocks_teardown():
    with pytest.raises(UnsafeMigrationTarget, match="marker"):
        validate(observed_marker=f"{MARKER_PREFIX}{'b' * 32}")


def test_unexpected_database_identity_blocks_teardown():
    with pytest.raises(UnsafeMigrationTarget, match="identity"):
        validate(observed_database="shanaya_task0062_eval_test")


def test_development_database_endpoint_is_rejected_even_with_test_suffix():
    dev_url = URL_VALUE.set(host="localhost", port=5432, database="development_test")
    with pytest.raises(UnsafeMigrationTarget, match="differs|default PostgreSQL"):
        validate(configured_url=dev_url, expected_url=dev_url, expected_database=DATABASE)


def test_preexisting_database_is_rejected_even_with_matching_marker():
    with pytest.raises(UnsafeMigrationTarget, match="Pre-existing|pre-existing"):
        validate(created_by_this_run=False)


def test_protected_database_identity_cannot_be_selected():
    with pytest.raises(UnsafeMigrationTarget, match="protected"):
        validate(protected_urls=(URL_VALUE.set(username="different_role"),))


def test_database_oid_mismatch_blocks_teardown():
    with pytest.raises(UnsafeMigrationTarget, match="OID"):
        validate(observed_oid="9876")


def test_migration_opt_in_must_be_explicit():
    assert not destructive_migration_enabled({})
    assert not destructive_migration_enabled({"SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS": "true"})
    assert destructive_migration_enabled({"SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS": "1"})


def test_missing_admin_connection_fails_without_existing_database_fallback(monkeypatch):
    monkeypatch.setenv(OPT_IN_ENV, "1")
    monkeypatch.delenv(ADMIN_URL_ENV, raising=False)
    with pytest.raises(UnsafeMigrationTarget, match="no database fallback"):
        DisposableMigrationDatabase.from_environment()


def test_migration_environment_is_pinned_to_unique_database_not_integration_database(tmp_path):
    settings = Settings(_env_file=None, environment="test", db_user="app", db_name="shared_test",
                        db_password="unit-only", redis_password="unit-only")
    admin = URL.create("postgresql+asyncpg", username="admin", password="unit-only",
                       host="127.0.0.1", port=56439, database="postgres")
    env = build_alembic_environment(base_environment={"DATABASE_URL": "postgres://wrong"},
                                   settings=settings, admin_url=admin,
                                   database_name=DATABASE, test_env_file=tmp_path / ".env.test")
    assert env["SHANAYA_ENVIRONMENT"] == "test"
    assert env["SHANAYA_DB_NAME"] == DATABASE
    assert env["SHANAYA_DB_NAME"] != settings.db_name
    assert env["SHANAYA_DB_PORT"] == "56439"
    assert "DATABASE_URL" not in env


def test_failed_migration_is_not_retried_or_redirected():
    calls = []

    def fail_once(command, **kwargs):
        calls.append((command, kwargs["env"]["SHANAYA_DB_NAME"]))
        return type("Result", (), {"returncode": 1})()

    with pytest.raises(RuntimeError, match="no retry or alternate endpoint"):
        run_alembic_once(direction="downgrade", revision="base",
                         env={"SHANAYA_DB_NAME": DATABASE}, runner=fail_once)
    assert len(calls) == 1
    assert calls[0][0] == [sys.executable, "-m", "alembic", "downgrade", "base"]
    assert calls[0][1] == DATABASE


def test_isolated_test_runner_removes_ambient_database_overrides_and_pins_admin_url(tmp_path):
    private_file = tmp_path / "private-test.env"
    private_file.write_text("SHANAYA_MIGRATION_TEST_ADMIN_URL='postgresql+asyncpg://migration:private@127.0.0.1:56439/postgres'\n")
    env = build_test_environment({
        "SHANAYA_DB_HOST": "10.0.0.8",
        "SHANAYA_DB_NAME": "production",
        "SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS": "1",
        "SHANAYA_TEST_ENV_FILE": str(private_file),
        "PATH": "/usr/bin",
    }, private_file)
    assert "SHANAYA_DB_HOST" not in env and "SHANAYA_DB_NAME" not in env
    assert env["SHANAYA_TEST_ENV_FILE"] == str(private_file.resolve())
    assert env["SHANAYA_MIGRATION_TEST_ADMIN_URL"].endswith("@127.0.0.1:56439/postgres")
