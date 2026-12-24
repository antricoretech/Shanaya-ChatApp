"""Comprehensive unit and integration tests for Intelligent Memory Manager & AI Inspector."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from shanaya_api.api.v1.admin.ai_inspector import list_inspector_conversations
from shanaya_api.auth.admin_security import AdminIdentity
from shanaya_api.db.models import PrivateMemory
from shanaya_api.private_memory.automatic import (
    extract_candidates,
    is_sensitive_or_ephemeral,
    process_automatic_memory,
)
from shanaya_api.private_memory.crypto import encrypt
from shanaya_api.private_memory.durable_queue import (
    QUEUE_KEY,
    enqueue_automatic_memory_job,
    get_memory_queue_health,
    process_durable_memory_jobs,
)
from shanaya_api.private_memory.recall import _score_memory, recall_ranked_memories


def _settings():
    return SimpleNamespace(
        private_memory_enabled=True,
        private_memory_privacy_gate_approved=True,
        private_memory_semantic_enabled=False,
        private_memory_semantic_chat_enabled=False,
        memory_encryption_key=SecretStr(Fernet.generate_key().decode()),
        persona_context_bytes=65536,
    )


def test_multilingual_and_short_term_extraction():
    # English + Hinglish + Gujarati long-term
    en = extract_candidates("My name is Aarav and I live in Mumbai.", "auto")
    assert any(c.title == "Preferred Name" and "Aarav" in c.content for c in en)
    assert any(c.title == "Location / City" and "Mumbai" in c.content for c in en)

    hinglish = extract_candidates("Mujhe adrak chai pasand hai aur mujhe horror movies pasand nahi.", "romantic")
    assert any(c.title == "Favorite Beverage" for c in hinglish)
    assert any(c.category == "boundary" and c.memory_type == "long_term" for c in hinglish)

    guj = extract_candidates("Maru naam Kabir chhe", "auto")
    assert any(c.title == "Preferred Name" and "Kabir" in c.content for c in guj)

    # Short-term date-based event memory
    st = extract_candidates("I have a job interview tomorrow morning.", "auto")
    assert len(st) == 1
    assert st[0].memory_type == "short_term"
    assert st[0].event_at is not None
    assert st[0].expires_at is not None and st[0].expires_at > st[0].event_at


def test_sensitive_fictional_and_quoted_filtering():
    assert is_sensitive_or_ephemeral('"My name is Fake"', "auto") is True
    assert is_sensitive_or_ephemeral("Let's pretend my name is Bond in this story", "auto") is True
    assert is_sensitive_or_ephemeral("My credit card number is 1234", "auto") is True
    assert is_sensitive_or_ephemeral("I love your touch and kiss", "adult_intimacy") is True
    assert extract_candidates("Send me a lingerie pic", "adult_intimacy") == []


def test_ranked_recall_scoring_boosts_timely_short_term_events():
    now = datetime.now(timezone.utc)
    st_score = _score_memory(
        query_text="interview",
        title="Upcoming: Job Interview",
        content="Has job interview tomorrow",
        importance=0.88,
        updated_at=now,
        memory_type="short_term",
        event_at=now + timedelta(hours=12),
        semantic_sim=None,
        now=now,
    )
    lt_score = _score_memory(
        query_text="interview",
        title="Favorite Beverage",
        content="Enjoys adrak chai",
        importance=0.7,
        updated_at=now - timedelta(days=20),
        memory_type="long_term",
        event_at=None,
        semantic_sim=None,
        now=now,
    )
    assert st_score > lt_score


@pytest.mark.asyncio
async def test_recall_ranked_memories_graceful_fallback_on_semantic_error():
    s = _settings()
    owner_id = uuid4()
    mem = MagicMock(spec=PrivateMemory)
    mem.id = uuid4()
    mem.encrypted_title = encrypt(s, "Preferred Name")
    mem.encrypted_content = encrypt(s, "Prefers to be addressed as Kabir.")
    mem.category = "preference"
    mem.memory_type = "long_term"
    mem.importance = 0.8
    mem.event_at = None
    mem.expires_at = None
    mem.updated_at = datetime.now(timezone.utc)
    mem.recall_count = 0

    db = AsyncMock()
    scalars_res = MagicMock()
    scalars_res.all.return_value = [mem]
    db.scalars.return_value = scalars_res
    db.add = MagicMock()

    selected, diag = await recall_ranked_memories(
        db, s, None, owner_id, "Kabir", semantic_enabled=True, limit=3
    )
    assert len(selected) == 1
    assert selected[0]["title"] == "Preferred Name"
    assert diag["strategy"] == "fallback_recency"
    assert diag["degraded_reason"] == "embedding_provider_unavailable"


@pytest.mark.asyncio
async def test_durable_queue_enqueue_retry_and_health():
    s = _settings()
    redis = AsyncMock()
    redis.lpush = AsyncMock(return_value=1)
    redis.llen = AsyncMock(return_value=2)

    job_id = await enqueue_automatic_memory_job(
        redis, s, uuid4(), "romantic", "My name is Dev", conversation_id=uuid4()
    )
    assert job_id is not None
    redis.lpush.assert_awaited_once()

    health = await get_memory_queue_health(redis)
    assert health["redis_connected"] is True
    assert health["queue_depth"] == 2

    # Simulate worker crash on first attempt -> re-queues with attempts=1
    payload = json.dumps({
        "job_id": job_id,
        "owner_id": str(uuid4()),
        "conversation_id": str(uuid4()),
        "mode": "auto",
        "encrypted_message": encrypt(s, "My name is Dev"),
        "attempts": 0,
    })
    redis.rpop = AsyncMock(side_effect=[payload, None])
    pref = MagicMock()
    pref.private_memory_enabled = True
    pref.automatic_memory_enabled = True
    db = AsyncMock()
    db.get = AsyncMock(return_value=pref)
    resources = MagicMock()
    resources.redis = redis
    resources.sessions.return_value.__aenter__.return_value = db

    from unittest.mock import patch
    with patch("shanaya_api.private_memory.durable_queue.process_automatic_memory", new=AsyncMock(side_effect=RuntimeError("db_blip"))):
        await process_durable_memory_jobs(resources, s, None, max_jobs=2)
    assert redis.lpush.await_count == 2  # initial enqueue + 1 retry


@pytest.mark.asyncio
async def test_automatic_memory_dedup_and_contradiction_update():
    s = _settings()
    owner_id = uuid4()
    existing = MagicMock(spec=PrivateMemory)
    existing.id = uuid4()
    existing.encrypted_title = encrypt(s, "Location / City")
    existing.encrypted_content = encrypt(s, "Lives in or is based in Delhi.")
    existing.category = "fact"
    existing.origin = "auto_extracted"

    pref = MagicMock()
    pref.private_memory_enabled = True
    pref.automatic_memory_enabled = True
    pref.private_memory_semantic_enabled = False

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[pref, existing])
    db.scalar = AsyncMock(return_value=1)
    scalars_res = MagicMock()
    scalars_res.all.return_value = [existing]
    db.scalars.return_value = scalars_res
    db.begin = MagicMock()
    db.begin.return_value.__aenter__ = AsyncMock(return_value=None)
    db.begin.return_value.__aexit__ = AsyncMock(return_value=False)

    class _SessCtx:
        async def __aenter__(self):
            return db
        async def __aexit__(self, *args):
            return False

    # Contradiction update: Delhi -> Bengaluru
    res = await process_automatic_memory(lambda: _SessCtx(), s, None, owner_id, "auto", "I live in Bengaluru.")
    assert len(res) == 1
    assert res[0]["action"] == "updated"
    assert "Bengaluru" in res[0]["content"]
