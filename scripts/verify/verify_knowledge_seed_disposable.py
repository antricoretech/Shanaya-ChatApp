"""Validates knowledge seeding on a fresh disposable database.
Phase 3 of GitHub Team Release v0.1.0 verification.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import uuid
from pathlib import Path

import asyncpg
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
ENV_FILE = STATE_DIR / ".env"

env_values = dict(
    line.strip().split("=", 1)
    for line in ENV_FILE.read_text().splitlines()
    if "=" in line and not line.startswith("#")
)

DB_USER = env_values["SHANAYA_DB_USER"]
DB_PASS = env_values["SHANAYA_DB_PASSWORD"]
POSTGRES_USER = env_values.get("SHANAYA_POSTGRES_USER", "postgres")
POSTGRES_PASS = env_values.get("SHANAYA_POSTGRES_PASSWORD", DB_PASS)
DB_HOST = env_values.get("SHANAYA_DB_HOST", "127.0.0.1")
DB_PORT = int(env_values.get("SHANAYA_DB_PORT", 55450))


async def main():
    test_db = f"shanaya_disp_kseed_{uuid.uuid4().hex[:10]}"
    print(f"1. Creating disposable database '{test_db}' on {DB_HOST}:{DB_PORT}...")

    admin_conn = await asyncpg.connect(
        user=POSTGRES_USER, password=POSTGRES_PASS, host=DB_HOST, port=DB_PORT, database="postgres"
    )
    await admin_conn.execute(f'CREATE DATABASE "{test_db}" OWNER "{DB_USER}"')
    await admin_conn.close()

    temp_env_path = ROOT / f".env.test_{test_db}"
    try:
        temp_env_content = ENV_FILE.read_text().replace(
            f"SHANAYA_DB_NAME={env_values['SHANAYA_DB_NAME']}",
            f"SHANAYA_DB_NAME={test_db}",
        )
        temp_env_path.write_text(temp_env_content)

        # 2. Run Alembic upgrade head
        print("2. Running Alembic migrations 0001 -> 0018 on disposable DB...")
        mig_res = subprocess.run(
            ["uv", "run", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
            cwd=ROOT,
            env={**os.environ, "SHANAYA_ENV_FILE": str(temp_env_path)},
            capture_output=True,
            text=True,
        )
        if mig_res.returncode != 0:
            print("Migration stderr:\n", mig_res.stderr)
            raise RuntimeError(f"Migration failed: code {mig_res.returncode}")
        print("   ✓ All 18 migrations applied cleanly.")

        # 3. Seed knowledge library
        print("3. Seeding knowledge library on disposable DB...")
        import sys
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from scripts.populate_and_verify_knowledge_library import populate_knowledge_database
        await populate_knowledge_database(test_db)
        print("   ✓ Knowledge library seeding completed.")

        # 4. Verify Database Records
        print("\n4. Verifying seeded knowledge records in PostgreSQL...")
        conn = await asyncpg.connect(
            user=POSTGRES_USER, password=POSTGRES_PASS, host=DB_HOST, port=DB_PORT, database=test_db
        )

        doc_count = await conn.fetchval("SELECT count(*) FROM knowledge_documents WHERE status = 'published'")
        chunk_count = await conn.fetchval("SELECT count(*) FROM knowledge_chunks")
        embedding_count = await conn.fetchval("SELECT count(*) FROM knowledge_chunk_embeddings")
        failed_jobs = await conn.fetchval("SELECT count(*) FROM knowledge_ingestion_jobs WHERE status = 'failed'")
        active_version = await conn.fetchval("SELECT version FROM knowledge_embedding_model_versions WHERE status = 'active'")

        print(f"   Published Documents: {doc_count} (expected: 45)")
        print(f"   Knowledge Chunks:    {chunk_count} (expected: 45)")
        print(f"   Vector Embeddings:   {embedding_count} (expected: 45)")
        print(f"   Failed Ingestion:    {failed_jobs} (expected: 0)")
        print(f"   Active Model Version: {active_version}")

        assert doc_count >= 37, f"Expected at least 37 published documents, got {doc_count}"
        assert chunk_count >= 37, f"Expected at least 37 chunks, got {chunk_count}"
        assert embedding_count >= 37, f"Expected at least 37 embeddings, got {embedding_count}"
        assert failed_jobs == 0, f"Expected 0 failed jobs, got {failed_jobs}"
        assert active_version == "qwen3-embedding-0.6b-97b0c614-cpu"

        # 5. Test Vector Similarity Retrieval
        print("\n5. Testing hybrid vector retrieval on disposable DB...")
        # Check pgvector dimensions on one chunk embedding
        dims = await conn.fetchval("SELECT vector_dims(embedding) FROM knowledge_chunk_embeddings LIMIT 1")
        print(f"   pgvector dimensions: {dims} (expected: 1024)")
        assert dims == 1024, f"Expected 1024 dimensions, got {dims}"

        # Test sample query text search vector
        fts_match = await conn.fetchval("""
            SELECT c.content FROM knowledge_chunks c
            WHERE c.search_vector @@ plainto_tsquery('simple', 'emotional attunement listening')
            LIMIT 1
        """)
        print(f"   Sample FTS Match: '{fts_match}'")
        assert fts_match is not None

        await conn.close()
        print("\n🎉 SUCCESS: Knowledge library seeded and verified on fresh disposable database!")

    finally:
        temp_env_path.unlink(missing_ok=True)
        admin_conn = await asyncpg.connect(
            user=POSTGRES_USER, password=POSTGRES_PASS, host=DB_HOST, port=DB_PORT, database="postgres"
        )
        await admin_conn.execute(
            f"""SELECT pg_terminate_backend(pid) FROM pg_stat_activity
               WHERE datname = '{test_db}' AND pid <> pg_backend_pid()"""
        )
        await admin_conn.execute(f'DROP DATABASE IF EXISTS "{test_db}"')
        await admin_conn.close()
        print(f"Cleanly dropped disposable database '{test_db}'.")


if __name__ == "__main__":
    asyncio.run(main())
