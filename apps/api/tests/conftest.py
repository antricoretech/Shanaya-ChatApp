from unittest.mock import AsyncMock, MagicMock

import pytest
import base64

from shanaya_api.core.resources import Resources
from shanaya_api.core.settings import Settings


@pytest.fixture
def settings():
    return Settings(_env_file=None, environment="test", db_user="unit",
                    db_name="unit_test", db_password="unit-only-dummy",
                    redis_password="unit-only-dummy",
                    outbox_key=base64.urlsafe_b64encode(bytes(range(32))).decode(),
                    cors_origins=["http://localhost:3000"], cors_credentials=False, cors_methods=["GET"])


@pytest.fixture
def resources():
    engine = MagicMock()
    engine.dispose = AsyncMock()
    redis = AsyncMock()
    redis.ping.return_value = True
    return Resources(engine=engine, sessions=MagicMock(), redis=redis)
