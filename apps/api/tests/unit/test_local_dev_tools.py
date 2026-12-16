from argparse import Namespace
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

_LOCAL_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "local.py"
_SPEC = importlib.util.spec_from_file_location("shanaya_local_dev_tools", _LOCAL_SCRIPT)
assert _SPEC and _SPEC.loader
local_tools = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(local_tools)


def test_port_allocator_chooses_distinct_loopback_ports():
    ports = local_tools.allocate_ports()
    assert len(ports) == 7
    assert len(set(ports.values())) == len(ports)
    assert all(local_tools.port_is_free(value) for value in ports.values())


def test_private_environment_creation_is_exclusive_and_rag_stays_off(tmp_path, monkeypatch):
    monkeypatch.setenv("SHANAYA_LOCAL_STATE_DIR", str(tmp_path / "private"))
    profile = tmp_path / "profile.json"
    profile.write_text("{}")
    monkeypatch.setattr(local_tools, "validate_profile", lambda _value: profile)

    target = local_tools.init_env(str(profile))
    content = target.read_text()
    assert target.stat().st_mode & 0o777 == 0o600
    assert "SHANAYA_BILLING_SIMULATOR_ENABLED=true" in content
    assert "SHANAYA_KNOWLEDGE_RAG_ENABLED=false" in content
    assert f"SHANAYA_KNOWLEDGE_EMBEDDING_VERSION={local_tools.EXPECTED_EMBEDDING_VERSION}" in content
    assert "SHANAYA_PERSONA_RELEASE=baseline" in content
    passwords = [line.split("=", 1)[1] for line in content.splitlines()
                 if line.startswith("SHANAYA_") and "PASSWORD=" in line]
    assert len(passwords) == 4 and len(set(passwords)) == 4

    before = target.read_bytes()
    with pytest.raises(local_tools.LocalError, match="not overwritten"):
        local_tools.init_env(str(profile))
    assert target.read_bytes() == before


@pytest.mark.parametrize(
    ("identity", "port", "message"),
    [
        (("shanaya_task0062_eval_test", "123", "0007", 19), "56437", "Refusing to operate"),
        (("shanaya_local_product", "123", "0007", 19), "5432", "Refusing to operate"),
    ],
)
def test_local_database_guard_rejects_wrong_or_default_target(monkeypatch, identity, port, message):
    values = {
        "SHANAYA_DB_NAME": "shanaya_local_product",
        "SHANAYA_DB_HOST": "127.0.0.1",
        "SHANAYA_DB_PORT": port,
    }
    monkeypatch.setattr(local_tools, "database_identity", lambda _values: identity)
    with pytest.raises(local_tools.LocalError, match=message):
        local_tools.ensure_local_identity(values)


def test_migration_guard_refuses_unversioned_database_with_tables(monkeypatch):
    monkeypatch.setattr(local_tools, "env_path", lambda: Path("/unused"))
    monkeypatch.setattr(local_tools, "parse_env", lambda _path: {})
    monkeypatch.setattr(local_tools, "verify_project_ownership", lambda _values: [])
    monkeypatch.setattr(local_tools, "ensure_local_identity", lambda _values: ("shanaya_local_product", "123", "", 4))
    monkeypatch.setattr(local_tools, "expected_heads", lambda _values: {"0007_retrieval_snapshots"})
    with pytest.raises(local_tools.LocalError, match="without an Alembic revision"):
        local_tools.command_migrate(Namespace())


def test_process_safety_requires_exact_checkout_and_known_command(monkeypatch):
    pid = 12345
    monkeypatch.setattr(local_tools, "process_info", lambda _pid: ("uvicorn shanaya_api.main:create_app", str(local_tools.ROOT.resolve())))
    assert local_tools.verified_owned_process({"pid": pid})
    monkeypatch.setattr(local_tools, "process_info", lambda _pid: ("uvicorn shanaya_api.main:create_app", "/tmp/other-checkout"))
    assert not local_tools.verified_owned_process({"pid": pid})


def test_process_manifest_is_json_safe():
    sample = [{"pid": 123, "command": ["node", "next"], "started_at": "now"}]
    assert json.loads(json.dumps(sample)) == sample


def test_database_identity_uses_pipe_delimited_result(monkeypatch):
    results = iter((
        subprocess.CompletedProcess([], 0, "shanaya_local_product|42|alembic_version|9\n", ""),
        subprocess.CompletedProcess([], 0, "0007_retrieval_snapshots\n", ""),
    ))
    monkeypatch.setattr(local_tools, "compose", lambda *_args: next(results))
    values = {"SHANAYA_DB_NAME": "shanaya_local_product"}
    assert local_tools.database_identity(values) == ("shanaya_local_product", "42", "0007_retrieval_snapshots", 9)


def test_empty_database_identity_does_not_query_missing_alembic_table(monkeypatch):
    calls = []
    monkeypatch.setattr(
        local_tools,
        "compose",
        lambda *_args: calls.append(_args) or subprocess.CompletedProcess([], 0, "shanaya_local_product|42||0\n", ""),
    )
    values = {"SHANAYA_DB_NAME": "shanaya_local_product"}
    assert local_tools.database_identity(values) == ("shanaya_local_product", "42", "", 0)
    assert len(calls) == 1


def test_pg_dump_artifact_is_owner_only(tmp_path, monkeypatch):
    destination = tmp_path / "database.dump"

    def fake_run(_command, *, stdout, **_kwargs):
        stdout.write(b"synthetic dump")
        return subprocess.CompletedProcess([], 0, "", b"")

    monkeypatch.setattr(local_tools.subprocess, "run", fake_run)
    monkeypatch.setattr(local_tools, "env_path", lambda: tmp_path / ".env")
    monkeypatch.setattr(local_tools, "compose", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(local_tools, "ROOT", tmp_path)

    local_tools.run_pg_dump({}, destination)

    assert destination.read_bytes() == b"synthetic dump"
    assert destination.stat().st_mode & 0o777 == 0o600


def test_existing_compose_project_without_private_owner_marker_is_not_touched(tmp_path, monkeypatch):
    monkeypatch.setattr(local_tools, "state_dir", lambda: tmp_path)
    monkeypatch.setattr(local_tools, "project_container_ids", lambda _values: ["container-id"])
    with pytest.raises(local_tools.LocalError, match="no local ownership marker"):
        local_tools.verify_project_ownership({})


def test_billing_simulator_setting_updates_only_private_local_env(tmp_path, monkeypatch, capsys):
    target = tmp_path / ".env"
    target.write_text("SHANAYA_ENVIRONMENT=development\nSHANAYA_DB_PASSWORD=local-test-secret\n")
    target.chmod(0o600)
    monkeypatch.setattr(local_tools, "env_path", lambda: target)
    monkeypatch.setattr(local_tools, "state_dir", lambda: tmp_path)
    monkeypatch.setattr(local_tools, "project_container_ids", lambda _values: [])
    local_tools.command_billing_simulator(Namespace())
    value = target.read_text()
    assert "SHANAYA_DB_PASSWORD=local-test-secret" in value
    assert value.endswith("SHANAYA_BILLING_SIMULATOR_ENABLED=true\n")
    assert target.stat().st_mode & 0o777 == 0o600
    assert "local-test-secret" not in capsys.readouterr().out
