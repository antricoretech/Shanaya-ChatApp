"""Local operator-only knowledge workflow. No web acquisition or admin API."""

import argparse
import asyncio
import json
import os
from pathlib import Path
from uuid import UUID

from dotenv import dotenv_values
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.engine import URL

from shanaya_api.core.settings import Environment, load_settings
from shanaya_api.knowledge.models import KnowledgeDocument, KnowledgeIngestionJob, KnowledgeSource
from shanaya_api.knowledge.operations import (
    approve_document_revision,
    activate_embedding_version,
    depublication,
    ingest_plaintext,
    publish_document,
    queue_reembedding,
    register_source,
    register_embedding_version,
    remove_document,
    retire_embedding_version,
    review_source_permission,
)
from shanaya_api.knowledge.schemas import DocumentRegistration, SourceRegistration
from shanaya_api.knowledge.embeddings import EmbeddingIdentity, HttpEmbeddingWorkerClient
from shanaya_api.knowledge.worker_jobs import cancel_embedding_job, retry_embedding_job, run_one_embedding_job

API_ROOT = Path(__file__).resolve().parents[1]


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=str(API_ROOT / ".env"))
    commands = parser.add_subparsers(dest="command", required=True)

    sources = commands.add_parser("list-sources", help="show source rights state without showing source text or evidence URIs")
    sources.add_argument("--limit", type=int, default=50, choices=range(1, 201))

    documents = commands.add_parser("list-documents", help="show editorial and publication state without document bodies")
    documents.add_argument("--source-id", type=UUID)
    documents.add_argument("--limit", type=int, default=50, choices=range(1, 201))

    jobs = commands.add_parser("list-jobs", help="show bounded ingestion job status without source text or lease tokens")
    jobs.add_argument("--status", choices=("queued", "running", "failed", "completed", "cancelled"))
    jobs.add_argument("--limit", type=int, default=50, choices=range(1, 201))

    source = commands.add_parser("register-source")
    source.add_argument("--manifest", required=True, type=Path)

    permission_review = commands.add_parser("review-source-right")
    permission_review.add_argument("--source-id", required=True, type=UUID)
    permission_review.add_argument("--permission", required=True, choices=(
        "commercial_use", "embedding", "retrieval", "translation_derivative"
    ))
    permission_review.add_argument("--decision", required=True, choices=(
        "approved", "rejected", "not_applicable"
    ))
    permission_review.add_argument("--evidence-uri", required=True)
    permission_review.add_argument("--reviewer", required=True)
    permission_review.add_argument("--note-code", required=True)

    embedding = commands.add_parser("register-embedding-version")
    embedding.add_argument("--version", required=True)
    embedding.add_argument("--manifest", required=True, type=Path)

    for name in ("activate-embedding-version", "retire-embedding-version"):
        action = commands.add_parser(name)
        action.add_argument("--version", required=True)

    reembed = commands.add_parser("reembed")
    reembed.add_argument("--revision-id", required=True, type=UUID)
    reembed.add_argument("--version", required=True)

    for name in ("cancel-job", "retry-job"):
        action = commands.add_parser(name)
        action.add_argument("--job-id", required=True, type=UUID)

    worker = commands.add_parser("embedding-worker")
    worker.add_argument("--worker-url", required=True)
    worker.add_argument("--worker-id", required=True)
    worker.add_argument("--once", action="store_true")

    ingest = commands.add_parser("ingest")
    ingest.add_argument("--source-id", required=True, type=UUID)
    ingest.add_argument("--manifest", required=True, type=Path)
    ingest.add_argument("--input", required=True, type=Path, help="operator-provided local UTF-8 text")

    for name in ("approve-document", "publish"):
        action = commands.add_parser(name)
        action.add_argument("--document-id", required=True, type=UUID)
        action.add_argument("--revision-id", required=True, type=UUID)
        action.add_argument("--reviewer", required=True)
        action.add_argument("--note-code", required=True)

    for name in ("depublish", "remove"):
        action = commands.add_parser(name)
        action.add_argument("--document-id", required=True, type=UUID)
        action.add_argument("--reviewer", required=True)
        action.add_argument("--note-code", required=True)
    return parser.parse_args()


