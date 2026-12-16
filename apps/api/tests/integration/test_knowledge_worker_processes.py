"""Separate-process claim tests against the isolated PostgreSQL service."""

import asyncio
from datetime import timedelta
import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from sqlalchemy import text, update
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from shanaya_api.knowledge.embeddings import EmbeddingIdentity
from shanaya_api.knowledge.embeddings import EmbeddingWorkerReadiness
from shanaya_api.knowledge.models import KnowledgeDocument, KnowledgeIngestionJob, utcnow
from shanaya_api.knowledge.operations import (
    activate_embedding_version,
    ingest_plaintext,
    remove_document,
    register_embedding_version,
    register_source,
    review_source_permission,
)
from shanaya_api.knowledge.schemas import DocumentRegistration, SourceRegistration
from shanaya_api.knowledge.taxonomy import KnowledgeCategory, KnowledgeContentType, KnowledgeLanguage
from shanaya_api.core.settings import Settings
from shanaya_api.knowledge.worker_jobs import (
    EMBEDDING_WORKER_ADMISSION_LOCK,
    _renew_claim,
    claim_embedding_job,
    retry_embedding_job,
    run_one_embedding_job,
)

pytestmark = pytest.mark.integration

VECTOR = [1.0] + [0.0] * 1023


class BlockingWorker:
    def __init__(self, version, identity, *, entered, release):
        self.version = version
        self.fingerprint_sha256 = identity.fingerprint
        self.identity = identity
        self.max_document_batch = 4
        self.entered = entered
        self.release = release

    async def readiness(self):
        return EmbeddingWorkerReadiness(
            True, self.version, self.fingerprint_sha256, 1024, "ready", self.identity.canonical()
        )

    async def embed_documents(self, texts, *, timeout_seconds=30):
        self.entered.set()
        await asyncio.wait_for(self.release.wait(), timeout=timeout_seconds)
        return [VECTOR for _ in texts]


async def create_synthetic_job(sessions, suffix):
    version = f"task0063-overlap-{suffix}"
    identity = EmbeddingIdentity(
        provider="test-only", model_name="deterministic-test-vector",
        model_revision="fixture-v1", artifact_hashes={}, tokenizer_version="fixture-tokenizer-v1",
        library_versions={"fixture": "1"}, query_format="raw", document_format="raw",
        pooling="fixture-one-hot", runtime_config={"test_only": True, "fixture_id": suffix},
    )
    async with sessions() as db, db.begin():
        await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
        await register_embedding_version(db, version, identity)
        await activate_embedding_version(db, version)
        source = await register_source(db, SourceRegistration(
            title="Synthetic worker overlap fixture", author_or_publisher="Test fixture",
            provenance_uri=f"internal://synthetic/task0063/{suffix}",
            license_identifier="synthetic-test-only", license_evidence_uri="internal://synthetic/test-rights",
        ))
        for permission, decision in (
            ("commercial_use", "approved"), ("embedding", "approved"),
            ("retrieval", "approved"), ("translation_derivative", "not_applicable"),
        ):
            await review_source_permission(
                db, source.id, permission_code=permission, decision=decision,
                evidence_uri=f"internal://synthetic/test-rights/{permission}",
                reviewer_key="fixture-only", note_code="task0063-worker-test",
            )
        job = await ingest_plaintext(db, source.id, DocumentRegistration(
            external_key=f"task0063-{suffix}", title="Synthetic overlap fixture",
            language=KnowledgeLanguage.ENGLISH, category=KnowledgeCategory.EVERYDAY_INTERESTS,
            content_type=KnowledgeContentType.FACTUAL_REFERENCE,
        ), "Synthetic fixture text for embedding worker lease and persistence tests.")
        return job.id, job.document_id, version, identity


async def test_worker_admission_advisory_lock_releases_after_rollback(integration_settings):
    engine = create_async_engine(integration_settings.database_url, hide_parameters=True)
    try:
        with pytest.raises(RuntimeError, match="injected_admission_rollback"):
            async with engine.connect() as connection:
                async with connection.begin():
                    await connection.execute(text("SELECT pg_advisory_xact_lock(:key)"),
                                             {"key": EMBEDDING_WORKER_ADMISSION_LOCK})
                    raise RuntimeError("injected_admission_rollback")
        async with engine.connect() as connection:
            acquired = await connection.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"),
                                               {"key": EMBEDDING_WORKER_ADMISSION_LOCK})
            assert acquired is True
    finally:
        await engine.dispose()


