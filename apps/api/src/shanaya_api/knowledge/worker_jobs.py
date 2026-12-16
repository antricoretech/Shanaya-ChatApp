"""Fenced embedding-job lifecycle, independent of the API request workers."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import hashlib
import logging
import resource
import sys
from uuid import UUID, uuid4

from sqlalchemy import or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from shanaya_api.knowledge.embeddings import EmbeddingVector, EmbeddingWorker
from shanaya_api.knowledge.models import (
    EmbeddingModelVersion,
    KnowledgeChunk,
    KnowledgeChunkEmbedding,
    KnowledgeDocument,
    KnowledgeDocumentRevision,
    KnowledgeIngestionJob,
    KnowledgeSource,
    utcnow,
)
from shanaya_api.knowledge.operations import KnowledgeOperationError, _source_can_be_used

logger = logging.getLogger("shanaya_api.knowledge.worker")
EMBEDDING_WORKER_ADMISSION_LOCK = 5005002


def _peak_rss_mib() -> float:
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes; Linux and the supported container images report KiB.
    return round(value / (1024 * 1024 if sys.platform == "darwin" else 1024), 2)


@dataclass(frozen=True)
class EmbeddingJobClaim:
    job_id: UUID
    lease_token: UUID
    worker_id: str
    version: str
    fingerprint_sha256: str
    revision_id: UUID
    chunks: tuple[tuple[UUID, str], ...]


async def claim_embedding_job(
    sessions: async_sessionmaker[AsyncSession],
    *,
    worker_id: str,
    lease_seconds: int = 120,
) -> EmbeddingJobClaim | None:
    if not worker_id or len(worker_id) > 120 or not 10 <= lease_seconds <= 3600:
        raise ValueError("invalid_embedding_worker_claim")
    async with sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        # Serialize the short admission transaction, then let the durable
        # running lease enforce one inference operation across all processes.
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": EMBEDDING_WORKER_ADMISSION_LOCK},
        )
        now = utcnow()
        await db.execute(update(KnowledgeIngestionJob).where(
            KnowledgeIngestionJob.stage == "embedding",
            KnowledgeIngestionJob.cancel_requested_at.is_not(None),
            or_(
                KnowledgeIngestionJob.status == "queued",
                (KnowledgeIngestionJob.status == "running") & (KnowledgeIngestionJob.lease_expires_at <= now),
            ),
        ).values(status="cancelled", safe_error_code=None, lease_token=None,
                 lease_expires_at=None, worker_id=None, updated_at=now))
        active_job = await db.scalar(select(KnowledgeIngestionJob.id).where(
            KnowledgeIngestionJob.stage == "embedding",
            KnowledgeIngestionJob.status == "running",
            KnowledgeIngestionJob.lease_expires_at > now,
        ).limit(1))
        if active_job is not None:
            return None
        await db.execute(update(KnowledgeIngestionJob).where(
            KnowledgeIngestionJob.stage == "embedding",
            KnowledgeIngestionJob.attempts >= 5,
            or_(
                KnowledgeIngestionJob.status == "queued",
                (KnowledgeIngestionJob.status == "running") & (KnowledgeIngestionJob.lease_expires_at <= now),
            ),
        ).values(status="failed", safe_error_code="embedding_retry_limit", lease_token=None,
                 lease_expires_at=None, worker_id=None, updated_at=now))
        job = await db.scalar(
            select(KnowledgeIngestionJob)
            .where(
                KnowledgeIngestionJob.stage == "embedding",
                KnowledgeIngestionJob.attempts < 5,
                or_(
                    KnowledgeIngestionJob.status == "queued",
                    (KnowledgeIngestionJob.status == "running") & (KnowledgeIngestionJob.lease_expires_at <= now),
                ),
            )
            .order_by(KnowledgeIngestionJob.created_at, KnowledgeIngestionJob.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            return None
        if job.revision_id is None or job.embedding_version_id is None:
            job.status = "failed"
            job.safe_error_code = "embedding_job_identity_missing"
            job.updated_at = now
            return None
        document = await db.get(KnowledgeDocument, job.document_id) if job.document_id else None
        revision = await db.get(KnowledgeDocumentRevision, job.revision_id)
        source = await db.get(KnowledgeSource, document.source_id) if document else None
        model = await db.get(EmbeddingModelVersion, job.embedding_version_id)
        if document is None or revision is None or revision.document_id != document.id or document.status == "removed":
            job.status = "failed"
            job.safe_error_code = "embedding_job_document_unavailable"
            job.updated_at = now
            return None
        if not await _source_can_be_used(db, source):
            job.status = "failed"
            job.safe_error_code = "source_rights_not_approved"
            job.updated_at = now
            return None
        if model is None or model.status in {"retired", "test_only"}:
            job.status = "failed"
            job.safe_error_code = "embedding_version_unavailable"
            job.updated_at = now
            return None
        chunks = (await db.execute(
            select(KnowledgeChunk.id, KnowledgeChunk.content)
            .where(KnowledgeChunk.revision_id == revision.id)
            .order_by(KnowledgeChunk.ordinal)
        )).all()
        if not chunks:
            job.status = "failed"
            job.safe_error_code = "embedding_revision_has_no_chunks"
            job.updated_at = now
            return None
        token = uuid4()
        job.status = "running"
        job.worker_id = worker_id
        job.lease_token = token
        job.lease_expires_at = now + timedelta(seconds=lease_seconds)
        job.cancel_requested_at = None
        job.safe_error_code = None
        job.attempts += 1
        job.updated_at = now
        return EmbeddingJobClaim(
            job_id=job.id,
            lease_token=token,
            worker_id=worker_id,
            version=model.version,
            fingerprint_sha256=model.fingerprint_sha256,
            revision_id=revision.id,
            chunks=tuple((row.id, row.content) for row in chunks),
        )


async def _renew_claim(sessions, claim: EmbeddingJobClaim, lease_seconds: int) -> bool:
    async with sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        row = await db.scalar(select(KnowledgeIngestionJob).where(
            KnowledgeIngestionJob.id == claim.job_id,
            KnowledgeIngestionJob.lease_token == claim.lease_token,
            KnowledgeIngestionJob.status == "running",
        ).with_for_update())
        if row is None:
            return False
        if row.cancel_requested_at is not None:
            row.status = "cancelled"
            row.worker_id = None
            row.lease_token = None
            row.lease_expires_at = None
            row.updated_at = utcnow()
            return False
        row.lease_expires_at = utcnow() + timedelta(seconds=lease_seconds)
        row.updated_at = utcnow()
        return True


async def _fail_claim(sessions, claim: EmbeddingJobClaim, code: str) -> None:
    async with sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        row = await db.scalar(select(KnowledgeIngestionJob).where(
            KnowledgeIngestionJob.id == claim.job_id,
            KnowledgeIngestionJob.lease_token == claim.lease_token,
            KnowledgeIngestionJob.status == "running",
        ).with_for_update())
        if row is not None:
            row.status = "failed"
            row.safe_error_code = code
            row.worker_id = None
            row.lease_token = None
            row.lease_expires_at = None
            row.updated_at = utcnow()


async def cancel_embedding_job(sessions, job_id: UUID) -> str:
    async with sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        row = await db.scalar(select(KnowledgeIngestionJob).where(
            KnowledgeIngestionJob.id == job_id
        ).with_for_update())
        if row is None:
            raise KnowledgeOperationError("embedding_job_not_found")
        if row.status == "queued":
            row.status = "cancelled"
            row.worker_id = None
            row.lease_token = None
            row.lease_expires_at = None
        elif row.status == "running":
            row.cancel_requested_at = utcnow()
        row.updated_at = utcnow()
        return row.status


async def retry_embedding_job(sessions, job_id: UUID) -> None:
    async with sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        row = await db.scalar(select(KnowledgeIngestionJob).where(
            KnowledgeIngestionJob.id == job_id
        ).with_for_update())
        if row is None or row.status != "failed" or row.attempts >= 5:
            raise KnowledgeOperationError("embedding_job_not_retryable")
        model = await db.get(EmbeddingModelVersion, row.embedding_version_id)
        if model is None or model.status in {"retired", "test_only"}:
            raise KnowledgeOperationError("embedding_version_unavailable")
        document = await db.get(KnowledgeDocument, row.document_id)
        source = await db.get(KnowledgeSource, document.source_id) if document else None
        if document is None or document.status == "removed" or not await _source_can_be_used(db, source):
            raise KnowledgeOperationError("embedding_job_no_longer_eligible")
        row.status = "queued"
        row.safe_error_code = None
        row.cancel_requested_at = None
        row.updated_at = utcnow()


async def run_one_embedding_job(
    sessions: async_sessionmaker[AsyncSession],
    worker: EmbeddingWorker,
    *,
    worker_id: str,
    lease_seconds: int = 120,
    batch_timeout_seconds: float = 30.0,
) -> bool:
    claim = await claim_embedding_job(sessions, worker_id=worker_id, lease_seconds=lease_seconds)
    if claim is None:
        return False
    started = asyncio.get_running_loop().time()
    try:
        readiness_started = asyncio.get_running_loop().time()
        ready = await asyncio.wait_for(worker.readiness(), timeout=min(5.0, batch_timeout_seconds))
        readiness_seconds = asyncio.get_running_loop().time() - readiness_started
        if (
            not ready.ready
            or ready.version != claim.version
            or ready.fingerprint_sha256 != claim.fingerprint_sha256
            or ready.dimensions != 1024
        ):
            await _fail_claim(sessions, claim, "embedding_worker_identity_mismatch")
            return True
        if not 1 <= worker.max_document_batch <= 4:
            await _fail_claim(sessions, claim, "embedding_worker_batch_limit_invalid")
            return True
        output: list[tuple[UUID, tuple[float, ...]]] = []
        batch_size = worker.max_document_batch
        inference_started = asyncio.get_running_loop().time()
        batch_count = 0
        for start in range(0, len(claim.chunks), batch_size):
            try:
                renewed = await _renew_claim(sessions, claim, lease_seconds)
            except Exception as exc:
                logger.warning("knowledge_embedding_lease_renewal_failed", extra={
                    "job_id": str(claim.job_id), "worker_id": claim.worker_id,
                    "error_type": type(exc).__name__,
                })
                raise
            if not renewed:
                logger.warning("knowledge_embedding_lease_ownership_lost", extra={
                    "job_id": str(claim.job_id), "worker_id": claim.worker_id,
                })
                raise asyncio.CancelledError
            batch = claim.chunks[start : start + batch_size]
            vectors = await asyncio.wait_for(
                worker.embed_documents([content for _, content in batch], timeout_seconds=batch_timeout_seconds),
                timeout=batch_timeout_seconds,
            )
            batch_count += 1
            if len(vectors) != len(batch):
                raise ValueError("embedding_batch_size_mismatch")
            output.extend(
                (chunk_id, EmbeddingVector.validate(vector).values)
                for (chunk_id, _), vector in zip(batch, vectors, strict=True)
            )
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.scalar(select(KnowledgeIngestionJob).where(
                KnowledgeIngestionJob.id == claim.job_id
            ).with_for_update())
            now = utcnow()
            if (
                row is None or row.status != "running" or row.lease_token != claim.lease_token
                or row.worker_id != claim.worker_id or row.lease_expires_at is None
                or row.lease_expires_at <= now
            ):
                raise KnowledgeOperationError("embedding_job_fence_lost")
            if row.cancel_requested_at is not None:
                row.status = "cancelled"
                row.worker_id = None
                row.lease_token = None
                row.lease_expires_at = None
                row.updated_at = now
                return True
            document = await db.get(KnowledgeDocument, row.document_id)
            source = await db.get(KnowledgeSource, document.source_id) if document else None
            model = await db.get(EmbeddingModelVersion, row.embedding_version_id)
            if document is None or document.status == "removed" or not await _source_can_be_used(db, source):
                row.status = "failed"
                row.safe_error_code = "embedding_job_no_longer_eligible"
                row.worker_id = None
                row.lease_token = None
                row.lease_expires_at = None
                row.updated_at = now
                return True
            if model is None or model.version != claim.version or model.fingerprint_sha256 != claim.fingerprint_sha256 or model.status in {"retired", "test_only"}:
                row.status = "failed"
                row.safe_error_code = "embedding_version_changed"
                row.worker_id = None
                row.lease_token = None
                row.lease_expires_at = None
                row.updated_at = now
                return True
            for chunk_id, values in output:
                await db.execute(insert(KnowledgeChunkEmbedding).values(
                    chunk_id=chunk_id,
                    embedding_version_id=model.id,
                    embedding=list(values),
                ).on_conflict_do_nothing(index_elements=["chunk_id", "embedding_version_id"]))
            row.status = "completed"
            row.stage = "editorial_review"
            row.safe_error_code = None
            row.worker_id = None
            row.lease_token = None
            row.lease_expires_at = None
            row.updated_at = now
        logger.info("knowledge_embedding_job_completed", extra={
            "job_id": str(claim.job_id), "embedding_version": claim.version,
            "chunk_count": len(output), "duration_ms": round((asyncio.get_running_loop().time() - started) * 1000, 2),
            "readiness_ms": round(readiness_seconds * 1000, 2),
            "inference_ms": round((asyncio.get_running_loop().time() - inference_started) * 1000, 2),
            "batch_count": batch_count,
            "process_peak_rss_mib": _peak_rss_mib(),
        })
        return True
    except asyncio.CancelledError:
        # Leave the durable lease for fenced recovery; a new worker can reclaim
        # it once it expires. No partial vectors are persisted before success.
        raise
    except TimeoutError:
        await _fail_claim(sessions, claim, "embedding_worker_timeout")
        logger.info("knowledge_embedding_job_failed", extra={
            "job_id": str(claim.job_id), "code": "timeout",
            "duration_ms": round((asyncio.get_running_loop().time() - started) * 1000, 2),
            "process_peak_rss_mib": _peak_rss_mib(),
        })
        return True
    except Exception:
        await _fail_claim(sessions, claim, "embedding_worker_failed")
        logger.info("knowledge_embedding_job_failed", extra={
            "job_id": str(claim.job_id), "code": "worker_error",
            "duration_ms": round((asyncio.get_running_loop().time() - started) * 1000, 2),
            "process_peak_rss_mib": _peak_rss_mib(),
        })
        return True
