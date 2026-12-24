"""Unit tests for private memory injection in the generation runner pipeline."""

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from shanaya_api.generations.runner import private_generate
from shanaya_api.inference.contracts import (
    Cancellation,
    Completed,
    FinishReason,
    GenerationResult,
    GenerationSettings,
    ModelCapabilities,
    TextDelta,
    Usage,
    UsageEvent,
)
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.context import HistoryMessage, Snapshot
from shanaya_api.persona.service import PersonaEngine
from shanaya_api.private_memory.context import MEMORY_POLICY
from shanaya_api.private_memory.crypto import encrypt
from shanaya_api.schemas.conversations import Mode

VALID_FERNET_KEY = Fernet.generate_key().decode()


class MockSettings:
    llm_provider = "local"
    persona_history_messages = 20
    persona_context_tokens = 8192
    persona_output_tokens = 512
    persona_safety_tokens = 256
    persona_context_bytes = 65536
    knowledge_rag_enabled = False
    knowledge_context_max_bytes = 4096
    knowledge_embedding_timeout_seconds = 5.0
    private_memory_enabled = True
    private_memory_privacy_gate_approved = True
    private_memory_semantic_chat_enabled = False
    memory_encryption_key = SecretStr(VALID_FERNET_KEY)
    generation_output_chars = 4000
    generation_output_bytes = 16000
    generation_total_seconds = 30.0
    llm_connect_seconds = 5.0
    llm_first_token_seconds = 10.0
    llm_read_seconds = 10.0
    llm_total_seconds = 30.0


class MockProfile:
    def __init__(self):
        self.model_key = "shanaya-qwen3-14b"
        self.output_tokens = 512
        self.parameters = GenerationSettings(temperature=0.7, top_p=0.8, max_output_tokens=512)


class MockAdapter:
    def __init__(self):
        self.sent_messages = []
        self.profile = MockProfile()

    async def capabilities(self):
        return (
            ModelCapabilities(
                model_key="shanaya-qwen3-14b",
                trained_context_tokens=32768,
                loaded_context_tokens=8192,
                streaming=True,
                exact_token_count=False,
                supported_parameters=("temperature", "top_p", "max_output_tokens", "seed"),
            ),
        )

    async def timed_stream(self, request, cancellation, timings):
        self.sent_messages = list(request.messages)
        yield TextDelta(request_id=request.request_id, sequence=0, text="Hello there! ")
        yield TextDelta(request_id=request.request_id, sequence=1, text="I remember your preference.")
        yield UsageEvent(
            request_id=request.request_id,
            sequence=2,
            usage=Usage(input_tokens=100, output_tokens=15, source="provider"),
        )
        yield Completed(
            request_id=request.request_id,
            sequence=3,
            finish_reason=FinishReason.STOP,
        )


@pytest.mark.asyncio
async def test_private_generate_injects_consented_memories():
    settings = MockSettings()
    engine = PersonaEngine(load_persona("baseline"))
    adapter = MockAdapter()
    owner_id = uuid4()
    conv_id = uuid4()
    msg_id = uuid4()

    snapshot = Snapshot(
        conversation_id=conv_id,
        owner_id=owner_id,
        selected_mode=Mode.AUTO,
        conversation_version=1,
        messages=(
            HistoryMessage(
                id=msg_id,
                sequence=1,
                role="user",
                content="What do I like?",
                created_at=datetime.now(timezone.utc),
            ),
        ),
    )

    mock_pref = MagicMock()
    mock_pref.private_memory_enabled = True

    mock_mem = MagicMock()
    mock_mem.id = uuid4()
    mock_mem.encrypted_title = encrypt(settings, "Coffee Preference")
    mock_mem.encrypted_content = encrypt(settings, "I always drink black coffee without sugar.")
    mock_mem.category = "preference"

    mock_session = AsyncMock()
    mock_session.get.return_value = mock_pref
    mock_scalars_result = MagicMock()
    mock_scalars_result.all.return_value = [mock_mem]
    mock_session.scalars.return_value = mock_scalars_result

    mock_resources = MagicMock()
    mock_resources.sessions.return_value.__aenter__.return_value = mock_session

    cancellation = Cancellation()
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()):
        approved, result, timings, citation_ids = await private_generate(
            adapter=adapter,
            engine=engine,
            snapshot=snapshot,
            settings=settings,
            request_id=uuid4(),
            cancellation=cancellation,
            resources=mock_resources,
            generation_id=uuid4(),
            lease_token="test-token",
        )

    assert approved == "Hello there! I remember your preference."
    assert timings["private_memory_count"] == 1
    assert "private_memory_seconds" in timings

    # Verify adapter received messages with memory injected
    messages_content = [m.content for m in adapter.sent_messages]
    assert any(MEMORY_POLICY in c for c in messages_content)
    assert any("Coffee Preference" in c and "black coffee" in c for c in messages_content)


