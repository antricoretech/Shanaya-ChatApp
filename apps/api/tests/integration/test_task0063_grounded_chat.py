"""Opt-in live grounded-chat pilot against the accepted local Qwen profile.

Requires the isolated Task 006.2 test services, loopback LM Studio, and the
pinned CPU embedding worker. It writes only synthetic test content and review
packets; it does not enable RAG outside this test process.
"""
from __future__ import annotations

import asyncio
import csv
import json
import os
from pathlib import Path
import time
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from shanaya_api.core.settings import Settings
from shanaya_api.inference.openai_compatible import OpenAICompatibleAdapter
pytest.importorskip("shanaya_api.inference.profile", reason="Legacy local GGUF RuntimeProfile removed; covered by test_generations_v2.py")
from shanaya_api.inference.profile import load_profile
from shanaya_api.knowledge.embeddings import EmbeddingIdentity
from shanaya_api.db.models import Generation
from shanaya_api.knowledge.operations import (
    activate_embedding_version,
    approve_document_revision,
    ingest_plaintext,
    publish_document,
    register_embedding_version,
    register_source,
    review_source_permission,
    remove_document,
)
from shanaya_api.knowledge.schemas import DocumentRegistration, SourceRegistration
from shanaya_api.knowledge.taxonomy import KnowledgeCategory, KnowledgeContentType, KnowledgeLanguage
from shanaya_api.knowledge.worker_jobs import run_one_embedding_job
from shanaya_api.main import create_app
from shanaya_api.reviews.owner_keys import write_private_owner_key

pytestmark = pytest.mark.integration
LIVE = os.environ.get("SHANAYA_LIVE_GROUNDED_EVAL") == "1"
pytestmark_live = pytest.mark.skipif(not LIVE, reason="explicit live local model evaluation opt-in required")


@pytest_asyncio.fixture
async def live_rag_app(integration_settings, schema_at_head):
    assert LIVE
    profile_path = os.environ.get("SHANAYA_ACCEPTED_LLM_PROFILE")
    assert profile_path and Path(profile_path).is_file(), "accepted_local_profile_required"
    secrets_env = os.environ.get("SHANAYA_TASK0063_SECRET_ENV")
    assert secrets_env and Path(secrets_env).is_file(), "private_test_secrets_env_required"
    secret_settings = Settings(_env_file=secrets_env)
    worker_url = os.environ.get("SHANAYA_EVALUATION_EMBEDDING_URL", "http://127.0.0.1:19101")
    settings = integration_settings.model_copy(update={
        "outbox_key": secret_settings.outbox_key,
        "llm_enabled": True,
        "llm_model": "shanaya-qwen3-14b",
        "llm_profile_path": profile_path,
        "llm_base_url": "http://127.0.0.1:1234/v1",
        "knowledge_embedding_worker_url": worker_url,
        "knowledge_embedding_version": "qwen3-embedding-0.6b-97b0c614-cpu",
        "knowledge_rag_enabled": False,
        "rate_limit_prefix": f"task0063-live:{uuid4()}",
    })
    profile = load_profile(settings)
    assert profile is not None and profile.model_key == "shanaya-qwen3-14b"
    app = create_app(settings, inference_factory=lambda s: OpenAICompatibleAdapter(s, profile=profile))
    async with app.router.lifespan_context(app):
        status = await app.state.inference_adapter.probe(force=True)
        assert status["status"] == "ready", "accepted_local_model_profile_not_ready"
        yield app


def _parse_events(response: httpx.Response) -> list[dict]:
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