def json_file(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


async def run(args):
    env_path = Path(args.env_file).expanduser().resolve()
    if not env_path.is_file():
        raise SystemExit("Private backend environment file not found")
    os.environ["SHANAYA_ENV_FILE"] = str(env_path)
    settings = load_settings()
    if settings.environment == Environment.PRODUCTION:
        raise SystemExit("Knowledge operator commands are restricted to development and test environments")
    env = dotenv_values(env_path)
    password = os.environ.get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD") or env.get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    if not password or password == "REPLACE_ME":
        raise SystemExit("Knowledge operator credential is not configured")
    database = URL.create(
        "postgresql+asyncpg",
        username="shanaya_knowledge_operator",
        password=password,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )
    engine = create_async_engine(database, pool_size=1, max_overflow=0, hide_parameters=True)
    try:
        if args.command == "embedding-worker":
            return await run_worker(engine, args)
        async with AsyncSession(engine, expire_on_commit=False) as session:
            async with session.begin():
                await session.execute(text("SET ROLE shanaya_knowledge_owner"))
                result = await dispatch(session, args)
                await session.flush()
                await session.execute(text("RESET ROLE"))
        return result
    finally:
        await engine.dispose()


async def dispatch(session, args):
    if args.command == "list-sources":
        rows = (await session.scalars(
            select(KnowledgeSource).order_by(KnowledgeSource.updated_at.desc(), KnowledgeSource.id).limit(args.limit)
        )).all()
        return [{
            "source_id": str(row.id),
            "title": row.title,
            "rights_status": row.rights_status,
            "commercial_use": row.commercial_reuse_allowed,
            "embedding": row.embedding_allowed,
            "retrieval": row.retrieval_allowed,
            "translation_rights": row.translation_rights_status,
            "rights_reviewed_at": row.rights_reviewed_at.isoformat() if row.rights_reviewed_at else None,
            "next_review_at": row.next_review_at.isoformat() if row.next_review_at else None,
        } for row in rows]
    if args.command == "list-documents":
        query = select(KnowledgeDocument).order_by(KnowledgeDocument.updated_at.desc(), KnowledgeDocument.id)
        if args.source_id:
            query = query.where(KnowledgeDocument.source_id == args.source_id)
        rows = (await session.scalars(query.limit(args.limit))).all()
        return [{
            "document_id": str(row.id),
            "source_id": str(row.source_id),
            "title": row.title,
            "language": row.language,
            "status": row.status,
            "active_revision_id": str(row.active_revision_id) if row.active_revision_id else None,
        } for row in rows]
    if args.command == "list-jobs":
        query = select(KnowledgeIngestionJob).order_by(KnowledgeIngestionJob.updated_at.desc(), KnowledgeIngestionJob.id)
        if args.status:
            query = query.where(KnowledgeIngestionJob.status == args.status)
        rows = (await session.scalars(query.limit(args.limit))).all()
        return [{
            "job_id": str(row.id),
            "document_id": str(row.document_id) if row.document_id else None,
            "revision_id": str(row.revision_id) if row.revision_id else None,
            "embedding_version_id": str(row.embedding_version_id) if row.embedding_version_id else None,
            "stage": row.stage,
            "status": row.status,
            "attempts": row.attempts,
            "safe_error_code": row.safe_error_code,
            "worker_id": row.worker_id,
            "created_at": row.created_at.isoformat(),
            "updated_at": row.updated_at.isoformat(),
        } for row in rows]
    if args.command == "register-source":
        source = await register_source(session, SourceRegistration.model_validate(json_file(args.manifest)))
        return {"source_id": str(source.id), "rights_status": source.rights_status}
    if args.command == "review-source-right":
        source = await review_source_permission(
            session, args.source_id, permission_code=args.permission,
            decision=args.decision, evidence_uri=args.evidence_uri,
            reviewer_key=args.reviewer, note_code=args.note_code,
        )
        return {
            "source_id": str(source.id), "permission": args.permission,
            "decision": args.decision, "rights_status": source.rights_status,
        }
    if args.command == "register-embedding-version":
        model = await register_embedding_version(
            session, args.version, EmbeddingIdentity(**json_file(args.manifest))
        )
        return {"version": model.version, "fingerprint_sha256": model.fingerprint_sha256, "status": model.status}
    if args.command == "activate-embedding-version":
        model = await activate_embedding_version(session, args.version)
        return {"version": model.version, "fingerprint_sha256": model.fingerprint_sha256, "status": model.status}
    if args.command == "retire-embedding-version":
        await retire_embedding_version(session, args.version)
        return {"version": args.version, "status": "retired"}
    if args.command == "reembed":
        job = await queue_reembedding(session, args.revision_id, args.version)
        return {"job_id": str(job.id), "status": job.status, "version": args.version}
    if args.command in {"cancel-job", "retry-job"}:
        sessions = async_sessionmaker(session.bind, expire_on_commit=False)
        if args.command == "cancel-job":
            status = await cancel_embedding_job(sessions, args.job_id)
            return {"job_id": str(args.job_id), "status": status}
        await retry_embedding_job(sessions, args.job_id)
        return {"job_id": str(args.job_id), "status": "queued"}
    if args.command == "ingest":
        manifest = DocumentRegistration.model_validate(json_file(args.manifest))
        body = args.input.read_text(encoding="utf-8", errors="strict")
        job = await ingest_plaintext(session, args.source_id, manifest, body)
        return {"job_id": str(job.id), "document_id": str(job.document_id), "revision_id": str(job.revision_id), "status": job.status, "stage": job.stage, "safe_error_code": job.safe_error_code}
    if args.command == "approve-document":
        await approve_document_revision(
            session, args.document_id, args.revision_id,
            reviewer_key=args.reviewer, note_code=args.note_code,
        )
        return {"document_id": str(args.document_id), "revision_id": str(args.revision_id), "status": "editorial_approved"}
    if args.command == "publish":
        await publish_document(
            session, args.document_id, args.revision_id,
            reviewer_key=args.reviewer, note_code=args.note_code,
        )
        return {"document_id": str(args.document_id), "revision_id": str(args.revision_id), "status": "published"}
    if args.command == "depublish":
        await depublication(session, args.document_id, reviewer_key=args.reviewer, note_code=args.note_code)
        return {"document_id": str(args.document_id), "status": "depublished"}
    if args.command == "remove":
        await remove_document(session, args.document_id, reviewer_key=args.reviewer, note_code=args.note_code)
        return {"document_id": str(args.document_id), "status": "removed"}
    raise SystemExit("Unknown operator command")


async def run_worker(engine, args):
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    worker = HttpEmbeddingWorkerClient(args.worker_url)
    try:
        while True:
            processed = await run_one_embedding_job(
                sessions, worker, worker_id=args.worker_id
            )
            if args.once or not processed:
                return {"processed": processed}
    finally:
        await worker.close()


if __name__ == "__main__":
    arguments = parse_args()
    try:
        result = asyncio.run(run(arguments))
    except Exception as error:
        from shanaya_api.knowledge.operations import KnowledgeOperationError
        if isinstance(error, KnowledgeOperationError):
            raise SystemExit(error.code) from None
        raise SystemExit("Knowledge operation failed; inspect sanitized server logs") from None
    print(json.dumps(result, sort_keys=True))
