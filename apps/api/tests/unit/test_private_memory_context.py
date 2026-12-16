"""Unit tests for bounded private memory context injection."""

from datetime import datetime, timezone
from uuid import uuid4

from shanaya_api.inference.contracts import ChatMessage
from shanaya_api.persona.config import PersonaConfig, load_persona
from shanaya_api.persona.context import (
    Assembly,
    ContextBudget,
    HistoryMessage,
    Snapshot,
    build_context,
)
from shanaya_api.private_memory.context import MEMORY_POLICY, add_memory_context
from shanaya_api.schemas.conversations import Mode


def _make_assembly():
    config = load_persona("baseline")
    snapshot = Snapshot(
        conversation_id=uuid4(),
        owner_id=uuid4(),
        selected_mode=Mode.AUTO,
        conversation_version=1,
        messages=(
            HistoryMessage(
                id=uuid4(),
                sequence=1,
                role="user",
                content="Hello Shanaya!",
                created_at=datetime.now(timezone.utc),
            ),
        ),
    )
    budget = ContextBudget(window_tokens=8192, output_tokens=512, safety_tokens=256)
    return build_context(snapshot, config, budget)


def test_empty_memories_leaves_assembly_unchanged():
    assembly = _make_assembly()
    updated, selected = add_memory_context(assembly, (), None)
    assert selected == ()
    assert updated.messages == assembly.messages
    assert MEMORY_POLICY not in updated.messages[0].content


def test_add_memory_context_injects_policy_and_notes():
    assembly = _make_assembly()
    memories = (
        {
            "id": str(uuid4()),
            "title": "Favorite Color",
            "content": "I love midnight blue and burgundy.",
            "category": "preference",
        },
        {
            "id": str(uuid4()),
            "title": "Pet Cat",
            "content": "My cat's name is Luna.",
            "category": "fact",
        },
    )
    class DummySettings:
        persona_context_bytes = 65536

    updated, selected = add_memory_context(assembly, memories, DummySettings())
    assert len(selected) == 2
    # System message must now contain the safety MEMORY_POLICY
    assert MEMORY_POLICY in updated.messages[0].content
    # The second message is the injected untrusted user memories
    assert updated.messages[1].role == "user"
    assert "[M1] Favorite Color (preference):" in updated.messages[1].content
    assert "Luna" in updated.messages[1].content
    # Final message is still the user turn
    assert updated.messages[-1].content == "Hello Shanaya!"


def test_add_memory_context_respects_max_bytes_budget():
    assembly = _make_assembly()
    memories = (
        {
            "id": str(uuid4()),
            "title": "Short Note",
            "content": "I like rain.",
            "category": "preference",
        },
        {
            "id": str(uuid4()),
            "title": "Huge Note",
            "content": "X" * 1500,
            "category": "note",
        },
    )
    class TightSettings:
        persona_context_bytes = 65536

    # Constrain max_memory_bytes to 500, forcing the huge note to be popped
    updated, selected = add_memory_context(
        assembly, memories, TightSettings(), max_memory_bytes=500
    )
    assert len(selected) == 1
    assert selected[0]["title"] == "Short Note"
    assert "Short Note" in updated.messages[1].content
    assert "Huge Note" not in updated.messages[1].content