async def test_two_os_processes_claim_with_one_global_admission(integration_settings):
    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    version = f"process-claim-test-{uuid4().hex}"
    identity = EmbeddingIdentity(
        provider="test-only", model_name="deterministic-test-vector",
        model_revision="fixture-v1", artifact_hashes={}, tokenizer_version="fixture-tokenizer-v1",
        library_versions={"fixture": "1"}, query_format="raw", document_format="raw",
        pooling="fixture-one-hot", runtime_config={"test_only": True, "fixture_id": version},
    )
    document_id = job_id = None
    try:
        async with sessions() as db:
            async with db.begin():
                await db.execute(text("SET ROLE shanaya_knowledge_owner"))
                await register_embedding_version(db, version, identity)
                await activate_embedding_version(db, version)
                source = await register_source(db, SourceRegistration(
                    title="Synthetic process-claim source", author_or_publisher="Test fixture",
                    provenance_uri=f"internal://synthetic/process-claim/{uuid4()}",
                    license_identifier="synthetic-test-only", license_evidence_uri="internal://synthetic/test-rights",
                ))
                for permission, decision in (
                    ("commercial_use", "approved"), ("embedding", "approved"),
                    ("retrieval", "approved"), ("translation_derivative", "not_applicable"),
                ):
                    await review_source_permission(
                        db, source.id, permission_code=permission, decision=decision,
                        evidence_uri=f"internal://synthetic/test-rights/{permission}",
                        reviewer_key="fixture-only", note_code="test-process-claim",
                    )
                job = await ingest_plaintext(db, source.id, DocumentRegistration(
                    external_key=f"process-claim-{uuid4()}", title="Synthetic claim fixture",
                    language=KnowledgeLanguage.ENGLISH,
                    category=KnowledgeCategory.EVERYDAY_INTERESTS,
                    content_type=KnowledgeContentType.FACTUAL_REFERENCE,
                ), "Synthetic fixture content for process-level worker admission.")
                job_id, document_id = job.id, job.document_id

        api_root = Path(__file__).resolve().parents[2]
        test_env = str(env_file)
        child = r'''
import asyncio, json, os
from pathlib import Path
from dotenv import dotenv_values
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from shanaya_api.core.settings import Settings
from shanaya_api.knowledge.worker_jobs import claim_embedding_job
async def main():
 p=Path(os.environ["SHANAYA_TEST_ENV_FILE"]); s=Settings(_env_file=p); v=dotenv_values(p)
 e=create_async_engine(URL.create("postgresql+asyncpg",username="shanaya_knowledge_operator",password=v["SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD"],host=s.db_host,port=s.db_port,database=s.db_name),hide_parameters=True)
 try:
  c=await claim_embedding_job(async_sessionmaker(e,expire_on_commit=False),worker_id="process-"+str(os.getpid()),lease_seconds=30)
  print(json.dumps({"claimed":c is not None,"job_id":str(c.job_id) if c else None,"pid":os.getpid()}))
 finally: await e.dispose()
asyncio.run(main())
'''

        async def invoke():
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-c", child,
                cwd=api_root,
                env={**os.environ, "SHANAYA_TEST_ENV_FILE": test_env},
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _stderr = await asyncio.wait_for(proc.communicate(), timeout=20)
            assert proc.returncode == 0, f"worker process failed: exit={proc.returncode}"
            import json
            return json.loads(stdout.decode().strip().splitlines()[-1])

        results = await asyncio.gather(invoke(), invoke())
        assert len({result["pid"] for result in results}) == 2
        winners = [result for result in results if result["claimed"]]
        assert len(winners) == 1
        assert winners[0]["job_id"] == str(job_id)
        async with sessions() as db:
            async with db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                job = await db.get(KnowledgeIngestionJob, job_id)
                job.status = "cancelled"
                job.worker_id = None
                job.lease_token = None
                job.lease_expires_at = None
        async with sessions() as db:
            async with db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("""
                    DELETE FROM knowledge_ingestion_jobs
                    WHERE document_id IN (
                      SELECT id FROM knowledge_documents WHERE external_key LIKE 'process-claim-%'
                    )
                """))
                document = await db.get(KnowledgeDocument, document_id)
                from shanaya_api.knowledge.operations import remove_document
                await remove_document(db, document.id, reviewer_key="fixture-cleanup", note_code="test-cleanup")
    finally:
        await engine.dispose()


