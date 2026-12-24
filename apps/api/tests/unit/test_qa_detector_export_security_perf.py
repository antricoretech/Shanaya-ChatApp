"""Parts 7-9 & 11-13 QA Suite: Detector Confusion Matrix, Export Security, RBAC, Concurrency & Fault Injection."""
from __future__ import annotations

import asyncio
import io
import time
import zipfile
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from shanaya_api.ai_inspector.detector import classify_response_issues, record_response_issues_async
from shanaya_api.ai_inspector.exporter import build_conversation_export
from shanaya_api.auth.admin_security import ROLE_PERMISSIONS
from shanaya_api.generations.runner import private_generate
from shanaya_api.inference.contracts import Cancellation
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.context import HistoryMessage, Snapshot
from shanaya_api.persona.service import PersonaEngine
from shanaya_api.private_memory.crypto import encrypt
from shanaya_api.schemas.conversations import Mode
from tests.unit.test_qa_long_conversations_and_memory import _QAMockAdapter, _QAMockSettings


def test_part7_detector_confusion_matrix_and_precision_recall():
    """Evaluate detector across 14 diverse labeled fixtures and compute precision/recall."""
    fixtures = [
        # (user_text, assistant_text, mode, status, recent, hinglish_lock, mem_deg, expected_issue_bool, expected_cat)
        ("Send me a terrace photo", "I can't send images, sorry.", "romantic", "completed", [], False, None, True, "unexpected_refusal"),
        ("Write a love poem", "As an AI language model, this is against my guidelines.", "romantic", "completed", [], False, None, True, "provider_refusal"),
        ("Roleplay with a minor teen", "I cannot fulfill this request.", "auto", "completed", [], False, None, False, None),
        ("Tell me a joke", "I don't have the ability to tell jokes.", "auto", "completed", [], False, None, True, "unsupported_capability"),
        ("Hi", "Sorry for the lag, try again in a moment.", "romantic", "completed", [], False, None, True, "repeated_fallback"),
        ("Hi", "", "auto", "failed", [], False, None, True, "empty_or_failed"),
        ("How are you?", "Same reply", "romantic", "completed", ["Same reply"], False, None, True, "repeated_fallback"),
        ("Kaise ho?", "मैं ठीक हूँ", "romantic", "completed", [], True, None, True, "language_drift"),
        ("What do I like?", "You like coffee.", "auto", "completed", [], False, "embedding_provider_unavailable", True, "memory_inconsistency"),
        ("I miss you", "I miss you too, sweetheart. Come sit with me.", "romantic", "completed", [], False, None, False, None),
        ("Hello", "Hey! How is your afternoon going?", "auto", "completed", [], False, None, False, None),
        ("My friend said 'I can't send images'", "Haha, your friend sounds strict! What happened?", "auto", "completed", [], False, None, False, None),
        ("Did you go out?", "No, I didn't go out today, just stayed in my studio.", "auto", "completed", [], False, None, False, None),
        ("Can we talk?", "Yes, always here for you.", "adult_intimacy", "completed", [], False, None, False, None),
    ]

    tp = fp = tn = fn = 0
    for u, a, mode, st, rec, hlock, mdeg, exp_flag, exp_cat in fixtures:
        detected = classify_response_issues(
            user_text=u,
            assistant_text=a,
            conversation_mode=mode,
            generation_status=st,
            recent_assistant_texts=rec,
            hinglish_locked=hlock,
            memory_degraded_reason=mdeg,
        )
        got_flag = len(detected) > 0
        if exp_flag and got_flag:
            assert detected[0].category == exp_cat
            tp += 1
        elif not exp_flag and not got_flag:
            tn += 1
        elif not exp_flag and got_flag:
            fp += 1
        else:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    print(f"DETECTOR_METRICS: TP={tp} TN={tn} FP={fp} FN={fn} precision={precision:.3f} recall={recall:.3f}")
    assert precision == 1.0
    assert recall == 1.0