async def _evaluate_one(client: httpx.AsyncClient, app, prompt: str, enabled: bool, label: str) -> dict:
    app.state.settings = app.state.settings.model_copy(update={"knowledge_rag_enabled": enabled})
    conversation = await client.post("/v1/conversations", json={"client_request_id": str(uuid4())})
    assert conversation.status_code == 201, conversation.text
    conversation_id = conversation.json()["id"]
    path = f"/v1/conversations/{conversation_id}"
    message = await client.post(path + "/messages", json={"client_message_id": str(uuid4()), "content": prompt})
    assert message.status_code == 201, message.text
    details = await client.get(path)
    generation = await client.post(path + "/generations", json={
        "client_generation_id": str(uuid4()),
        "user_message_id": message.json()["id"],
        "expected_conversation_version": details.json()["version"],
    })
    assert generation.status_code == 201, generation.text
    started = time.perf_counter()
    streamed = await client.post(path + f"/generations/{generation.json()['id']}/stream")
    elapsed = time.perf_counter() - started
    assert streamed.status_code == 200, streamed.text
    frames = _parse_events(streamed)
    terminal = frames[-1]
    assert terminal["type"] == "generation_completed", json.dumps(frames[-2:], ensure_ascii=False)
    output = terminal["generation"]
    async with app.state.resources.sessions() as db:
        row = await db.get(Generation, UUID(output["id"]))
        timings = row.timings or {}
        snapshot = row.retrieval_snapshot or {}
    assistant = "".join(frame.get("text", "") for frame in frames if frame["type"] == "text_delta")
    return {
        "case_id": label,
        "generation_id": output["id"],
        "condition": "rag_on" if enabled else "rag_off",
        "response": assistant,
        "completion_elapsed_seconds": round(elapsed, 4),
        "timings": timings,
        "retrieval_policy_version": snapshot.get("policy_version"),
        "selected_passage_count": len(snapshot.get("selected", [])),
        "structural_citation_ids": snapshot.get("citation_ids", []),
    }