@pytest.mark.asyncio
async def test_private_generate_skips_memory_when_consent_false():
    settings = MockSettings()
    engine = PersonaEngine(load_persona("baseline"))
    adapter = MockAdapter()
    owner_id = uuid4()

    snapshot = Snapshot(
        conversation_id=uuid4(),
        owner_id=owner_id,
        selected_mode=Mode.AUTO,
        conversation_version=1,
        messages=(
            HistoryMessage(
                id=uuid4(),
                sequence=1,
                role="user",
                content="Hi Shanaya!",
                created_at=datetime.now(timezone.utc),
            ),
        ),
    )

    mock_pref = MagicMock()
    mock_pref.private_memory_enabled = False

    mock_session = AsyncMock()
    mock_session.get.return_value = mock_pref

    mock_resources = MagicMock()
    mock_resources.sessions.return_value.__aenter__.return_value = mock_session

    cancellation = Cancellation()
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()):
        approved, result, timings, citation_ids = await private_generate(
            adapter=adapter,
            engine=engine,
            snapshot=snapshot,
            settings=settings,
            request_id=uuid4(),
            cancellation=cancellation,
            resources=mock_resources,
            generation_id=uuid4(),
            lease_token="test-token",
        )

    assert timings["private_memory_count"] == 0
    messages_content = [m.content for m in adapter.sent_messages]
    assert not any(MEMORY_POLICY in c for c in messages_content)


@pytest.mark.asyncio
async def test_private_generate_semantic_chat_retrieval_and_fallback():
    settings = MockSettings()
    settings.private_memory_semantic_chat_enabled = True
    engine = PersonaEngine(load_persona("baseline"))
    adapter = MockAdapter()
    owner_id = uuid4()
    conv_id = uuid4()
    msg_id = uuid4()

    snapshot = Snapshot(
        conversation_id=conv_id,
        owner_id=owner_id,
        selected_mode=Mode.AUTO,
        conversation_version=1,
        messages=(
            HistoryMessage(
                id=msg_id,
                sequence=1,
                role="user",
                content="Tell me about my coffee habits.",
                created_at=datetime.now(timezone.utc),
            ),
        ),
    )

    mock_pref = MagicMock()
    mock_pref.private_memory_enabled = True
    mock_pref.private_memory_semantic_enabled = True

    mock_session = AsyncMock()
    mock_session.get.return_value = mock_pref

    mock_resources = MagicMock()
    mock_resources.sessions.return_value.__aenter__.return_value = mock_session
    mock_resources.embedding_provider = MagicMock()

    cancellation = Cancellation()

    # 1. Test successful semantic retrieval
    semantic_target = {
        "id": str(uuid4()),
        "title": "Favorite Morning Coffee",
        "content": "Ethiopian pour-over coffee with oat milk.",
        "category": "preference",
    }
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()), \
         patch("shanaya_api.private_memory.semantic.search_private_memories", new=AsyncMock(return_value=[{"memory": semantic_target, "similarity": 0.88}])):
        approved, result, timings, citation_ids = await private_generate(
            adapter=adapter,
            engine=engine,
            snapshot=snapshot,
            settings=settings,
            request_id=uuid4(),
            cancellation=cancellation,
            resources=mock_resources,
            generation_id=uuid4(),
            lease_token="test-token",
        )
        assert timings["private_memory_count"] == 1

    # 2. Test fail-closed behavior when semantic search fails (e.g. timeout or exception)
    mock_mem = MagicMock()
    mock_mem.id = uuid4()
    mock_mem.encrypted_title = encrypt(settings, "Unrelated Note")
    mock_mem.encrypted_content = encrypt(settings, "Should NEVER be leaked when semantic search fails")
    mock_mem.category = "fact"
    mock_scalars_result = MagicMock()
    mock_scalars_result.all.return_value = [mock_mem]
    mock_session.scalars.return_value = mock_scalars_result

    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()), \
         patch("shanaya_api.private_memory.semantic.search_private_memories", new=AsyncMock(side_effect=Exception("Embedding worker timeout"))):
        approved, result, timings, citation_ids = await private_generate(
            adapter=adapter,
            engine=engine,
            snapshot=snapshot,
            settings=settings,
            request_id=uuid4(),
            cancellation=cancellation,
            resources=mock_resources,
            generation_id=uuid4(),
            lease_token="test-token",
        )
        # Fail-closed: Must be 0 to prevent leaking unrelated chronological notes
        assert timings["private_memory_count"] == 0

    # 3. Test that semantic search returning 0 matches does NOT inject irrelevant chronological notes
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()), \
         patch("shanaya_api.private_memory.semantic.search_private_memories", new=AsyncMock(return_value=[])):
        approved, result, timings, citation_ids = await private_generate(
            adapter=adapter,
            engine=engine,
            snapshot=snapshot,
            settings=settings,
            request_id=uuid4(),
            cancellation=cancellation,
            resources=mock_resources,
            generation_id=uuid4(),
            lease_token="test-token",
        )
        # Should be 0: deliberate negative semantic search avoids prompt pollution
        assert timings["private_memory_count"] == 0

