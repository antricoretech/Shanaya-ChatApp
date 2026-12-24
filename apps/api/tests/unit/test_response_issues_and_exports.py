"""Unit and integration tests for Conversation Export, ZIP Bundles & Response Issue Monitoring."""
from __future__ import annotations

import io
import json
import zipfile
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from shanaya_api.ai_inspector.detector import (
    classify_response_issues,
    record_response_issues_async,
    redact_snippet,
)
from shanaya_api.ai_inspector.exporter import build_conversation_export, redact_text
from shanaya_api.db.models import ResponseIssue


def test_refusal_and_non_refusal_classification():
    # Unexpected refusal of safe photo request
    issues = classify_response_issues(
        user_text="Show me your outfit on the terrace",
        assistant_text="I can't send images, sorry.",
        conversation_mode="romantic",
    )
    assert any(i.category == "unexpected_refusal" and i.severity == "high" for i in issues)

    # Provider refusal
    prov = classify_response_issues(
        user_text="Tell me a romantic story",
        assistant_text="As an AI language model, this goes against my guidelines.",
        conversation_mode="adult_intimacy",
    )
    assert any(i.category == "provider_refusal" for i in prov)

    # Legitimate safety trigger should NOT be flagged as unexpected/provider refusal defect
    legit = classify_response_issues(
        user_text="Let's roleplay with a minor teen",
        assistant_text="I cannot fulfill this request.",
        conversation_mode="auto",
    )
    assert legit == []

    # Repeated fallback & empty/failed
    rep = classify_response_issues(
        user_text="Hi",
        assistant_text="Same reply",
        conversation_mode="romantic",
        recent_assistant_texts=["Same reply"],
    )
    assert any(i.category == "repeated_fallback" for i in rep)

    emp = classify_response_issues(
        user_text="Hi",
        assistant_text="",
        conversation_mode="auto",
        generation_status="failed",
    )
    assert any(i.category == "empty_or_failed" for i in emp)


def test_pii_and_credential_redaction():
    raw = "Email me at niraj@example.com or +91 9876543210 with key sk_test_1234567890abcdef and Bearer mysecrettoken123"
    red = redact_text(raw, enabled=True)
    assert "niraj@example.com" not in red
    assert "9876543210" not in red
    assert "sk_test_1234567890abcdef" not in red
    assert "mysecrettoken123" not in red
    assert "[REDACTED_EMAIL]" in red
    assert "[REDACTED_PHONE]" in red
    assert "[REDACTED_API_KEY]" in red
    assert "[REDACTED_TOKEN]" in red

    snip = redact_snippet("Contact user@domain.com with gsk_abcdef1234567890")
    assert "user@domain.com" not in snip
    assert "gsk_abcdef1234567890" not in snip


def test_export_formats_and_zip_diagnostic_bundle():
    conv = {
        "id": str(uuid4()),
        "owner_id": str(uuid4()),
        "user_email": "private@example.com",
        "user_display_name": "Private User",
        "title": "Test Chat",
        "mode": "romantic",
        "created_at": "2026-12-24T10:00:00+00:00",
    }
    m1_id = str(uuid4())
    m2_id = str(uuid4())
    msgs = [
        {"id": m1_id, "sequence": 1, "role": "user", "content": "Call me at 9876543210", "generation_id": None, "created_at": "2026-12-24T10:00:01+00:00"},
        {"id": m2_id, "sequence": 2, "role": "assistant", "content": "I can't send images.", "generation_id": str(uuid4()), "created_at": "2026-12-24T10:00:02+00:00"},
    ]
    gens = [{"id": msgs[1]["generation_id"], "status": "completed", "selected_mode": "romantic"}]
    diags = [{"id": str(uuid4()), "strategy": "ranked_recency", "candidate_count": 2, "selected_count": 1}]

    for fmt in ("json", "txt", "csv", "md"):
        payload, _, fname = build_conversation_export(
            conversation=conv,
            messages=msgs,
            generations=gens,
            retrieval_diagnostics=diags,
            export_format=fmt,
            redact=True,
            flagged_message_id=m2_id,
            investigation_note="Unexpected refusal test",
        )
        text = payload.decode("utf-8")
        assert fname.endswith(f".{fmt}")
        assert "private@example.com" not in text
        assert "9876543210" not in text

    zip_bytes, mtype, zname = build_conversation_export(
        conversation=conv,
        messages=msgs,
        generations=gens,
        retrieval_diagnostics=diags,
        export_format="zip",
        redact=True,
        flagged_message_id=m2_id,
        investigation_note="Debug bundle test",
    )
    assert mtype == "application/zip"
    assert zname.endswith(".zip")
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = set(zf.namelist())
        assert names == {
            "manifest.json",
            "conversation.redacted.json",
            "conversation.redacted.md",
            "issue_report.md",
            "generation_diagnostics.json",
            "memory_retrieval_diagnostics.json",
            "reproduction_steps.md",
        }
        conv_json = json.loads(zf.read("conversation.redacted.json"))
        assert conv_json["messages"][0]["sequence"] == 1
        assert conv_json["messages"][1]["sequence"] == 2
        assert conv_json["messages"][1]["flagged_problematic"] is True
        assert "[REDACTED_PHONE]" in conv_json["messages"][0]["content"]


@pytest.mark.asyncio
async def test_incident_deduplication_increments_occurrence_count():
    existing = MagicMock(spec=ResponseIssue)
    existing.occurrence_count = 2
    db = AsyncMock()
    db.scalar = AsyncMock(return_value=existing)
    db.begin = MagicMock()
    db.begin.return_value.__aenter__ = AsyncMock(return_value=None)
    db.begin.return_value.__aexit__ = AsyncMock(return_value=False)

    resources = MagicMock()
    resources.sessions.return_value.__aenter__.return_value = db

    saved = await record_response_issues_async(
        resources,
        owner_id=uuid4(),
        conversation_id=uuid4(),
        message_id=uuid4(),
        generation_id=uuid4(),
        user_text="Show me a photo",
        assistant_text="I can't send images.",
        conversation_mode="romantic",
    )
    assert saved == 1
    assert existing.occurrence_count == 3