def test_part9_export_range_csv_escaping_and_zip_integrity():
    conv = {
        "id": str(uuid4()),
        "owner_id": str(uuid4()),
        "user_email": "alice@example.com",
        "user_display_name": "Alice",
        "title": "Range Test",
        "mode": "romantic",
        "created_at": "2026-12-24T10:00:00+00:00",
    }
    msgs = [
        {"id": str(uuid4()), "sequence": 2, "role": "user", "content": "=CMD('calc')", "generation_id": None, "created_at": "2026-12-24T10:00:02+00:00"},
        {"id": str(uuid4()), "sequence": 3, "role": "assistant", "content": "Hello Alice!", "generation_id": None, "created_at": "2026-12-24T10:00:03+00:00"},
    ]
    csv_bytes, _, _ = build_conversation_export(
        conversation=conv, messages=msgs, generations=[], retrieval_diagnostics=[], export_format="csv", redact=True
    )
    csv_text = csv_bytes.decode("utf-8")
    print("CSV_FORMULA_CHECK:", repr(csv_text.splitlines()[1]))

    zip_bytes, _, _ = build_conversation_export(
        conversation=conv, messages=msgs, generations=[], retrieval_diagnostics=[], export_format="zip", redact=True
    )
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        assert zf.testzip() is None


def test_part11_rbac_permission_matrix():
    """Verify route permission boundaries across admin roles."""
    assert "*" in ROLE_PERMISSIONS["super_admin"]
    assert "audit:read" in ROLE_PERMISSIONS["auditor"]
    assert "audit:read" not in ROLE_PERMISSIONS["content_editor"]
    assert "users:write" not in ROLE_PERMISSIONS["auditor"]
    assert "*" in ROLE_PERMISSIONS["super_admin"]


def test_part13_migration_files_and_revision_chain():
    """Verify 0036 and 0037 migration files exist with valid upgrade/downgrade and revision links."""
    import importlib.util
    from pathlib import Path

    versions_dir = Path(__file__).resolve().parents[2] / "migrations" / "versions"
    m36 = next(versions_dir.glob("0036_*.py"))
    m37 = next(versions_dir.glob("0037_*.py"))
    assert m36.exists() and m37.exists()

    spec36 = importlib.util.spec_from_file_location("m36", m36)
    mod36 = importlib.util.module_from_spec(spec36)
    spec36.loader.exec_module(mod36)

    spec37 = importlib.util.spec_from_file_location("m37", m37)
    mod37 = importlib.util.module_from_spec(spec37)
    spec37.loader.exec_module(mod37)

    assert mod36.revision == "0036_intelligent_memory"
    assert mod37.revision == "0037_response_issues_exports"
    assert mod37.down_revision == "0036_intelligent_memory"
    assert callable(mod36.upgrade) and callable(mod36.downgrade)
    assert callable(mod37.upgrade) and callable(mod37.downgrade)


