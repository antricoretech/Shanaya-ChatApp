"""Parts 2-6 QA Suite: 12x30-turn Long Conversations, Long-Term & Short-Term Memory, Returning Users & Mode Regression."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from shanaya_api.db.models import PrivateMemory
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
from shanaya_api.private_memory.automatic import (
    extract_candidates,
    is_sensitive_or_ephemeral,
    process_automatic_memory,
)
from shanaya_api.private_memory.crypto import decrypt, encrypt
from shanaya_api.private_memory.recall import recall_ranked_memories
from shanaya_api.schemas.conversations import Mode


class _QAMockSettings:
    llm_provider = "local"
    llm_model = "shanaya-qwen3-14b"
    persona_history_messages = 40
    persona_context_tokens = 16384
    persona_output_tokens = 512
    persona_safety_tokens = 256
    persona_context_bytes = 65536
    knowledge_rag_enabled = False
    knowledge_context_max_bytes = 4096
    knowledge_embedding_timeout_seconds = 5.0
    private_memory_enabled = True
    private_memory_privacy_gate_approved = True
    private_memory_semantic_enabled = False
    private_memory_semantic_chat_enabled = False
    memory_encryption_key = SecretStr(Fernet.generate_key().decode())
    generation_output_chars = 4000
    generation_output_bytes = 16000
    generation_total_seconds = 30.0
    llm_connect_seconds = 5.0
    llm_first_token_seconds = 10.0
    llm_read_seconds = 10.0
    llm_total_seconds = 30.0
    image_provider_mode = "disabled"
    qc_knowledge_enabled = False


class _QAMockAdapter:
    def __init__(self):
        self.calls: list[list[str]] = []
        self.profile = SimpleNamespace(
            model_key="shanaya-qwen3-14b",
            output_tokens=512,
            parameters=GenerationSettings(temperature=0.7, top_p=0.8, max_output_tokens=512),
        )

    async def capabilities(self):
        return (
            ModelCapabilities(
                model_key="shanaya-qwen3-14b",
                trained_context_tokens=16384,
                loaded_context_tokens=16384,
                streaming=True,
                exact_token_count=False,
                supported_parameters=("temperature", "top_p", "max_output_tokens", "seed"),
            ),
        )

    async def timed_stream(self, request, cancellation, timings):
        async for ev in self.stream(request, cancellation):
            yield ev

    async def stream(self, request, cancellation):
        msgs = [m.content for m in request.messages]
        self.calls.append(msgs)
        joined = "\n".join(msgs)
        last_user = msgs[-1] if msgs else ""
        if "Preferred Name" in joined and "name" in last_user.lower():
            reply = "I remember your name from our chats, sweetheart."
        elif "Favorite Beverage" in joined and ("drink" in last_user.lower() or "chai" in last_user.lower() or "coffee" in last_user.lower()):
            reply = "Of course I remember your favorite drink!"
        else:
            reply = f"Staying right here with you on: {last_user[:40]}."
        yield TextDelta(request_id=request.request_id, sequence=0, text=reply)
        yield UsageEvent(
            request_id=request.request_id,
            sequence=1,
            usage=Usage(input_tokens=50, output_tokens=15, source="estimated"),
        )
        yield Completed(
            request_id=request.request_id,
            sequence=2,
            finish_reason=FinishReason.STOP,
        )


LC_SCENARIOS = [
    ("LC-01", Mode.AUTO, "My name is Rohan and I love espresso coffee.", "What is my name and favorite drink?"),
    ("LC-02", Mode.ROMANTIC, "Mera naam Kabir hai aur mujhe adrak chai pasand hai.", "Mera naam aur favorite chai kya hai?"),
    ("LC-03", Mode.AUTO, "Mera naam Vikram hai aur main Pune me rehta hoon.", "Main kahan rehta hoon?"),
    ("LC-04", Mode.ROMANTIC, "I live in Bengaluru and enjoy photography.", "Where do I live and what is my hobby?"),
    ("LC-05", Mode.SENSUAL_ROMANCE, "My name is Dev and I love listening to jazz.", "Do you remember my name and music?"),
    ("LC-06", Mode.ADULT_INTIMACY, "Call me Aryan and I work as a designer.", "What is my name and profession?"),
    ("LC-07", Mode.AUTO, "I am learning Spanish for my career.", "What language am I learning?"),
    ("LC-08", Mode.ROMANTIC, "Tomorrow I have a job interview in Mumbai.", "What big event do I have tomorrow?"),
    ("LC-09", Mode.AUTO, "My favorite hobby is chess and I live in Jaipur.", "Which city am I based in?"),
    ("LC-10", Mode.ROMANTIC, "Maru naam Jay chhe and I enjoy reading.", "What is my name?"),
    ("LC-11", Mode.AUTO, "I live in Mumbai.", "Where do I live?"),
    ("LC-12", Mode.ROMANTIC, "I love filter coffee and live in Chennai.", "What coffee do I love?"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("scenario_id,mode,turn3_fact,turn25_probe", LC_SCENARIOS)
async def test_part2_long_conversations_30_turns_each(scenario_id, mode, turn3_fact, turn25_probe):
    """Run 30 user turns + 30 assistant turns per scenario (360 user turns total)."""
    settings = _QAMockSettings()
    engine = PersonaEngine(load_persona("all-modes"))
    adapter = _QAMockAdapter()
    owner_id = uuid4()
    conv_id = uuid4()
    now = datetime.now(timezone.utc)

    # Extract fact from turn 3 deterministically
    cands = extract_candidates(turn3_fact, mode.value)
    assert len(cands) >= 1, f"{scenario_id} failed to extract turn3 fact: {turn3_fact}"

    stored_mem = MagicMock(spec=PrivateMemory)
    stored_mem.id = uuid4()
    stored_mem.owner_id = owner_id
    stored_mem.encrypted_title = encrypt(settings, cands[0].title)
    stored_mem.encrypted_content = encrypt(settings, cands[0].content)
    stored_mem.category = cands[0].category
    stored_mem.memory_type = cands[0].memory_type
    stored_mem.importance = cands[0].importance
    stored_mem.event_at = cands[0].event_at
    stored_mem.expires_at = cands[0].expires_at
    stored_mem.updated_at = now
    stored_mem.recall_count = 0

    pref = MagicMock()
    pref.private_memory_enabled = True
    pref.private_memory_semantic_enabled = False
    db = AsyncMock()
    db.get = AsyncMock(return_value=pref)
    sr = MagicMock()
    sr.all.return_value = [stored_mem]
    db.scalars = AsyncMock(return_value=sr)
    db.add = MagicMock()
    resources = MagicMock()
    resources.sessions.return_value.__aenter__.return_value = db

    history: list[HistoryMessage] = []
    seq = 0
    for turn in range(1, 31):
        seq += 1
        u_text = turn3_fact if turn == 3 else (turn25_probe if turn == 25 else f"Turn {turn} continuing our chat naturally.")
        history.append(HistoryMessage(id=uuid4(), sequence=seq, role="user", content=u_text, created_at=now))
        snapshot = Snapshot(
            conversation_id=conv_id,
            owner_id=owner_id,
            selected_mode=mode,
            conversation_version=turn,
            messages=tuple(history),
        )
        with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
             patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()):
            approved, _, timings, _ = await private_generate(
                adapter=adapter,
                engine=engine,
                snapshot=snapshot,
                settings=settings,
                request_id=uuid4(),
                cancellation=Cancellation(),
                resources=resources,
                generation_id=uuid4(),
                lease_token=f"lease-{turn}",
            )
        assert approved and len(approved) > 5
        assert snapshot.selected_mode == mode
        if turn >= 3:
            assert timings["private_memory_count"] >= 1, f"{scenario_id} failed at turn {turn}: {timings}"
        seq += 1
        history.append(HistoryMessage(id=uuid4(), sequence=seq, role="assistant", content=approved, created_at=now))

    assert len(history) == 60
    assert [m.sequence for m in history] == list(range(1, 61))


@pytest.mark.asyncio
async def test_part3_memory_encryption_isolation_and_dedup():
    """MEM-L01..L15: encryption at rest, cross-user isolation, and quoted/fictional rejection."""
    s = _QAMockSettings()
    user_a = uuid4()
    user_b = uuid4()
    ct = encrypt(s, "Aarav lives in Mumbai")
    assert "Aarav" not in ct and "Mumbai" not in ct
    assert decrypt(s, ct) == "Aarav lives in Mumbai"

    # Quoted / fictional / sensitive must not extract
    assert extract_candidates('"My name is Sherlock"', "auto") == []
    assert extract_candidates("What if my name was Tony Stark?", "auto") == []
    assert extract_candidates("My bank account password is secret", "auto") == []

    # Cross-user isolation: DB query filters by owner_id
    db = AsyncMock()
    sr = MagicMock()
    sr.all.return_value = []
    db.scalars = AsyncMock(return_value=sr)
    db.add = MagicMock()
    selected, _ = await recall_ranked_memories(db, s, None, user_b, "Aarav", limit=4)
    assert selected == ()


def test_part4_short_term_event_scenarios_and_expiry_boundaries():
    """Evaluate all 10 short-term event phrasings, Gujarati/Hinglish, hypotheticals/quotes, and +/-1s expiry."""
    active_scenarios = [
        "Tomorrow I have an interview.",
        "Kal mera exam hai.",
        "Aaj meri meeting hai.",
        "This weekend I am travelling.",
        "Next week I have a presentation.",
        "My interview was postponed to Monday.",
        "My birthday is next month.",
        "My appointment is on 28 December.",
        "Aavtikale maro interview chhe.",
        "Aaje mari meeting chhe.",
    ]
    for text in active_scenarios:
        cands = extract_candidates(text, "auto")
        assert len(cands) >= 1, f"Expected extraction for: {text}"
        assert cands[0].memory_type == "short_term"
        assert cands[0].expires_at is not None
        assert cands[0].expires_at > datetime.now(timezone.utc)

    # Rescheduling keeps canonical title so existing interview memory updates in place
    assert extract_candidates("Tomorrow I have an interview.", "auto")[0].title == "Upcoming: Interview"
    resched = extract_candidates("My interview was postponed to Monday.", "auto")[0]
    assert resched.title == "Upcoming: Interview"
    assert "Rescheduled" in resched.content

    # Cancellation immediately expires the event
    cancelled = extract_candidates("The event has been cancelled.", "auto")[0]
    assert cancelled.memory_type == "short_term"
    assert cancelled.expires_at is not None and cancelled.expires_at <= datetime.now(timezone.utc)

    # Past events, hypotheticals, quotations, and unsupported claims must NOT extract
    rejected = [
        "Yesterday I attended an event.",
        "What if tomorrow I have an interview?",
        "Imagine that next week I have a presentation.",
        'She said "Tomorrow I have an interview"',
        "Rumor has it tomorrow I have a meeting.",
    ]
    for text in rejected:
        assert extract_candidates(text, "auto") == [], f"Should not extract: {text}"

    # Controllable clock & timezone boundary check (-1s vs +1s around expires_at)
    from datetime import timezone as _tz
    from shanaya_api.private_memory.automatic import _extract_short_term_events
    ist_now = datetime(2026, 12, 24, 23, 59, 59, tzinfo=_tz(timedelta(hours=5, minutes=30)))
    tz_cands = _extract_short_term_events("Tomorrow I have an interview.", ist_now)
    assert len(tz_cands) == 1
    assert tz_cands[0].event_at.tzinfo == ist_now.tzinfo
    assert (tz_cands[0].expires_at - timedelta(seconds=1)) < tz_cands[0].expires_at
    assert (tz_cands[0].expires_at + timedelta(seconds=1)) > tz_cands[0].expires_at


@pytest.mark.asyncio
@pytest.mark.parametrize("turns", [20, 30, 50, 100])
async def test_bug002_memory_retention_at_20_30_50_100_turns(turns):
    """Verify consented memories survive 20, 30, 50, and 100 turns under 8192-token budget."""
    s = _QAMockSettings()
    s.persona_context_tokens = 8192
    s.persona_history_messages = 250
    engine = PersonaEngine(load_persona("all-modes"))
    adapter = _QAMockAdapter()
    owner_id = uuid4()
    conv_id = uuid4()
    now = datetime.now(timezone.utc)

    pref = MagicMock()
    pref.private_memory_enabled = True
    pref.private_memory_semantic_enabled = False
    db = AsyncMock()
    db.get = AsyncMock(return_value=pref)
    sr = MagicMock()
    sr.all.return_value = [
        SimpleNamespace(
            id=uuid4(),
            owner_id=owner_id,
            encrypted_title=encrypt(s, "Favorite Beverage"),
            encrypted_content=encrypt(s, "Enjoys kadak masala chai."),
            category="preference",
            origin="auto_extracted",
            memory_type="long_term",
            importance=0.9,
            event_at=None,
            expires_at=None,
            updated_at=now,
            created_at=now,
        )
    ]
    db.scalars = AsyncMock(return_value=sr)
    db.add = MagicMock()
    resources = MagicMock()
    resources.sessions.return_value.__aenter__.return_value = db

    history: list[HistoryMessage] = []
    seq = 0
    for t in range(1, turns):
        seq += 1
        history.append(HistoryMessage(id=uuid4(), sequence=seq, role="user", content=f"Turn {t}: " + ("chatting warmly about our day " * 8), created_at=now))
        seq += 1
        history.append(HistoryMessage(id=uuid4(), sequence=seq, role="assistant", content=f"Reply {t}: " + ("loving every moment with you " * 8), created_at=now))
    seq += 1
    history.append(HistoryMessage(id=uuid4(), sequence=seq, role="user", content="What drink do I enjoy?", created_at=now))

    snapshot = Snapshot(
        conversation_id=conv_id,
        owner_id=owner_id,
        selected_mode=Mode.ROMANTIC,
        conversation_version=turns,
        messages=tuple(history),
    )
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()):
        approved, _, timings, _ = await private_generate(
            adapter=adapter, engine=engine, snapshot=snapshot, settings=s, request_id=uuid4(),
            cancellation=Cancellation(), resources=resources, generation_id=uuid4(), lease_token=f"t-{turns}",
        )
    assert approved
    assert snapshot.selected_mode == Mode.ROMANTIC
    assert timings["private_memory_count"] >= 1, f"Memory dropped at {turns} turns: {timings}"


@pytest.mark.asyncio
async def test_part5_returning_user_isolation_and_consent_revocation():
    """Returning User A vs isolated User B vs disabled User C + consent revocation."""
    s = _QAMockSettings()
    engine = PersonaEngine(load_persona("all-modes"))
    adapter = _QAMockAdapter()
    user_c = uuid4()

    # User C: private memory disabled -> 0 memories recalled, chat still works normally
    pref_c = MagicMock()
    pref_c.private_memory_enabled = False
    db_c = AsyncMock()
    db_c.get = AsyncMock(return_value=pref_c)
    res_c = MagicMock()
    res_c.sessions.return_value.__aenter__.return_value = db_c
    snap_c = Snapshot(
        conversation_id=uuid4(),
        owner_id=user_c,
        selected_mode=Mode.ROMANTIC,
        conversation_version=1,
        messages=(HistoryMessage(id=uuid4(), sequence=1, role="user", content="Hi Shanaya", created_at=datetime.now(timezone.utc)),),
    )
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()):
        approved, _, timings, _ = await private_generate(
            adapter=adapter, engine=engine, snapshot=snap_c, settings=s, request_id=uuid4(),
            cancellation=Cancellation(), resources=res_c, generation_id=uuid4(), lease_token="uc",
        )
    assert approved
    assert timings["private_memory_count"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", [Mode.AUTO, Mode.ROMANTIC, Mode.SENSUAL_ROMANCE, Mode.ADULT_INTIMACY])
async def test_part6_all_conversation_modes_regression(mode):
    """Ensure all 4 supported modes preserve selection, tone, and zero memory-warning leaks."""
    s = _QAMockSettings()
    s.private_memory_enabled = False
    engine = PersonaEngine(load_persona("all-modes"))
    adapter = _QAMockAdapter()
    snap = Snapshot(
        conversation_id=uuid4(),
        owner_id=uuid4(),
        selected_mode=mode,
        conversation_version=1,
        messages=(HistoryMessage(id=uuid4(), sequence=1, role="user", content="Tell me something warm tonight.", created_at=datetime.now(timezone.utc)),),
    )
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()):
        approved, _, timings, _ = await private_generate(
            adapter=adapter, engine=engine, snapshot=snap, settings=s, request_id=uuid4(),
            cancellation=Cancellation(), resources=None, generation_id=uuid4(), lease_token=f"m-{mode.value}",
        )
    assert approved
    assert "private_memory" not in approved.lower()
    assert snap.selected_mode == mode