async def test_expired_worker_can_overlap_but_stale_commit_is_fenced(integration_settings):
    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True, connect_args={
        "server_settings": {"application_name": "task0063-overlap-worker"}
    })
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    job_id = document_id = None
    first_release, second_release = asyncio.Event(), asyncio.Event()
    first_entered, second_entered = asyncio.Event(), asyncio.Event()
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        first_worker = BlockingWorker(version, identity, entered=first_entered, release=first_release)
        second_worker = BlockingWorker(version, identity, entered=second_entered, release=second_release)
        first = asyncio.create_task(run_one_embedding_job(
            sessions, first_worker, worker_id=f"stale-{suffix}", lease_seconds=10
        ))
        await asyncio.wait_for(first_entered.wait(), timeout=5)

        # Expire the persisted lease while the first process remains inside its
        # simulated inference call. This deliberately probes overlap behavior.
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            await db.execute(update(KnowledgeIngestionJob).where(
                KnowledgeIngestionJob.id == job_id
            ).values(lease_expires_at=utcnow() - timedelta(seconds=1)))
        second = asyncio.create_task(run_one_embedding_job(
            sessions, second_worker, worker_id=f"replacement-{suffix}", lease_seconds=10
        ))
        await asyncio.wait_for(second_entered.wait(), timeout=5)

        async with engine.connect() as observer:
            open_inference_transactions = await observer.scalar(text("""
                SELECT count(*) FROM pg_stat_activity
                WHERE application_name = 'task0063-overlap-worker'
                  AND state = 'idle in transaction'
            """))
        assert open_inference_transactions == 0

        # Both inference calls now overlap. The old worker finishes first; its
        # completion must fail the lease-token fence and leave the new owner
        # untouched with no partial vectors committed.
        first_release.set()
        assert await asyncio.wait_for(first, timeout=5) is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "running"
            assert row.worker_id == f"replacement-{suffix}"
            replacement_token = row.lease_token
            # Count by the document's chunks without relying on a joined model shortcut.
            vector_count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert vector_count == 0

        second_release.set()
        assert await asyncio.wait_for(second, timeout=5) is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "completed"
            assert row.lease_token is None
            vector_count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert vector_count == 1
            assert replacement_token is not None
    finally:
        for event in (first_release, second_release):
            event.set()
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0063-test-cleanup")
        await engine.dispose()