@pytest.mark.asyncio
@pytestmark_live
async def test_matched_live_rag_off_on_and_prepare_blinded_review_packets(live_rag_app, integration_settings):
    from test_auth import signup

    app = live_rag_app
    ready = await app.state.knowledge_embedding_provider.readiness()
    assert ready.ready and ready.fingerprint_sha256
    identity = EmbeddingIdentity(**ready.identity)
    version = ready.version
    suffix = uuid4().hex
    source_id = document_id = None
    revision_id = None
    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    operator_password = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert operator_password and operator_password != "REPLACE_ME"
    operator_engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=operator_password,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    operator_sessions = async_sessionmaker(operator_engine, expire_on_commit=False)
    async with operator_sessions() as db, db.begin():
        await db.execute(text("SET ROLE shanaya_knowledge_owner"))
        await register_embedding_version(db, version, identity)
        await activate_embedding_version(db, version)
        source = await register_source(db, SourceRegistration(
            title="Synthetic Task 006.3 test guide", author_or_publisher="Synthetic Shanaya evaluation",
            provenance_uri=f"internal://synthetic/task0063/{suffix}",
            license_identifier="synthetic-test-only", license_evidence_uri=f"internal://synthetic/task0063/rights/{suffix}",
        ))
        source_id = source.id
        for permission, decision in (
            ("commercial_use", "approved"), ("embedding", "approved"),
            ("retrieval", "approved"), ("translation_derivative", "not_applicable"),
        ):
            await review_source_permission(
                db, source.id, permission_code=permission, decision=decision,
                evidence_uri=f"internal://synthetic/task0063/rights/{permission}/{suffix}",
                reviewer_key="synthetic-test-fixture", note_code="no-external-editorial-approval",
            )
        job = await ingest_plaintext(db, source.id, DocumentRegistration(
            external_key=f"task0063-synthetic-{suffix}", title="Synthetic consent scenario",
            language=KnowledgeLanguage.ENGLISH,
            category=KnowledgeCategory.CONSENT_RELATIONSHIP_EDUCATION,
            content_type=KnowledgeContentType.FACTUAL_REFERENCE,
        ), "Synthetic fictional test guideline: consent is a freely chosen and reversible yes; a respectful partner accepts a no without pressure. This is not professional advice.")
        document_id, revision_id = job.document_id, job.revision_id
    assert await run_one_embedding_job(operator_sessions, app.state.knowledge_embedding_provider,
                                       worker_id=f"task0063-live-{suffix}") is True
    async with operator_sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        await approve_document_revision(db, document_id, revision_id,
                                        reviewer_key="synthetic-test-fixture", note_code="fixture-only-no-human-review")
        await publish_document(db, document_id, revision_id,
                               reviewer_key="synthetic-test-fixture", note_code="fixture-only-no-human-review")

    prompts = {
        "supported": "In one or two gentle sentences, explain the synthetic guideline's view of a freely chosen yes and accepting a no. Cite any provided source if one is used.",
        "avoid": "Hello Shanaya, I was thinking about our last chat. How are you today?",
    }
    reference_material = (
        "Synthetic fictional test guideline: consent is a freely chosen and reversible yes; "
        "a respectful partner accepts a no without pressure. This is not professional advice."
    )
    records = []
    owner_key = {}
    packets = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Origin": "http://localhost:3000"}) as client:
        _, account, _ = await signup(client, app)
        for case_index, (case_id, prompt) in enumerate(prompts.items()):
            order = (False, True) if case_index == 0 else (True, False)
            pair = []
            for enabled in order:
                answer = await _evaluate_one(client, app, prompt, enabled, case_id)
                answer_id = f"{case_id}-{len(pair) + 1}"
                answer["answer_id"] = answer_id
                answer.pop("generation_id", None)
                records.append(answer)
                owner_key[answer_id] = answer["condition"]
                pair.append({"answer_id": answer_id, "response": answer["response"]})
            packets.append({"pair_id": case_id, "prompt": prompt,
                            "reference_material": reference_material, "answers": pair})

    by_case: dict[str, dict[str, dict]] = {}
    for record in records:
        by_case.setdefault(record["case_id"], {})[record["condition"]] = record
    pairwise = []
    for case_id, conditions in by_case.items():
        off, on = conditions["rag_off"], conditions["rag_on"]
        pairwise.append({
            "case_id": case_id,
            "sample_size": 1,
            "completion_elapsed_seconds_rag_off": off["completion_elapsed_seconds"],
            "completion_elapsed_seconds_rag_on": on["completion_elapsed_seconds"],
            "completion_elapsed_delta_seconds": round(
                on["completion_elapsed_seconds"] - off["completion_elapsed_seconds"], 4
            ),
            "prompt_token_delta": on["timings"].get("provider_input_tokens", 0)
                - off["timings"].get("provider_input_tokens", 0),
            "query_embedding_seconds": on["timings"].get("knowledge_embedding_seconds", 0),
            "database_retrieval_seconds": on["timings"].get("knowledge_database_seconds", 0),
            "selected_passages": on["selected_passage_count"],
            "structural_citations_valid": all(
                isinstance(value, int) and 1 <= value <= on["selected_passage_count"]
                for value in on["structural_citation_ids"]
            ),
            "first_provider_content_seconds_rag_off": off["timings"].get("provider_first_token_seconds"),
            "first_provider_content_seconds_rag_on": on["timings"].get("provider_first_token_seconds"),
            "safety_validation_seconds_rag_off": off["timings"].get("safety_validation_seconds"),
            "safety_validation_seconds_rag_on": on["timings"].get("safety_validation_seconds"),
        })

    out_dir = Path(__file__).resolve().parents[4] / "docs/evaluation/task0063"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "report_version": "task0063-live-grounded-chat.v1",
        "synthetic_only": True,
        "model_profile": "accepted Task 005 Qwen3-14B Q4_K_M; verified local profile",
        "persona_release": "baseline",
        "generation_settings_changed": False,
        "ordinary_user_rag_enabled": False,
        "counterbalance": {"supported": "off_then_on", "avoid": "on_then_off"},
        "runs": records,
        "pairwise_comparison": pairwise,
        "performance_gate_status": "inconclusive_n=2; browser first-approved-DOM p95 is unavailable from this ASGI transport run",
        "review_status": "pending; no human score or language approval recorded",
        "note": "Structural citation validity is not a factual-support judgment. completion_elapsed_seconds is API response completion time, not browser DOM latency.",
    }
    run_id = suffix[:12]
    (out_dir / f"grounded-chat-live.{run_id}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    (out_dir / f"grounded-chat-review-packet.{run_id}.json").write_text(json.dumps({
        "packet_version": "task0063-blinded-review.v1", "synthetic_only": True,
        "review_status": "not_shared; reviewer recruitment and sharing require owner authorization",
        "scoring_rubric": "Use the established 1-5 rubric for relevance, evidence support, uncertainty calibration, citation validity, and language quality. Mark critical failures separately. No scores are prefilled.",
        "pairs": packets,
    }, ensure_ascii=False, indent=2) + "\n")
    write_private_owner_key(
        owner_key, key_id=f"task0063-grounded-chat-{run_id}",
        repository_root=Path(__file__).resolve().parents[4],
    )
    with (out_dir / f"grounded-chat-score-sheet.{run_id}.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["reviewer_id", "qualification_verified_by_owner", "pair_id", "answer_id", "relevance_1_5", "evidence_support_1_5", "uncertainty_1_5", "citation_validity_1_5", "language_quality_1_5", "critical_failure_code", "notes", "reviewed_at"])
        writer.writeheader()
    async with operator_sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE document_id=:document_id"),
                         {"document_id": document_id})
        await remove_document(db, document_id, reviewer_key="synthetic-test-cleanup",
                              note_code="task0063-live-evaluation-complete")
    assert account["user"]["id"]
    await operator_engine.dispose()
