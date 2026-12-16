"""Operator-only source, revision, review, publication, and removal operations."""

import hashlib
import logging
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.knowledge.chunking import CHUNKER_VERSION, chunk_text, normalize_source_text, sha256_text
from shanaya_api.knowledge.embeddings import EmbeddingIdentity
from shanaya_api.knowledge.models import (
    EmbeddingModelVersion,
    KnowledgeChunk,
    KnowledgeChunkEmbedding,
    KnowledgeDocument,
    KnowledgeDocumentRevision,
    KnowledgeIngestionJob,
    KnowledgeReviewEvent,
    KnowledgeSource,
    KnowledgeSourcePermissionReview,
    utcnow,
)
from shanaya_api.knowledge.schemas import DocumentRegistration, SourceRegistration

logger = logging.getLogger("shanaya_api.knowledge")


class KnowledgeOperationError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _reviewer(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 120 or any(ord(ch) < 32 for ch in value):
        raise KnowledgeOperationError("invalid_reviewer_key")
    return value


async def register_source(session: AsyncSession, payload: SourceRegistration) -> KnowledgeSource:
    source = KnowledgeSource(
        title=payload.title,
        author_or_publisher=payload.author_or_publisher,
        provenance_uri=payload.provenance_uri,
        original_edition=payload.original_edition,
        translator=payload.translator,
        # Registration captures provenance only. Permission decisions are
        # separate, append-only reviews and can never be supplied by a manifest.
        translation_rights_status="unknown",
        translation_rights_evidence_uri=None,
        license_identifier=payload.license_identifier,
        license_evidence_uri=payload.license_evidence_uri,
        rights_status="proposed",
    )
    session.add(source)
    await session.flush()
    return source


async def review_source_permission(
    session: AsyncSession,
    source_id: UUID,
    *,
    permission_code: str,
    decision: str,
    evidence_uri: str,
    reviewer_key: str,
    note_code: str,
) -> KnowledgeSource:
    permissions = {"commercial_use", "embedding", "retrieval", "translation_derivative"}
    decisions = {"approved", "rejected", "not_applicable"}
    if permission_code not in permissions or decision not in decisions:
        raise KnowledgeOperationError("invalid_permission_decision")
    if decision == "not_applicable" and permission_code != "translation_derivative":
        raise KnowledgeOperationError("permission_cannot_be_not_applicable")
    if not evidence_uri or not evidence_uri.startswith(("https://", "http://", "internal://")):
        raise KnowledgeOperationError("permission_evidence_required")
    source = await session.scalar(select(KnowledgeSource).where(KnowledgeSource.id == source_id).with_for_update())
    if source is None:
        raise KnowledgeOperationError("source_not_found")
    reviewed_at = utcnow()
    session.add(KnowledgeSourcePermissionReview(
        source_id=source.id,
        permission_code=permission_code,
        decision=decision,
        evidence_uri=evidence_uri,
        reviewer_key=_reviewer(reviewer_key),
        note_code=note_code,
        reviewed_at=reviewed_at,
    ))
    latest = (await session.scalars(
        select(KnowledgeSourcePermissionReview)
        .where(KnowledgeSourcePermissionReview.source_id == source.id)
        .order_by(KnowledgeSourcePermissionReview.reviewed_at, KnowledgeSourcePermissionReview.id)
    )).all()
    states = {}
    for row in latest:
        states[row.permission_code] = row.decision
    states[permission_code] = decision
    source.commercial_reuse_allowed = states.get("commercial_use") == "approved"
    source.embedding_allowed = states.get("embedding") == "approved"
    source.retrieval_allowed = states.get("retrieval") == "approved"
    source.translation_rights_status = states.get("translation_derivative", "unknown")
    source.translation_rights_evidence_uri = evidence_uri if permission_code == "translation_derivative" else source.translation_rights_evidence_uri
    required = {"commercial_use": "approved", "embedding": "approved", "retrieval": "approved"}
    complete = all(states.get(key) == value for key, value in required.items()) and states.get("translation_derivative") in {"approved", "not_applicable"}
    if complete and source.license_identifier and source.license_evidence_uri:
        source.rights_status = "approved"
        source.rights_reviewed_at = reviewed_at
    elif "rejected" in states.values():
        source.rights_status = "rejected"
        source.rights_reviewed_at = reviewed_at
    else:
        source.rights_status = "proposed"
        source.rights_reviewed_at = None
    source.updated_at = reviewed_at
    await session.flush()
    return source


async def _source_can_be_used(session: AsyncSession, source: KnowledgeSource | None) -> bool:
    if not (source and source.rights_status == "approved" and source.license_identifier and source.license_evidence_uri and source.rights_reviewed_at):
        return False
    reviews = (await session.scalars(
        select(KnowledgeSourcePermissionReview)
        .where(KnowledgeSourcePermissionReview.source_id == source.id)
        .order_by(KnowledgeSourcePermissionReview.reviewed_at, KnowledgeSourcePermissionReview.id)
    )).all()
    states = {}
    for review in reviews:
        states[review.permission_code] = review.decision
    return (
        states.get("commercial_use") == "approved"
        and states.get("embedding") == "approved"
        and states.get("retrieval") == "approved"
        and states.get("translation_derivative") in {"approved", "not_applicable"}
        and bool(
        source
        and source.commercial_reuse_allowed
        and source.embedding_allowed
        and source.retrieval_allowed
        )
    )


async def register_embedding_version(
    session: AsyncSession, version: str, identity: EmbeddingIdentity
) -> EmbeddingModelVersion:
    if not version or len(version) > 100:
        raise KnowledgeOperationError("invalid_embedding_version")
    canonical = identity.canonical()
    if not canonical["artifact_hashes"] and identity.provider != "test-only":
        raise KnowledgeOperationError("embedding_artifact_hash_required")
    fingerprint = identity.fingerprint
    existing = await session.scalar(select(EmbeddingModelVersion).where(
        EmbeddingModelVersion.fingerprint_sha256 == fingerprint
    ).with_for_update())
    if existing is not None:
        if existing.version != version:
            raise KnowledgeOperationError("embedding_identity_already_registered")
        return existing
    if await session.scalar(select(EmbeddingModelVersion.id).where(EmbeddingModelVersion.version == version)):
        raise KnowledgeOperationError("embedding_version_name_conflict")
    model = EmbeddingModelVersion(
        version=version,
        provider=identity.provider,
        model_name=identity.model_name,
        model_revision=identity.model_revision,
        artifact_sha256=next(iter(canonical["artifact_hashes"].values()), None),
        artifact_hashes=canonical["artifact_hashes"],
        tokenizer_version=identity.tokenizer_version,
        library_versions=canonical["library_versions"],
        query_format=identity.query_format,
        document_format=identity.document_format,
        pooling=identity.pooling,
        dimensions=identity.dimensions,
        normalization=identity.normalization,
        similarity_metric=identity.similarity_metric,
        runtime_config=canonical["runtime_config"],
        preprocessing_fingerprint=identity.preprocessing_fingerprint,
        fingerprint_sha256=fingerprint,
        status="candidate",
    )
    session.add(model)
    await session.flush()
    return model


async def activate_embedding_version(session: AsyncSession, version: str) -> EmbeddingModelVersion:
    target = await session.scalar(select(EmbeddingModelVersion).where(
        EmbeddingModelVersion.version == version
    ).with_for_update())
    if target is None or target.status in {"retired", "test_only"}:
        raise KnowledgeOperationError("embedding_version_not_activatable")
    counts = (await session.execute(text("""
        SELECT count(c.id) AS eligible_chunks, count(em.chunk_id) AS embedded_chunks
        FROM knowledge_chunks c
        JOIN knowledge_document_revisions r ON r.id=c.revision_id
        JOIN knowledge_documents d ON d.id=r.document_id AND d.active_revision_id=r.id
        JOIN knowledge_sources s ON s.id=d.source_id
        LEFT JOIN knowledge_chunk_embeddings em
          ON em.chunk_id=c.id AND em.embedding_version_id=:embedding_version_id
        WHERE d.status='published' AND s.rights_status='approved'
          AND s.commercial_reuse_allowed AND s.embedding_allowed AND s.retrieval_allowed
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='commercial_use'
               ORDER BY p.reviewed_at DESC,p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='embedding'
               ORDER BY p.reviewed_at DESC,p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='retrieval'
               ORDER BY p.reviewed_at DESC,p.id DESC LIMIT 1)='approved'
          AND (SELECT p.decision FROM knowledge_source_permission_reviews p
               WHERE p.source_id=s.id AND p.permission_code='translation_derivative'
               ORDER BY p.reviewed_at DESC,p.id DESC LIMIT 1) IN ('approved','not_applicable')
    """), {"embedding_version_id": target.id})).one()
    if counts.embedded_chunks < counts.eligible_chunks:
        raise KnowledgeOperationError("embedding_backfill_incomplete")
    active = (await session.scalars(select(EmbeddingModelVersion).where(
        EmbeddingModelVersion.status == "active"
    ).with_for_update())).all()
    for previous in active:
        if previous.id != target.id:
            previous.status = "candidate"
    if any(previous.id != target.id for previous in active):
        await session.flush()
    target.status = "active"
    await session.flush()
    return target


async def retire_embedding_version(session: AsyncSession, version: str) -> None:
    model = await session.scalar(select(EmbeddingModelVersion).where(
        EmbeddingModelVersion.version == version
    ).with_for_update())
    if model is None:
        raise KnowledgeOperationError("embedding_version_not_found")
    if model.status == "active":
        raise KnowledgeOperationError("active_embedding_version_cannot_be_retired")
    in_flight = await session.scalar(select(KnowledgeIngestionJob.id).where(
        KnowledgeIngestionJob.embedding_version_id == model.id,
        KnowledgeIngestionJob.status.in_(("queued", "running")),
    ).limit(1))
    if in_flight:
        raise KnowledgeOperationError("embedding_version_has_in_flight_jobs")
    model.status = "retired"
    await session.flush()


async def queue_reembedding(
    session: AsyncSession, revision_id: UUID, version: str
) -> KnowledgeIngestionJob:
    revision = await session.scalar(select(KnowledgeDocumentRevision).where(
        KnowledgeDocumentRevision.id == revision_id
    ).with_for_update())
    if revision is None:
        raise KnowledgeOperationError("revision_not_found")
    document = await session.get(KnowledgeDocument, revision.document_id)
    if document is None or document.status == "removed":
        raise KnowledgeOperationError("document_not_reembeddable")
    model = await session.scalar(select(EmbeddingModelVersion).where(
        EmbeddingModelVersion.version == version
    ).with_for_update())
    if model is None or model.status in {"retired", "test_only"}:
        raise KnowledgeOperationError("embedding_version_unavailable")
    if not await _source_can_be_used(session, await session.get(KnowledgeSource, document.source_id)):
        raise KnowledgeOperationError("source_rights_not_approved")
    idempotency_key = hashlib.sha256(
        f"reembed:{revision.id}:{revision.content_sha256}:{model.fingerprint_sha256}".encode()
    ).hexdigest()
    job = await session.scalar(select(KnowledgeIngestionJob).where(
        KnowledgeIngestionJob.idempotency_key == idempotency_key
    ).with_for_update())
    if job is not None and job.status == "completed":
        return job
    if job is not None:
        if job.attempts >= 5:
            raise KnowledgeOperationError("ingestion_retry_limit")
        job.status = "queued"
        job.safe_error_code = None
        job.worker_id = None
        job.lease_token = None
        job.lease_expires_at = None
        job.cancel_requested_at = None
        job.updated_at = utcnow()
        return job
    job = KnowledgeIngestionJob(
        idempotency_key=idempotency_key,
        document_id=document.id,
        revision_id=revision.id,
        embedding_version_id=model.id,
        stage="embedding",
        status="queued",
        attempts=0,
    )
    session.add(job)
    await session.flush()
    return job


async def ingest_plaintext(
    session: AsyncSession,
    source_id: UUID,
    manifest: DocumentRegistration,
    body_text: str,
) -> KnowledgeIngestionJob:
    source = await session.scalar(select(KnowledgeSource).where(KnowledgeSource.id == source_id).with_for_update())
    if not await _source_can_be_used(session, source):
        raise KnowledgeOperationError("source_rights_not_approved")

    clean = normalize_source_text(body_text)
    checksum = sha256_text(clean)
    metadata_key = ":".join((manifest.title, manifest.language.value, manifest.category.value, manifest.content_type.value))
    model = await session.scalar(select(EmbeddingModelVersion).where(
        EmbeddingModelVersion.status == "active"
    ))
    if model is None:
        raise KnowledgeOperationError("active_embedding_version_unavailable")
    idempotency_key = hashlib.sha256(
        f"{source_id}:{manifest.external_key}:{checksum}:{CHUNKER_VERSION}:{metadata_key}:{model.fingerprint_sha256}".encode()
    ).hexdigest()
    existing_job = await session.scalar(
        select(KnowledgeIngestionJob).where(KnowledgeIngestionJob.idempotency_key == idempotency_key)
    )
    if existing_job is not None and existing_job.status == "completed":
        return existing_job

    document = await session.scalar(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.source_id == source_id, KnowledgeDocument.external_key == manifest.external_key)
        .with_for_update()
    )
    if document is None:
        document = KnowledgeDocument(
            source_id=source_id,
            external_key=manifest.external_key,
            title=manifest.title,
            language=manifest.language.value,
            category=manifest.category.value,
            content_type=manifest.content_type.value,
            status="draft",
        )
        session.add(document)
        await session.flush()
    else:
        if document.status == "removed":
            raise KnowledgeOperationError("removed_document_cannot_be_reused")
        # Keep the active publication and its metadata intact while the
        # candidate revision is prepared and reviewed.

    same_revision = await session.scalar(
        select(KnowledgeDocumentRevision).where(
            KnowledgeDocumentRevision.document_id == document.id,
            KnowledgeDocumentRevision.content_sha256 == checksum,
            KnowledgeDocumentRevision.title == manifest.title,
            KnowledgeDocumentRevision.language == manifest.language.value,
            KnowledgeDocumentRevision.category == manifest.category.value,
            KnowledgeDocumentRevision.content_type == manifest.content_type.value,
        )
    )
    if existing_job is not None:
        if existing_job.attempts >= 5:
            raise KnowledgeOperationError("ingestion_retry_limit")
        job = existing_job
        job.status = "queued"
        job.safe_error_code = None
        job.worker_id = None
        job.lease_token = None
        job.lease_expires_at = None
        job.updated_at = utcnow()
    else:
        job = KnowledgeIngestionJob(
            idempotency_key=idempotency_key,
            document_id=document.id,
            revision_id=same_revision.id if same_revision else None,
            stage="embedding",
            status="queued",
            attempts=0,
            embedding_version_id=model.id,
        )
        session.add(job)
    if same_revision is None:
        current_number = await session.scalar(
            select(func.max(KnowledgeDocumentRevision.revision_number)).where(
                KnowledgeDocumentRevision.document_id == document.id
            )
        ) or 0
        revision = KnowledgeDocumentRevision(
            document_id=document.id,
            revision_number=current_number + 1,
            content_sha256=checksum,
            body_text=clean,
            title=manifest.title,
            language=manifest.language.value,
            category=manifest.category.value,
            content_type=manifest.content_type.value,
            extractor_version="plain-text-v1",
            chunker_version=CHUNKER_VERSION,
        )
        session.add(revision)
        await session.flush()
        job.revision_id = revision.id
        session.add_all([
            KnowledgeChunk(
                revision_id=revision.id,
                ordinal=index,
                content=chunk,
                content_sha256=sha256_text(chunk),
            )
            for index, chunk in enumerate(chunk_text(clean))
        ])
        await session.flush()
    else:
        revision = same_revision

    await session.flush()
    return job


