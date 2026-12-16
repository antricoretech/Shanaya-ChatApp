import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from shanaya_api.core.settings import Environment, Settings

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "membership_admin.py"
_SPEC = importlib.util.spec_from_file_location("shanaya_membership_admin_cli", _SCRIPT)
assert _SPEC and _SPEC.loader
membership_admin = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(membership_admin)


def _settings(env, config_path):
    return Settings(_env_file=None, environment=env, db_user="unit", db_name="unit_test",
                    db_password="unit-only-dummy", redis_password="unit-only-dummy",
                    outbox_key="8rGGYy7LJFO9czFg8pA2I6qM79mXFeSKg5_o_IxD85U=",
                    membership_plan_config_path=config_path)


def test_membership_admin_refuses_non_development_environment(tmp_path, monkeypatch):
    path = tmp_path / "membership-plans.json"
    monkeypatch.setattr(membership_admin, "default_plan_config_path", lambda: path)
    monkeypatch.setattr(membership_admin, "load_settings", lambda: _settings(Environment.TEST, path))
    with pytest.raises(SystemExit, match="restricted to local development"):
        membership_admin.execute(SimpleNamespace(action="show", plan=None))


def test_membership_admin_set_and_reset_use_private_local_file(tmp_path, monkeypatch, capsys):
    path = tmp_path / "membership-plans.json"
    monkeypatch.setattr(membership_admin, "default_plan_config_path", lambda: path)
    monkeypatch.setattr(membership_admin, "load_settings", lambda: _settings(Environment.DEVELOPMENT, path))
    monkeypatch.setattr(membership_admin, "default_plan_config_path", lambda: path)

    result = membership_admin.execute(SimpleNamespace(
        action="set", plan="premium", price_inr=499, photos=22, videos=None))
    assert result == 0
    assert path.exists()
    assert path.stat().st_mode & 0o777 == 0o600
    assert '"restart_required": true' in capsys.readouterr().out

    membership_admin.execute(SimpleNamespace(action="reset", plan="premium"))
    assert '"price_inr_example": 399' in capsys.readouterr().out


def test_membership_admin_refuses_config_outside_owner_local_directory(tmp_path, monkeypatch):
    path = tmp_path / "membership-plans.json"
    monkeypatch.setattr(membership_admin, "default_plan_config_path", lambda: tmp_path / "support" / path.name)
    monkeypatch.setattr(membership_admin, "load_settings", lambda: _settings(Environment.DEVELOPMENT, path))
    with pytest.raises(SystemExit, match="private local application-support"):
        membership_admin.execute(SimpleNamespace(action="show", plan=None))
