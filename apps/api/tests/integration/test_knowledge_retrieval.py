from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from shanaya_api.knowledge.embeddings import EmbeddingIdentity, EmbeddingWorkerReadiness
from shanaya_api.knowledge.models import (
    KnowledgeDocument,
    KnowledgeDocumentRevision,
    KnowledgeIngestionJob,
    KnowledgeReviewEvent,
    KnowledgeSource,
    utcnow,
)
from shanaya_api.knowledge.operations import (
    KnowledgeOperationError,
    approve_document_revision,
    activate_embedding_version,
    depublication,
    ingest_plaintext,
    publish_document,
    queue_reembedding,
    register_embedding_version,
    register_source,
    review_source_permission,
    remove_document,
)
from shanaya_api.knowledge.retrieval import retrieve, retrieve_snapshot
from shanaya_api.knowledge.schemas import DocumentRegistration, SourceRegistration
from shanaya_api.knowledge.taxonomy import KnowledgeCategory, KnowledgeContentType, KnowledgeLanguage
from shanaya_api.knowledge.worker_jobs import (
    _renew_claim,
    cancel_embedding_job,
    claim_embedding_job,
    run_one_embedding_job,
)

pytestmark = pytest.mark.integration

VECTOR = [1.0] + [0.0] * 1023


class IntegrationEmbeddingProvider:
    def __init__(self):
        self.version = f"integration-test-embedding-{uuid4().hex}"
        self.identity = EmbeddingIdentity(
            provider="test-only", model_name="deterministic-test-vector",
            model_revision="fixture-v1", artifact_hashes={}, tokenizer_version="fixture-tokenizer-v1",
            library_versions={"fixture": "1"}, query_format="raw", document_format="raw",
            pooling="fixture-one-hot", runtime_config={"test_only": True, "fixture_id": self.version},
        )
        self.fingerprint_sha256 = self.identity.fingerprint
        self.max_document_batch = 4

    async def readiness(self):
        return EmbeddingWorkerReadiness(
            True, self.version, self.fingerprint_sha256, 1024, "ready", self.identity.canonical()
        )

    async def embed_query(self, text, *, timeout_seconds=30):
        return VECTOR

    async def embed_documents(self, texts, *, timeout_seconds=30):
        return [VECTOR for _ in texts]


class UnavailableEmbeddingWorker(IntegrationEmbeddingProvider):
    async def readiness(self):
        return EmbeddingWorkerReadiness(False, None, None, None, "worker_unavailable")


def operator_engine(integration_settings):
    env_path = Path(os.environ.get("SHANAYA_TEST_ENV_FILE", Path(__file__).resolve().parents[2] / ".env.test")).resolve()
    password = dotenv_values(env_path).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    if not password or password == "REPLACE_ME":
        pytest.fail("The isolated knowledge operator credential is missing")
    return create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=password,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)