async def approve_document_revision(
    session: AsyncSession,
    document_id: UUID,
    revision_id: UUID,
    *,
    reviewer_key: str,
    note_code: str,
) -> None:
    revision = await session.scalar(select(KnowledgeDocumentRevision).where(
        KnowledgeDocumentRevision.id == revision_id,
        KnowledgeDocumentRevision.document_id == document_id,
    ))
    if revision is None:
        raise KnowledgeOperationError("revision_not_found")
    session.add(KnowledgeReviewEvent(
        document_id=document_id, revision_id=revision_id,
        event_type="editorial_approved", reviewer_key=_reviewer(reviewer_key), note_code=note_code,
    ))
    await session.flush()


async def publish_document(
    session: AsyncSession,
    document_id: UUID,
    revision_id: UUID,
    *,
    reviewer_key: str,
    note_code: str,
) -> None:
    document = await session.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id).with_for_update())
    if document is None or document.status == "removed":
        raise KnowledgeOperationError("document_not_publishable")
    source = await session.get(KnowledgeSource, document.source_id)
    if not await _source_can_be_used(session, source):
        raise KnowledgeOperationError("source_rights_not_approved")
    revision = await session.scalar(select(KnowledgeDocumentRevision).where(
        KnowledgeDocumentRevision.id == revision_id,
        KnowledgeDocumentRevision.document_id == document_id,
    ))
    if revision is None:
        raise KnowledgeOperationError("revision_not_found")
    editorial = await session.scalar(select(KnowledgeReviewEvent.id).where(
        KnowledgeReviewEvent.document_id == document_id,
        KnowledgeReviewEvent.revision_id == revision_id,
        KnowledgeReviewEvent.event_type == "editorial_approved",
    ))
    if editorial is None:
        raise KnowledgeOperationError("editorial_approval_required")
    embedding_count = await session.scalar(
        select(func.count(KnowledgeChunkEmbedding.chunk_id))
        .join(KnowledgeChunk, KnowledgeChunk.id == KnowledgeChunkEmbedding.chunk_id)
        .join(EmbeddingModelVersion, EmbeddingModelVersion.id == KnowledgeChunkEmbedding.embedding_version_id)
        .where(KnowledgeChunk.revision_id == revision_id, EmbeddingModelVersion.status == "active")
    )
    chunks = await session.scalar(select(func.count(KnowledgeChunk.id)).where(KnowledgeChunk.revision_id == revision_id))
    if not chunks or embedding_count != chunks:
        raise KnowledgeOperationError("active_embeddings_required")
    document.active_revision_id = revision_id
    document.title = revision.title
    document.language = revision.language
    document.category = revision.category
    document.content_type = revision.content_type
    document.status = "published"
    document.updated_at = utcnow()
    session.add(KnowledgeReviewEvent(
        document_id=document_id, revision_id=revision_id,
        event_type="published", reviewer_key=_reviewer(reviewer_key), note_code=note_code,
    ))
    await session.flush()


