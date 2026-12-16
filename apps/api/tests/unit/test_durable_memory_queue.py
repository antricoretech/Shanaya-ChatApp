"""Unit tests for the durable automatic private memory queue."""

import json
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import pytest

from pydantic import SecretStr

from shanaya_api.core.settings import Settings
from shanaya_api.private_memory.durable_queue import (
    QUEUE_KEY,
    enqueue_automatic_memory_job,
    process_durable_memory_jobs,
)


@pytest.fixture
def mock_settings():
    s = MagicMock(spec=Settings)
    # Valid Fernet 32-byte url-safe base64 key
    s.memory_encryption_key = SecretStr("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
    s.private_memory_enabled = True
    s.private_memory_privacy_gate_approved = True
    s.private_memory_semantic_enabled = False
    return s


@pytest.mark.asyncio
async def test_enqueue_automatic_memory_job(mock_settings):
    redis = AsyncMock()
    owner_id = uuid4()
    job_id = await enqueue_automatic_memory_job(
        redis, mock_settings, owner_id, "romantic", "I love dark roast coffee"
    )

    assert job_id is not None
    redis.lpush.assert_called_once()
    call_args = redis.lpush.call_args[0]
    assert call_args[0] == QUEUE_KEY
    payload = json.loads(call_args[1])
    assert payload["owner_id"] == str(owner_id)
    assert payload["mode"] == "romantic"
    assert "encrypted_message" in payload
    # Plaintext message must NOT be present in payload
    assert "I love dark roast coffee" not in json.dumps(payload)


@pytest.mark.asyncio
async def test_process_durable_memory_jobs_empty(mock_settings):
    resources = MagicMock()
    resources.redis = AsyncMock()
    resources.redis.rpop.return_value = None

    processed = await process_durable_memory_jobs(resources, mock_settings, None)
    assert processed == 0