async def test_expired_cross_process_lease_waits_for_physical_lock_then_fences_stale_result(integration_settings, tmp_path):
    import json

    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True, connect_args={
        "server_settings": {"application_name": "task0064-physical-handoff"}
    })
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    job_id = document_id = None
    lock_dir = tmp_path / "physical-locks"
    first_entered, second_entered = tmp_path / "first-entered", tmp_path / "second-entered"
    first_release, second_release = tmp_path / "first-release", tmp_path / "second-release"
    worker_script = r'''import asyncio,json,os,sys
from pathlib import Path
from dotenv import dotenv_values
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine
from shanaya_api.core.settings import Settings
from shanaya_api.knowledge.embeddings import EmbeddingIdentity,EmbeddingWorkerReadiness
from shanaya_api.knowledge.worker_jobs import run_one_embedding_job
from shanaya_embedding_worker.admission import ExecutionAdmission
class GuardedWorker:
 def __init__(self,version,identity,lock_dir,started,release):
  self.version=version; self.identity=identity; self.fingerprint_sha256=identity.fingerprint; self.max_document_batch=4
  self.admission=ExecutionAdmission(Path(lock_dir),queue_capacity=1,wait_seconds=20); self.started=Path(started); self.release=Path(release)
 async def readiness(self): return EmbeddingWorkerReadiness(True,self.version,self.fingerprint_sha256,1024,"ready",self.identity.canonical())
 async def embed_documents(self,texts,*,timeout_seconds=30):
  lease=await asyncio.to_thread(self.admission.acquire)
  try:
   self.started.write_text(str(os.getpid()))
   deadline=asyncio.get_running_loop().time()+timeout_seconds
   while not self.release.exists() and asyncio.get_running_loop().time()<deadline: await asyncio.sleep(.01)
   if not self.release.exists(): raise TimeoutError("fixture_release_timeout")
   return [[1.0]+[0.0]*1023 for _ in texts]
  finally: lease.close()
async def main():
 env=Path(os.environ["SHANAYA_TEST_ENV_FILE"]); vals=dotenv_values(env); settings=Settings(_env_file=env)
 engine=create_async_engine(URL.create("postgresql+asyncpg",username="shanaya_knowledge_operator",password=vals["SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD"],host=settings.db_host,port=settings.db_port,database=settings.db_name),hide_parameters=True)
 try:
  worker=GuardedWorker(sys.argv[2],EmbeddingIdentity(**json.loads(sys.argv[3])),sys.argv[4],sys.argv[5],sys.argv[6])
  await run_one_embedding_job(async_sessionmaker(engine,expire_on_commit=False),worker,worker_id=sys.argv[1],lease_seconds=10,batch_timeout_seconds=25)
 finally: await engine.dispose()
asyncio.run(main())
'''
    worker_src = str(Path(__file__).resolve().parents[3] / "embedding-worker" / "src")
    child_env = {**os.environ, "SHANAYA_TEST_ENV_FILE": str(env_file),
                 "SHANAYA_EMBED_LOCK_DIR": str(lock_dir),
                 "PYTHONPATH": worker_src + os.pathsep + os.environ.get("PYTHONPATH", "")}
    first_process = second_process = None
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        lock_dir.mkdir(mode=0o700)
        first_worker_id, second_worker_id = f"physical-first-{suffix}", f"physical-second-{suffix}"
        first_process = await asyncio.create_subprocess_exec(
            sys.executable, "-c", worker_script, first_worker_id, version,
            json.dumps(identity.canonical()), str(lock_dir), str(first_entered), str(first_release),
            cwd=Path(__file__).resolve().parents[2], env=child_env,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        deadline = asyncio.get_running_loop().time() + 10
        while not first_entered.exists() and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(.02)
        assert first_entered.exists(), "first process did not enter guarded inference"
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            first_token = (await db.get(KnowledgeIngestionJob, job_id)).lease_token
            await db.execute(update(KnowledgeIngestionJob).where(
                KnowledgeIngestionJob.id == job_id
            ).values(lease_expires_at=utcnow() - timedelta(seconds=1)))

        second_process = await asyncio.create_subprocess_exec(
            sys.executable, "-c", worker_script, second_worker_id, version,
            json.dumps(identity.canonical()), str(lock_dir), str(second_entered), str(second_release),
            cwd=Path(__file__).resolve().parents[2], env=child_env,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        deadline = asyncio.get_running_loop().time() + 10
        replacement_token = None
        while asyncio.get_running_loop().time() < deadline:
            async with sessions() as db:
                await db.execute(text("SET ROLE shanaya_knowledge_owner"))
                row = await db.get(KnowledgeIngestionJob, job_id)
                if row.worker_id == second_worker_id:
                    replacement_token = row.lease_token
                    break
            await asyncio.sleep(.02)
        assert replacement_token is not None and replacement_token != first_token
        await asyncio.sleep(.15)
        assert not second_entered.exists(), "replacement entered physical inference while first process was active"
        async with engine.connect() as observer:
            open_inference_transactions = await observer.scalar(text("""
                SELECT count(*) FROM pg_stat_activity
                WHERE application_name = 'task0064-physical-handoff'
                  AND state = 'idle in transaction'
            """))
        assert open_inference_transactions == 0

        first_release.touch()
        assert await asyncio.wait_for(first_process.wait(), timeout=10) == 0
        deadline = asyncio.get_running_loop().time() + 10
        while not second_entered.exists() and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(.02)
        assert second_entered.exists(), "replacement did not enter after physical lock release"
        second_release.touch()
        assert await asyncio.wait_for(second_process.wait(), timeout=10) == 0
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert row.status == "completed" and row.lease_token is None and count == 1
    finally:
        first_release.touch(exist_ok=True)
        second_release.touch(exist_ok=True)
        for process in (first_process, second_process):
            if process and process.returncode is None:
                process.terminate()
                await asyncio.wait_for(process.wait(), timeout=10)
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0064-physical-cleanup")
        await engine.dispose()


async def test_worker_interruption_during_inference_leaves_reclaimable_lease(integration_settings):
    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    job_id = document_id = None
    release, entered = asyncio.Event(), asyncio.Event()
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        worker = BlockingWorker(version, identity, entered=entered, release=release)
        task = asyncio.create_task(run_one_embedding_job(
            sessions, worker, worker_id=f"interrupted-{suffix}", lease_seconds=10
        ))
        await asyncio.wait_for(entered.wait(), timeout=5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "running"
            stale_token = row.lease_token
            vector_count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert vector_count == 0
            await db.execute(update(KnowledgeIngestionJob).where(
                KnowledgeIngestionJob.id == job_id
            ).values(lease_expires_at=utcnow() - timedelta(seconds=1)))

        recovered = await claim_embedding_job(
            sessions, worker_id=f"recovered-{suffix}", lease_seconds=10
        )
        assert recovered is not None and recovered.job_id == job_id
        assert recovered.lease_token != stale_token
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            await db.execute(update(KnowledgeIngestionJob).where(
                KnowledgeIngestionJob.id == job_id
            ).values(lease_expires_at=utcnow() + timedelta(milliseconds=500)))
        assert await _renew_claim(sessions, recovered, 10) is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.lease_expires_at > utcnow() + timedelta(seconds=8)
    finally:
        release.set()
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0063-test-cleanup")
        await engine.dispose()


async def test_os_process_death_during_inference_is_reclaimed_without_partial_vectors(integration_settings):
    import json

    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    job_id = document_id = None
    child = r'''import asyncio, json, os, sys
from pathlib import Path
from dotenv import dotenv_values
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from shanaya_api.core.settings import Settings
from shanaya_api.knowledge.embeddings import EmbeddingIdentity, EmbeddingWorkerReadiness
from shanaya_api.knowledge.worker_jobs import run_one_embedding_job
class DeathWorker:
 def __init__(self, version, identity): self.version=version; self.identity=identity; self.fingerprint_sha256=identity.fingerprint; self.max_document_batch=4
 async def readiness(self): return EmbeddingWorkerReadiness(True,self.version,self.fingerprint_sha256,1024,"ready",self.identity.canonical())
 async def embed_documents(self, texts, *, timeout_seconds=30):
  print("INFERENCE_ENTERED",flush=True)
  await asyncio.Event().wait()
async def main():
 p=Path(os.environ["SHANAYA_TEST_ENV_FILE"]); v=dotenv_values(p); s=Settings(_env_file=p)
 e=create_async_engine(URL.create("postgresql+asyncpg",username="shanaya_knowledge_operator",password=v["SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD"],host=s.db_host,port=s.db_port,database=s.db_name),hide_parameters=True)
 try: await run_one_embedding_job(async_sessionmaker(e,expire_on_commit=False),DeathWorker(sys.argv[1],EmbeddingIdentity(**json.loads(sys.argv[2]))),worker_id="task0063-killed-process",lease_seconds=30)
 finally: await e.dispose()
asyncio.run(main())
'''
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-c", child, version, json.dumps(identity.canonical()),
            cwd=Path(__file__).resolve().parents[2],
            env={**os.environ, "SHANAYA_TEST_ENV_FILE": str(env_file)},
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        assert process.stdout is not None
        marker = await asyncio.wait_for(process.stdout.readline(), timeout=15)
        assert marker.strip() == b"INFERENCE_ENTERED"
        process.terminate()
        await asyncio.wait_for(process.wait(), timeout=10)

        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "running"
            assert row.lease_token is not None
            vector_count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert vector_count == 0
            await db.execute(update(KnowledgeIngestionJob).where(
                KnowledgeIngestionJob.id == job_id
            ).values(lease_expires_at=utcnow() - timedelta(seconds=1)))

        release, entered = asyncio.Event(), asyncio.Event()
        release.set()
        replacement = BlockingWorker(version, identity, entered=entered, release=release)
        assert await run_one_embedding_job(
            sessions, replacement, worker_id=f"after-process-death-{suffix}", lease_seconds=10
        ) is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "completed"
            vector_count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert vector_count == 1
    finally:
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0063-test-cleanup")
        await engine.dispose()


async def test_os_process_death_after_inference_before_commit_is_reclaimed(integration_settings):
    import json

    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    job_id = document_id = None
    child = r'''import asyncio, json, os, sys
from pathlib import Path
from dotenv import dotenv_values
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from shanaya_api.core.settings import Settings
from shanaya_api.knowledge.embeddings import EmbeddingIdentity, EmbeddingWorkerReadiness
from shanaya_api.knowledge import worker_jobs
class CompletedWorker:
 def __init__(self, version, identity): self.version=version; self.identity=identity; self.fingerprint_sha256=identity.fingerprint; self.max_document_batch=4
 async def readiness(self): return EmbeddingWorkerReadiness(True,self.version,self.fingerprint_sha256,1024,"ready",self.identity.canonical())
 async def embed_documents(self, texts, *, timeout_seconds=30):
  print("INFERENCE_COMPLETED",flush=True)
  return [[1.0]+[0.0]*1023 for _ in texts]
def die_before_first_vector_write(*args, **kwargs):
 print("BEFORE_COMMIT_TERMINATION",flush=True)
 os._exit(78)
worker_jobs.insert=die_before_first_vector_write
async def main():
 p=Path(os.environ["SHANAYA_TEST_ENV_FILE"]); v=dotenv_values(p); s=Settings(_env_file=p)
 e=create_async_engine(URL.create("postgresql+asyncpg",username="shanaya_knowledge_operator",password=v["SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD"],host=s.db_host,port=s.db_port,database=s.db_name),hide_parameters=True)
 try: await worker_jobs.run_one_embedding_job(async_sessionmaker(e,expire_on_commit=False),CompletedWorker(sys.argv[1],EmbeddingIdentity(**json.loads(sys.argv[2]))),worker_id="task0064-killed-before-commit",lease_seconds=30)
 finally: await e.dispose()
asyncio.run(main())
'''
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-c", child, version, json.dumps(identity.canonical()),
            cwd=Path(__file__).resolve().parents[2],
            env={**os.environ, "SHANAYA_TEST_ENV_FILE": str(env_file)},
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        assert process.stdout is not None
        assert (await asyncio.wait_for(process.stdout.readline(), timeout=15)).strip() == b"INFERENCE_COMPLETED"
        assert (await asyncio.wait_for(process.stdout.readline(), timeout=15)).strip() == b"BEFORE_COMMIT_TERMINATION"
        assert await asyncio.wait_for(process.wait(), timeout=10) == 78

        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "running" and row.lease_token is not None
            vector_count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert vector_count == 0
            await db.execute(update(KnowledgeIngestionJob).where(
                KnowledgeIngestionJob.id == job_id
            ).values(lease_expires_at=utcnow() - timedelta(seconds=1)))

        replacement = BlockingWorker(
            version, identity, entered=asyncio.Event(), release=asyncio.Event()
        )
        replacement.release.set()
        assert await run_one_embedding_job(
            sessions, replacement, worker_id=f"after-precommit-death-{suffix}", lease_seconds=10
        ) is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert row.status == "completed" and count == 1
    finally:
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0064-test-cleanup")
        await engine.dispose()


async def test_persistence_failure_retries_and_duplicate_vector_write_is_idempotent(integration_settings):
    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    function_name = f"task0063_fail_{suffix}"
    trigger_name = f"task0063_fail_{suffix}"
    job_id = document_id = None
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            await db.execute(text(f"""
                CREATE FUNCTION {function_name}() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'task0063_injected_final_persistence_failure'; END $$
            """))
            await db.execute(text(f"""
                CREATE TRIGGER {trigger_name} BEFORE INSERT ON knowledge_chunk_embeddings
                FOR EACH ROW EXECUTE FUNCTION {function_name}()
            """))
        entered, release = asyncio.Event(), asyncio.Event()
        release.set()
        worker = BlockingWorker(version, identity, entered=entered, release=release)
        assert await run_one_embedding_job(sessions, worker, worker_id=f"persist-fail-{suffix}") is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "failed"
            assert row.safe_error_code == "embedding_worker_failed"
            vector_count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert vector_count == 0
            await db.execute(text(f"DROP TRIGGER {trigger_name} ON knowledge_chunk_embeddings"))
            await db.execute(text(f"DROP FUNCTION {function_name}()"))

        await retry_embedding_job(sessions, job_id)
        assert await run_one_embedding_job(sessions, worker, worker_id=f"persist-retry-{suffix}") is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "completed"
            count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert count == 1
            refs = (await db.execute(text("""
                SELECT c.id AS chunk_id, j.embedding_version_id AS version_id
                FROM knowledge_chunks c
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                JOIN knowledge_ingestion_jobs j ON j.revision_id = r.id
                WHERE r.document_id = :document_id AND j.id = :job_id
            """), {"document_id": document_id, "job_id": job_id})).one()
            inserted = await db.execute(text("""
                INSERT INTO knowledge_chunk_embeddings(chunk_id, embedding_version_id, embedding, created_at)
                VALUES (:chunk_id, :version_id, CAST(:vector AS vector), now())
                ON CONFLICT (chunk_id, embedding_version_id) DO NOTHING
            """), {"chunk_id": refs.chunk_id, "version_id": refs.version_id,
                  "vector": "[" + ",".join(["1"] + ["0"] * 1023) + "]"})
            assert inserted.rowcount == 0
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert count == 1
    finally:
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text(f"DROP TRIGGER IF EXISTS {trigger_name} ON knowledge_chunk_embeddings"))
                await db.execute(text(f"DROP FUNCTION IF EXISTS {function_name}()"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0063-test-cleanup")
        await engine.dispose()


@pytest.mark.parametrize("mismatch", ["version", "fingerprint"])
async def test_worker_version_and_fingerprint_mismatches_fail_closed(integration_settings, mismatch):
    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    job_id = document_id = None
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        worker_version = version + "-wrong" if mismatch == "version" else version
        worker_identity = (
            EmbeddingIdentity(**{**identity.__dict__, "query_format": "changed-format"})
            if mismatch == "fingerprint" else identity
        )
        entered, release = asyncio.Event(), asyncio.Event()
        release.set()
        worker = BlockingWorker(worker_version, worker_identity, entered=entered, release=release)
        assert await run_one_embedding_job(sessions, worker, worker_id=f"mismatch-{suffix}") is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "failed"
            assert row.safe_error_code == "embedding_worker_identity_mismatch"
            count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert count == 0
    finally:
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0063-test-cleanup")
        await engine.dispose()


async def test_renewal_database_error_fails_without_partial_vector_state(integration_settings, monkeypatch):
    from shanaya_api.knowledge import worker_jobs

    env_file = Path(os.environ["SHANAYA_TEST_ENV_FILE"])
    secret = dotenv_values(env_file).get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD")
    assert secret and secret != "REPLACE_ME"
    engine = create_async_engine(URL.create(
        "postgresql+asyncpg", username="shanaya_knowledge_operator", password=secret,
        host=integration_settings.db_host, port=integration_settings.db_port,
        database=integration_settings.db_name,
    ), hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    job_id = document_id = None
    try:
        job_id, document_id, version, identity = await create_synthetic_job(sessions, suffix)
        entered, release = asyncio.Event(), asyncio.Event()
        release.set()
        worker = BlockingWorker(version, identity, entered=entered, release=release)

        async def renewal_database_failure(_sessions, _claim, _lease_seconds):
            raise ConnectionError("injected_renewal_connection_loss")

        monkeypatch.setattr(worker_jobs, "_renew_claim", renewal_database_failure)
        assert await run_one_embedding_job(sessions, worker, worker_id=f"renewal-fail-{suffix}") is True
        async with sessions() as db, db.begin():
            await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
            row = await db.get(KnowledgeIngestionJob, job_id)
            assert row.status == "failed"
            assert row.safe_error_code == "embedding_worker_failed"
            count = await db.scalar(text("""
                SELECT count(*) FROM knowledge_chunk_embeddings e
                JOIN knowledge_chunks c ON c.id = e.chunk_id
                JOIN knowledge_document_revisions r ON r.id = c.revision_id
                WHERE r.document_id = :document_id
            """), {"document_id": document_id})
            assert count == 0
    finally:
        monkeypatch.undo()
        if job_id and document_id:
            async with sessions() as db, db.begin():
                await db.execute(text("SET LOCAL ROLE shanaya_knowledge_owner"))
                await db.execute(text("DELETE FROM knowledge_ingestion_jobs WHERE id=:job_id"), {"job_id": job_id})
                await remove_document(db, document_id, reviewer_key="fixture-cleanup", note_code="task0063-test-cleanup")
        await engine.dispose()