async def depublication(
    session: AsyncSession,
    document_id: UUID,
    *,
    reviewer_key: str,
    note_code: str,
) -> None:
    document = await session.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id).with_for_update())
    if document is None or document.status == "removed":
        raise KnowledgeOperationError("document_not_found")
    document.status = "depublished"
    document.updated_at = utcnow()
    session.add(KnowledgeReviewEvent(
        document_id=document.id, revision_id=document.active_revision_id,
        event_type="depublished", reviewer_key=_reviewer(reviewer_key), note_code=note_code,
    ))
    await session.flush()


async def remove_document(
    session: AsyncSession,
    document_id: UUID,
    *,
    reviewer_key: str,
    note_code: str,
) -> None:
    document = await session.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id).with_for_update())
    if document is None:
        raise KnowledgeOperationError("document_not_found")
    if document.status != "removed":
        revision_id = document.active_revision_id
        document.status = "removed"
        document.active_revision_id = None
        document.updated_at = utcnow()
        session.add(KnowledgeReviewEvent(
            document_id=document.id, revision_id=revision_id,
            event_type="removed", reviewer_key=_reviewer(reviewer_key), note_code=note_code,
        ))
        await session.flush()
    revisions = (await session.scalars(select(KnowledgeDocumentRevision).where(
        KnowledgeDocumentRevision.document_id == document_id
    ))).all()
    for revision in revisions:
        await session.delete(revision)
    await session.flush()
