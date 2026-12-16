import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_adult_intimacy_migration_structure():
    migration_path = ROOT / "migrations" / "versions" / "0016_add_adult_intimacy_mode.py"
    assert migration_path.is_file()

    spec = importlib.util.spec_from_file_location("m0016", migration_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.revision == "0016_add_adult_intimacy_mode"
    assert module.down_revision == "0015_add_sensual_romance_mode"
    assert "adult_intimacy" in module.NEW_CONV_CONSTRAINT
    assert "sensual_romance" in module.NEW_CONV_CONSTRAINT
    assert "adult_intimacy" in module.NEW_PREF_CONSTRAINT
    assert "adult_intimacy_opt_in" in module.CONSENT_PAIR_CONSTRAINT