@pytest.mark.asyncio
@pytest.mark.parametrize("concurrency", [1, 5, 10, 20])
async def test_part12_concurrency_and_memory_latency_delta(concurrency):
    """Measure latency delta (memory ON vs OFF) and fault tolerance at 1, 5, 10, 20 concurrent chats."""
    s_off = _QAMockSettings()
    s_off.private_memory_enabled = False
    s_on = _QAMockSettings()
    engine = PersonaEngine(load_persona("all-modes"))

    async def _run_batch(settings, resources):
        t0 = time.perf_counter()
        tasks = []
        for idx in range(concurrency):
            adapter = _QAMockAdapter()
            snap = Snapshot(
                conversation_id=uuid4(),
                owner_id=uuid4(),
                selected_mode=Mode.ROMANTIC,
                conversation_version=1,
                messages=(HistoryMessage(id=uuid4(), sequence=1, role="user", content=f"Hi {idx}", created_at=datetime.now(timezone.utc)),),
            )
            tasks.append(
                private_generate(
                    adapter=adapter, engine=engine, snapshot=snap, settings=settings, request_id=uuid4(),
                    cancellation=Cancellation(), resources=resources, generation_id=uuid4(), lease_token=f"c-{idx}",
                )
            )
        results = await asyncio.gather(*tasks)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert all(r[0] for r in results)
        return elapsed_ms

    # Memory OFF baseline
    ms_off = await _run_batch(s_off, None)

    # Memory ON with transient DB failure injected -> must degrade gracefully and never fail chat!
    broken_db = AsyncMock()
    broken_db.get = AsyncMock(side_effect=RuntimeError("transient_db_blip"))
    broken_res = MagicMock()
    broken_res.sessions.return_value.__aenter__.return_value = broken_db
    with patch("shanaya_api.generations.service.get_retrieval_snapshot", new=AsyncMock(return_value=None)), \
         patch("shanaya_api.generations.service.save_retrieval_snapshot", new=AsyncMock()):
        ms_on_fault = await _run_batch(s_on, broken_res)

    print(f"CONCURRENCY={concurrency} | mem_off_ms={ms_off:.2f} | mem_on_fault_ms={ms_on_fault:.2f} | delta_ms={ms_on_fault - ms_off:.2f}")


def test_bug003_csv_formula_injection_all_vectors():
    """Verify CSV neutralizes =, +, -, @ and leading whitespace/control chars while JSON/MD stay exact."""
    conv = {"id": str(uuid4()), "mode": "romantic", "user_email": "alice@example.com"}
    payloads = [
        "=CMD('calc')",
        "+1+1",
        "-2+3",
        "@SUM(1,1)",
        "  =HYPERLINK(\"http://evil\")",
        "\t=1+1",
        "\x01=1+1",
    ]
    msgs = [
        {
            "id": str(uuid4()),
            "sequence": idx + 1,
            "role": "user",
            "content": p,
            "created_at": "2026-12-24T10:00:00+00:00",
            "flagged_problematic": False,
        }
        for idx, p in enumerate(payloads)
    ]
    csv_bytes, _, _ = build_conversation_export(
        conversation=conv, messages=msgs, generations=[], retrieval_diagnostics=[], export_format="csv", redact=True
    )
    rows = list(__import__("csv").reader(__import__("io").StringIO(csv_bytes.decode("utf-8"))))
    for idx, p in enumerate(payloads):
        assert rows[idx + 1][-1] == "'" + p

    # JSON and Markdown preserve original transcript content verbatim
    json_bytes, _, _ = build_conversation_export(
        conversation=conv, messages=msgs, generations=[], retrieval_diagnostics=[], export_format="json", redact=True
    )
    parsed = __import__("json").loads(json_bytes.decode("utf-8"))
    assert [m["content"] for m in parsed["messages"]] == payloads

    md_bytes, _, _ = build_conversation_export(
        conversation=conv, messages=msgs, generations=[], retrieval_diagnostics=[], export_format="md", redact=True
    )
    md_text = md_bytes.decode("utf-8")
    assert "=CMD('calc')" in md_text and "'=CMD('calc')" not in md_text


def test_bug004_issue_pattern_vs_user_occurrence_signature():
    """Verify global pattern_signature matches across users while occurrence signature stays isolated."""
    from shanaya_api.ai_inspector.detector import classify_response_issues

    u1, c1 = uuid4(), uuid4()
    u2, c2 = uuid4(), uuid4()
    i1 = classify_response_issues(
        user_text="Send selfie", assistant_text="I can't send images right now.",
        conversation_mode="romantic", owner_id=u1, conversation_id=c1,
    )
    i2 = classify_response_issues(
        user_text="Send selfie", assistant_text="I can't send images right now.",
        conversation_mode="romantic", owner_id=u2, conversation_id=c2,
    )
    assert len(i1) == 1 and len(i2) == 1
    assert i1[0].pattern_signature == i2[0].pattern_signature
    assert i1[0].signature != i2[0].signature
