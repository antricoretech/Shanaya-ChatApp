from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

API_ROOT = Path(__file__).resolve().parents[3]


def expected_heads() -> set[str]:
    config = Config(str(API_ROOT / "alembic.ini"))
    return set(ScriptDirectory.from_config(config).get_heads())