async def test_hybrid_retrieval_publication_rights_dedup_and_depublication(live_resources, integration_settings):
    engine = operator_engine(integration_settings)
    provider = IntegrationEmbeddingProvider()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    source_id = document_id = revision_id = None
    try:
        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET ROLE shanaya_knowledge_owner"))
                await register_embedding_version(operator, provider.version, provider.identity)
                await activate_embedding_version(operator, provider.version)
                source = await register_source(operator, SourceRegistration(
                    title="Synthetic approved relationship guide",
                    author_or_publisher="Shanaya Test Editorial",
                    provenance_uri="internal://synthetic/task006/guide-v1",
                    license_identifier="internal-owned-test-fixture",
                    license_evidence_uri="internal://synthetic/task006/rights-record",
                ))
                source_id = source.id
                for permission, decision in (
                    ("commercial_use", "approved"),
                    ("embedding", "approved"),
                    ("retrieval", "approved"),
                    ("translation_derivative", "not_applicable"),
                ):
                    await review_source_permission(
                        operator, source.id, permission_code=permission, decision=decision,
                        evidence_uri=f"internal://synthetic/task006/rights/{permission}",
                        reviewer_key="test-reviewer", note_code="synthetic-fixture",
                    )
                assert source.rights_status == "approved"
                manifest = DocumentRegistration(
                    external_key="synthetic-consent-guide",
                    title="Consent and clear communication",
                    language=KnowledgeLanguage.ENGLISH,
                    category=KnowledgeCategory.CONSENT_RELATIONSHIP_EDUCATION,
                    content_type=KnowledgeContentType.FACTUAL_REFERENCE,
                )
                job = await ingest_plaintext(
                    operator, source.id, manifest,
                    "Consent is a freely given, informed choice. Respectful communication checks boundaries and accepts a no without pressure.",
                )
                assert job.status == "queued"
                assert job.safe_error_code is None
                revision = await operator.get(KnowledgeDocumentRevision, job.revision_id)
                document = await operator.get(KnowledgeDocument, job.document_id)
                document_id = document.id
                revision_id = revision.id
                assert document.status == "draft"
                assert document.active_revision_id is None
                duplicate = await ingest_plaintext(
                    operator, source.id, manifest,
                    "Consent is a freely given, informed choice. Respectful communication checks boundaries and accepts a no without pressure.",
                )
                assert duplicate.id == job.id
        assert await run_one_embedding_job(sessions, provider, worker_id="integration-worker") is True

        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                revision = await operator.get(KnowledgeDocumentRevision, revision_id)
                document = await operator.get(KnowledgeDocument, document_id)
                job_row = await operator.scalar(select(KnowledgeIngestionJob).where(
                    KnowledgeIngestionJob.revision_id == revision_id
                ))
                assert job_row.status == "completed"
                with pytest.raises(KnowledgeOperationError, match="editorial_approval_required"):
                    await publish_document(operator, document.id, revision.id,
                                           reviewer_key="test-reviewer", note_code="must-review-first")
                await approve_document_revision(
                    operator, document.id, revision.id,
                    reviewer_key="test-editor", note_code="synthetic-reviewed",
                )
                await publish_document(
                    operator, document.id, revision.id,
                    reviewer_key="test-publisher", note_code="synthetic-published",
                )
                next_provider = IntegrationEmbeddingProvider()
                next_provider.version = f"integration-test-next-{uuid4().hex}"
                next_provider.identity = next_provider.identity.__class__(
                    **{**next_provider.identity.__dict__, "query_format": "synthetic-instruct-v2"}
                )
                next_provider.fingerprint_sha256 = next_provider.identity.fingerprint
                await register_embedding_version(operator, next_provider.version, next_provider.identity)
                with pytest.raises(KnowledgeOperationError, match="embedding_backfill_incomplete"):
                    await activate_embedding_version(operator, next_provider.version)
                backfill = await queue_reembedding(operator, revision.id, next_provider.version)
                backfill_job_id = backfill.id
                replacement_manifest = DocumentRegistration(
                    external_key="synthetic-consent-guide", title="Updated consent guide",
                    language=KnowledgeLanguage.ENGLISH,
                    category=KnowledgeCategory.CONSENT_RELATIONSHIP_EDUCATION,
                    content_type=KnowledgeContentType.FACTUAL_REFERENCE,
                )
                replacement = await ingest_plaintext(
                    operator, source_id, replacement_manifest,
                    "An updated synthetic explanation of informed consent and respectful boundaries.",
                )
                replacement_job_id = replacement.id
                replacement_revision_id = replacement.revision_id
                assert document.active_revision_id == revision.id
                assert document.status == "published"
                assert document.title == "Consent and clear communication"

        first_claim = await claim_embedding_job(sessions, worker_id="stale-worker", lease_seconds=10)
        assert first_claim is not None and first_claim.job_id == backfill_job_id
        assert await claim_embedding_job(
            sessions, worker_id="competing-worker", lease_seconds=10
        ) is None
        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await operator.execute(update(KnowledgeIngestionJob).where(
                    KnowledgeIngestionJob.id == backfill_job_id
                ).values(lease_expires_at=utcnow() - timedelta(seconds=1)))
        replacement_claim = await claim_embedding_job(
            sessions, worker_id="replacement-worker", lease_seconds=10
        )
        assert replacement_claim is not None and replacement_claim.job_id == backfill_job_id
        assert replacement_claim.lease_token != first_claim.lease_token
        assert await _renew_claim(sessions, first_claim, 10) is False
        assert await _renew_claim(sessions, replacement_claim, 10) is True
        # Let the normal worker loop claim and finish the job after the test
        # has proven that the stale fencing token is rejected.
        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await operator.execute(update(KnowledgeIngestionJob).where(
                    KnowledgeIngestionJob.id == backfill_job_id
                ).values(status="queued", worker_id=None, lease_token=None, lease_expires_at=None))
        assert await run_one_embedding_job(sessions, next_provider, worker_id="backfill-worker") is True
        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                switched = await activate_embedding_version(operator, next_provider.version)
                assert switched.status == "active"
                restored = await activate_embedding_version(operator, provider.version)
                assert restored.status == "active"
                assert await operator.scalar(select(KnowledgeIngestionJob.status).where(
                    KnowledgeIngestionJob.id == backfill_job_id
                )) == "completed"

        # A worker outage must fail this candidate job while preserving the
        # previous publication. The queued job can then be explicitly retried.
        assert await cancel_embedding_job(sessions, replacement_job_id) == "cancelled"
        assert await run_one_embedding_job(
            sessions, UnavailableEmbeddingWorker(), worker_id="outage-worker"
        ) is False
        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                document = await operator.get(KnowledgeDocument, document_id)
                assert document.status == "published"
                assert document.active_revision_id == revision_id
                assert document.title == "Consent and clear communication"
                replacement = await ingest_plaintext(
                    operator, source_id, replacement_manifest,
                    "An updated synthetic explanation of informed consent and respectful boundaries.",
                )
                assert replacement.status == "queued"
                assert replacement.revision_id == replacement_revision_id
        assert await run_one_embedding_job(sessions, provider, worker_id="integration-worker") is True
        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                document = await operator.get(KnowledgeDocument, document_id)
                replacement_revision = await operator.get(KnowledgeDocumentRevision, replacement_revision_id)
                assert replacement_revision.title == "Updated consent guide"
                await approve_document_revision(
                    operator, document.id, replacement_revision.id,
                    reviewer_key="test-editor", note_code="replacement-reviewed",
                )
                await publish_document(
                    operator, document.id, replacement_revision.id,
                    reviewer_key="test-publisher", note_code="replacement-published",
                )
                assert document.active_revision_id == replacement_revision.id
                assert document.title == "Updated consent guide"

        settings = integration_settings.model_copy(update={
            "knowledge_rag_enabled": True,
            "knowledge_embedding_version": provider.version,
            "knowledge_min_similarity": 0.45,
            "knowledge_min_hybrid_score": 0.015,
        })
        result = await retrieve(live_resources, settings, provider, "consent")
        assert result.reason == "results"
        assert len(result.passages) == 1
        assert result.passages[0].source_title == "Synthetic approved relationship guide"
        assert result.passages[0].vector_similarity == pytest.approx(1.0)
        assert result.passages[0].lexical_score is not None
        assert result.passages[0].hybrid_score > 0.03
        passage = result.passages[0]
        saved_snapshot = {
            "policy_version": "hybrid-rrf-v1",
            "embedding_version": provider.version,
            "embedding_fingerprint": provider.fingerprint_sha256,
            "selected": [{
                "chunk_id": str(passage.chunk_id),
                "revision_id": str(passage.revision_id),
                "chunk_sha256": passage.chunk_sha256,
                "source_id": str(passage.source_id),
                "hybrid_score": passage.hybrid_score,
            }],
        }
        replay = await retrieve_snapshot(live_resources, saved_snapshot)
        assert replay.reason == "snapshot_replayed"
        assert replay.passages[0].chunk_id == passage.chunk_id
        timing_samples = [result.elapsed_seconds]
        for _ in range(20):
            timing_samples.append((await retrieve(live_resources, settings, provider, "consent")).elapsed_seconds)
        timing_samples.sort()
        p50_ms = timing_samples[len(timing_samples) // 2] * 1000
        p95_ms = timing_samples[max(0, int(len(timing_samples) * 0.95) - 1)] * 1000
        assert p95_ms < 100
        if os.environ.get("SHANAYA_REPORT_KNOWLEDGE_TIMING") == "1":
            print(json.dumps({"fixture": "single synthetic published chunk", "embedding": "mock", "n": len(timing_samples),
                              "retrieval_p50_ms": round(p50_ms, 3), "retrieval_p95_ms": round(p95_ms, 3)}))

        # App credentials see only the eligible view, not underlying drafts or
        # source records. The failure is checked in a separate rolled-back unit.
        async with live_resources.sessions() as app_session:
            with pytest.raises(DBAPIError):
                await app_session.execute(text("SELECT count(*) FROM knowledge_documents"))
            await app_session.rollback()
            assert await app_session.scalar(text("SELECT count(*) FROM knowledge_published_chunks")) == 1

        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await depublication(operator, document_id, reviewer_key="test-reviewer", note_code="synthetic-depublish")
        assert (await retrieve(live_resources, settings, provider, "consent")).passages == ()
        assert (await retrieve_snapshot(live_resources, saved_snapshot)).reason == "snapshot_invalidated"

        async with sessions() as operator:
            async with operator.begin():
                await operator.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await remove_document(operator, document_id, reviewer_key="test-reviewer", note_code="synthetic-remove")
                remaining = await operator.scalar(select(KnowledgeDocumentRevision.id).where(
                    KnowledgeDocumentRevision.document_id == document_id
                ))
                assert remaining is None
                assert await operator.scalar(select(KnowledgeReviewEvent.id).where(
                    KnowledgeReviewEvent.event_type == "removed",
                    KnowledgeReviewEvent.document_id == document_id,
                    KnowledgeReviewEvent.note_code == "synthetic-remove",
                )) is not None
    finally:
        await engine.dispose()


async def test_proposed_source_cannot_ingest_or_publish_text(integration_settings):
    engine = operator_engine(integration_settings)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as operator:
            async with operator.begin():
                await operator.execute(text("SET ROLE shanaya_knowledge_owner"))
                source = await register_source(operator, SourceRegistration(
                    title="Unapproved proposed source",
                    author_or_publisher="External Publisher",
                    provenance_uri="https://example.invalid/proposed",
                    license_identifier=None,
                    license_evidence_uri=None,
                ))
                with pytest.raises(KnowledgeOperationError, match="source_rights_not_approved"):
                    await ingest_plaintext(
                        operator, source.id,
                        DocumentRegistration(
                            external_key="blocked", title="Not stored",
                            language=KnowledgeLanguage.ENGLISH,
                            category=KnowledgeCategory.EVERYDAY_INTERESTS,
                            content_type=KnowledgeContentType.FACTUAL_REFERENCE,
                        ),
                        "Synthetic text must not enter the corpus before rights approval.",
                    )
    finally:
        await engine.dispose()


async def test_source_rights_are_granular_default_deny_and_revocable(integration_settings):
    engine = operator_engine(integration_settings)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as operator:
            async with operator.begin():
                await operator.execute(text("SET ROLE shanaya_knowledge_owner"))
                source = await register_source(operator, SourceRegistration(
                    title="Synthetic permission fixture", author_or_publisher="Shanaya Test Editorial",
                    provenance_uri="internal://synthetic/permissions",
                    license_identifier="internal-owned-test-fixture",
                    license_evidence_uri="internal://synthetic/permissions/license",
                ))
                assert source.rights_status == "proposed"
                with pytest.raises(KnowledgeOperationError, match="source_rights_not_approved"):
                    await ingest_plaintext(
                        operator, source.id,
                        DocumentRegistration(
                            external_key="blocked", title="Blocked",
                            language=KnowledgeLanguage.ENGLISH,
                            category=KnowledgeCategory.EVERYDAY_INTERESTS,
                            content_type=KnowledgeContentType.FACTUAL_REFERENCE,
                        ), "Synthetic content remains blocked until every right is reviewed.",
                    )
                for permission, decision in (
                    ("commercial_use", "approved"),
                    ("embedding", "approved"),
                    ("retrieval", "approved"),
                    ("translation_derivative", "not_applicable"),
                ):
                    await review_source_permission(
                        operator, source.id, permission_code=permission, decision=decision,
                        evidence_uri=f"internal://synthetic/permissions/{permission}",
                        reviewer_key="synthetic-owner", note_code="test-only",
                    )
                assert source.rights_status == "approved"
                await review_source_permission(
                    operator, source.id, permission_code="retrieval", decision="rejected",
                    evidence_uri="internal://synthetic/permissions/revoked-retrieval",
                    reviewer_key="synthetic-owner", note_code="revoked-test-only",
                )
                assert source.rights_status == "rejected"
                with pytest.raises(KnowledgeOperationError, match="source_rights_not_approved"):
                    await ingest_plaintext(
                        operator, source.id,
                        DocumentRegistration(
                            external_key="blocked-after-revoke", title="Blocked after revocation",
                            language=KnowledgeLanguage.ENGLISH,
                            category=KnowledgeCategory.EVERYDAY_INTERESTS,
                            content_type=KnowledgeContentType.FACTUAL_REFERENCE,
                        ), "Revoked source must be excluded.",
                    )
    finally:
        await engine.dispose()


async def test_review_events_are_append_only(integration_settings):
    engine = operator_engine(integration_settings)
    event_id = uuid4()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as operator:
            async with operator.begin():
                await operator.execute(text("SET ROLE shanaya_knowledge_owner"))
                operator.add(KnowledgeReviewEvent(
                    id=event_id, event_type="rights_approved", reviewer_key="test-reviewer",
                    note_code="synthetic-append-only", created_at=utcnow(),
                ))
            with pytest.raises(DBAPIError):
                async with operator.begin_nested():
                    await operator.execute(update(KnowledgeReviewEvent).where(
                        KnowledgeReviewEvent.id == event_id
                    ).values(note_code="tampered"))
            with pytest.raises(DBAPIError):
                async with operator.begin_nested():
                    await operator.execute(delete(KnowledgeReviewEvent).where(
                        KnowledgeReviewEvent.id == event_id
                    ))
            assert await operator.scalar(select(KnowledgeReviewEvent.id).where(
                KnowledgeReviewEvent.id == event_id,
                KnowledgeReviewEvent.note_code == "synthetic-append-only",
            )) == event_id
    finally:
        await engine.dispose()
