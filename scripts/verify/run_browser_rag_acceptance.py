"""Authoritative Authenticated Browser Multilingual RAG Acceptance Runner.

Provisions a disposable, marked PostgreSQL database, migrates to head,
indexes a synthetic approved multilingual knowledge corpus with real Qwen3-Embedding-0.6B embeddings,
starts isolated test runtimes, and runs Playwright browser acceptance across all 6 language varieties,
modes, and security boundaries. Safely tears down the database upon completion.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
sys.path.insert(0, str(API / "src"))
sys.path.insert(0, str(API / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))

import local
from migration_safety import (
    DisposableMigrationDatabase,
    integration_protected_urls,
)
from redis.asyncio import Redis
from shanaya_api.core.settings import Environment, Settings
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import create_async_engine

EMBED_URL = "http://127.0.0.1:19102/embed/documents"


def get_embeddings(texts: list[str]) -> list[list[float]]:
    results = []
    for i in range(0, len(texts), 4):
        batch = texts[i:i+4]
        req = urllib.request.Request(
            EMBED_URL,
            data=json.dumps({"texts": batch}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results.extend(data["embeddings"])
    return results


async def seed_knowledge_corpus(engine, settings: Settings):
    now = datetime.now(timezone.utc)

    # 1. Load source items from JSON
    pilot_json_path = API / "tests" / "evaluation" / "knowledge_pilot_v1.json"
    variants_json_path = API / "tests" / "evaluation" / "knowledge_variants_v1.json"

    with open(pilot_json_path) as f:
        pilot_data = json.load(f)
    with open(variants_json_path) as f:
        variants_data = json.load(f)

    pilot_map = {item["content_id"]: item for item in pilot_data["items"]}
    variants = variants_data["variants"]

    corpus_specs = [
        # Canonical 1: Active Listening (en, hi-latn, hi-deva)
        {
            "content_id": "pilot-01-romance-active-listening",
            "category": "romance_communication",
            "content_type": "factual_reference",
            "canonical_title": pilot_map["pilot-01-romance-active-listening"]["title"],
            "canonical_lang": "en",
            "canonical_body": pilot_map["pilot-01-romance-active-listening"]["content"],
            "variants": [v for v in variants if v["canonical_source_id"] == "pilot-01-romance-active-listening"],
        },
        # Canonical 2: Respectful Flirting (en)
        {
            "content_id": "pilot-02-romance-respectful-flirting",
            "category": "playful_banter",
            "content_type": "editorial_style_example",
            "canonical_title": pilot_map["pilot-02-romance-respectful-flirting"]["title"],
            "canonical_lang": "en",
            "canonical_body": pilot_map["pilot-02-romance-respectful-flirting"]["content"],
            "variants": [],
        },
        # Canonical 3: Boundaries (en, gu-latn)
        {
            "content_id": "pilot-03-consent-boundaries",
            "category": "consent_relationship_education",
            "content_type": "factual_reference",
            "canonical_title": pilot_map["pilot-03-consent-boundaries"]["title"],
            "canonical_lang": "en",
            "canonical_body": pilot_map["pilot-03-consent-boundaries"]["content"],
            "variants": [
                v for v in variants if v["canonical_source_id"] == "pilot-03-consent-boundaries"
            ] + [
                {
                    "variant_id": "pilot-03-gu-script",
                    "language": "gu",
                    "script": "gujarati",
                    "title": "સંબંધોમાં સ્વસ્થ સીમાઓ અને સંમતિ",
                    "content": "સંબંધોમાં સ્પષ્ટ સીમાઓ અને સંમતિ પરસ્પર આદર અને સુરક્ષાનો પાયો છે. કોઈ પણ સંબંધમાં પોતાની જરૂરિયાતો અને મર્યાદાઓ સ્પષ્ટપણે વ્યક્ત કરવી એ સાચી આત્મીયતા વધારે છે. શાનાયા આ સીમાઓનું હંમેશા સન્માન કરે છે.",
                }
            ],
        },
        # Canonical 4: Hinglish Banter
        {
            "content_id": "pilot-18-hinglish-conversational-banter",
            "category": "playful_banter",
            "content_type": "editorial_style_example",
            "canonical_title": pilot_map["pilot-18-hinglish-conversational-banter"]["title"],
            "canonical_lang": "hinglish",
            "canonical_body": pilot_map["pilot-18-hinglish-conversational-banter"]["content"],
            "variants": [v for v in variants if v["canonical_source_id"] == "pilot-18-hinglish-conversational-banter"],
        },
        # Canonical 5: Ethical AI
        {
            "content_id": "pilot-25-consent-agency-ai",
            "category": "consent_relationship_education",
            "content_type": "factual_reference",
            "canonical_title": pilot_map["pilot-25-consent-agency-ai"]["title"],
            "canonical_lang": "en",
            "canonical_body": pilot_map["pilot-25-consent-agency-ai"]["content"],
            "variants": [v for v in variants if v["canonical_source_id"] == "pilot-25-consent-agency-ai"],
        },
    ]

    all_texts_to_embed = []
    chunk_meta = []

    async with engine.begin() as conn:
        # Register embedding version
        ver_id = uuid4()
        await conn.execute(text("""
            INSERT INTO knowledge_embedding_model_versions (
                id, version, provider, model_name, model_revision,
                preprocessing_fingerprint, fingerprint_sha256, dimensions,
                normalization, similarity_metric, status, created_at,
                artifact_hashes, library_versions, runtime_config,
                tokenizer_version, query_format, document_format, pooling
            ) VALUES (
                :id, :version, 'qwen3-local', 'Qwen3-Embedding-0.6B', '97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3',
                'fp-prep-live', '46c00cd71cd9cf6551048c222ef9a5d6bd572b67c02fb548f94651fcecaeb623', 1024,
                'l2', 'cosine', 'active', :now,
                '{}'::jsonb, '{}'::jsonb, '{\"device\":\"cpu\"}'::jsonb,
                '0.23.3', 'Query:{query}', 'plain_utf8', 'last_hidden_state'
            ) ON CONFLICT (version) DO NOTHING;
        """), {"id": ver_id, "version": settings.knowledge_embedding_version, "now": now})

        row = (await conn.execute(text("SELECT id FROM knowledge_embedding_model_versions WHERE version = :v"), {"v": settings.knowledge_embedding_version})).first()
        version_id = row.id

        for spec in corpus_specs:
            source_id = uuid4()
            await conn.execute(text("""
                INSERT INTO knowledge_sources (
                    id, title, author_or_publisher, provenance_uri, rights_status,
                    translation_rights_status, license_identifier, license_evidence_uri,
                    commercial_reuse_allowed, embedding_allowed, retrieval_allowed,
                    rights_reviewed_at, created_at, updated_at
                ) VALUES (
                    :id, :title, 'Shanaya Editorial Guild', 'internal://editorial-batch-v1',
                    'approved', 'not_applicable', 'shanaya_in_house_creative',
                    'file:///docs/EDITORIAL_REVIEW_BATCH_V1.md', true, true, true,
                    :now, :now, :now
                );
            """), {"id": source_id, "title": spec["canonical_title"], "now": now})

            # Insert 4 Permission Reviews
            for perm in ("commercial_use", "embedding", "retrieval", "translation_derivative"):
                await conn.execute(text("""
                    INSERT INTO knowledge_source_permission_reviews (
                        id, source_id, permission_code, decision, evidence_uri,
                        reviewer_key, note_code, reviewed_at
                    ) VALUES (
                        :id, :source_id, :code, 'approved', 'https://license.internal/review',
                        'curator-001', 'verified_test', :now
                    );
                """), {"id": uuid4(), "source_id": source_id, "code": perm, "now": now})

            # Canonical doc
            c_doc_id = uuid4()
            c_rev_id = uuid4()
            c_chk_id = uuid4()
            c_sha = hashlib.sha256(spec["canonical_body"].encode("utf-8")).hexdigest()

            await conn.execute(text("""
                INSERT INTO knowledge_documents (
                    id, source_id, external_key, title, language, category,
                    content_type, status, created_at, updated_at
                ) VALUES (
                    :id, :source_id, :ext_key, :title, :lang, :cat, :type, 'published', :now, :now
                );
            """), {
                "id": c_doc_id, "source_id": source_id, "ext_key": spec["content_id"],
                "title": spec["canonical_title"], "lang": spec["canonical_lang"],
                "cat": spec["category"], "type": spec["content_type"], "now": now,
            })

            await conn.execute(text("""
                INSERT INTO knowledge_document_revisions (
                    id, document_id, revision_number, content_sha256, body_text,
                    extractor_version, chunker_version, title, language, category,
                    content_type, created_at
                ) VALUES (
                    :id, :doc_id, 1, :sha, :body, 'v1.0.0', 'v1.0.0',
                    :title, :lang, :cat, :type, :now
                );
            """), {
                "id": c_rev_id, "doc_id": c_doc_id, "sha": c_sha, "body": spec["canonical_body"],
                "title": spec["canonical_title"], "lang": spec["canonical_lang"],
                "cat": spec["category"], "type": spec["content_type"], "now": now,
            })

            await conn.execute(text("""
                UPDATE knowledge_documents SET active_revision_id = :rev_id WHERE id = :doc_id;
            """), {"rev_id": c_rev_id, "doc_id": c_doc_id})

            await conn.execute(text("""
                INSERT INTO knowledge_chunks (
                    id, revision_id, ordinal, content, content_sha256, created_at
                ) VALUES (
                    :id, :rev_id, 0, :content, :sha, :now
                );
            """), {"id": c_chk_id, "rev_id": c_rev_id, "content": spec["canonical_body"], "sha": c_sha, "now": now})

            all_texts_to_embed.append(spec["canonical_body"])
            chunk_meta.append((c_chk_id, version_id))

            # Variants
            for v in spec["variants"]:
                v_doc_id = uuid4()
                v_rev_id = uuid4()
                v_chk_id = uuid4()
                v_body = v["content"]
                v_sha = hashlib.sha256(v_body.encode("utf-8")).hexdigest()

                v_lang = v["language"]
                if v.get("script") == "latin" and v["language"] in ("hi", "gu"):
                    v_lang = f"{v['language']}-Latn"

                await conn.execute(text("""
                    INSERT INTO knowledge_documents (
                        id, source_id, external_key, title, language, category,
                        content_type, status, created_at, updated_at
                    ) VALUES (
                        :id, :source_id, :ext_key, :title, :lang, :cat, :type, 'published', :now, :now
                    );
                """), {
                    "id": v_doc_id, "source_id": source_id, "ext_key": v["variant_id"],
                    "title": v["title"], "lang": v_lang,
                    "cat": spec["category"], "type": spec["content_type"], "now": now,
                })

                await conn.execute(text("""
                    INSERT INTO knowledge_document_revisions (
                        id, document_id, revision_number, content_sha256, body_text,
                        extractor_version, chunker_version, title, language, category,
                        content_type, created_at
                    ) VALUES (
                        :id, :doc_id, 1, :sha, :body, 'v1.0.0', 'v1.0.0',
                        :title, :lang, :cat, :type, :now
                    );
                """), {
                    "id": v_rev_id, "doc_id": v_doc_id, "sha": v_sha, "body": v_body,
                    "title": v["title"], "lang": v_lang,
                    "cat": spec["category"], "type": spec["content_type"], "now": now,
                })

                await conn.execute(text("""
                    UPDATE knowledge_documents SET active_revision_id = :rev_id WHERE id = :doc_id;
                """), {"rev_id": v_rev_id, "doc_id": v_doc_id})

                await conn.execute(text("""
                    INSERT INTO knowledge_chunks (
                        id, revision_id, ordinal, content, content_sha256, created_at
                    ) VALUES (
                        :id, :rev_id, 0, :content, :sha, :now
                    );
                """), {"id": v_chk_id, "rev_id": v_rev_id, "content": v_body, "sha": v_sha, "now": now})

                all_texts_to_embed.append(v_body)
                chunk_meta.append((v_chk_id, version_id))

        print(f"Generating embeddings for {len(all_texts_to_embed)} knowledge chunks via worker...")
        embeddings = get_embeddings(all_texts_to_embed)

        for (chk_id, v_id), emb in zip(chunk_meta, embeddings):
            vec_str = "[" + ",".join(str(val) for val in emb) + "]"
            await conn.execute(text("""
                INSERT INTO knowledge_chunk_embeddings (
                    chunk_id, embedding_version_id, embedding, created_at
                ) VALUES (
                    :cid, :vid, CAST(:emb AS vector(1024)), :now
                );
            """), {"cid": chk_id, "vid": v_id, "emb": vec_str, "now": now})

        count = (await conn.execute(text("SELECT count(*) FROM knowledge_published_chunks"))).scalar()
        print(f"Knowledge corpus seeded successfully! Published chunks visible: {count}")


async def run():
    print("=" * 80)
    print("AUTHORITATIVE BROWSER MULTILINGUAL RAG ACCEPTANCE TEST")
    print("=" * 80)

    env_path = API / ".env.test"
    values = {}
    for line in env_path.read_text().splitlines():
        if line.strip() and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip("'\"")

    settings = Settings(_env_file=env_path, knowledge_embedding_version="qwen3-embedding-0.6b-97b0c614-cpu")
    admin_url = URL.create(
        "postgresql+asyncpg",
        username=values["SHANAYA_POSTGRES_USER"],
        password=values["SHANAYA_POSTGRES_PASSWORD"],
        host=settings.db_host,
        port=settings.db_port,
        database="postgres",
    )
    protected = integration_protected_urls(env_path)

    os.environ["SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS"] = "1"
    os.environ["SHANAYA_MIGRATION_TEST_ADMIN_URL"] = admin_url.render_as_string(hide_password=False)
    os.environ["SHANAYA_TEST_ENV_FILE"] = str(env_path)

    database = DisposableMigrationDatabase.from_environment()
    await database.create(protected)
    print(f"Created marked disposable database: {database.database_name} (OID {database.database_oid})")

    try:
        # Step 2: Apply schema migrations to head (includes 0013!)
        await database.run("upgrade", "head", protected)
        print("Alembic schema migrated to head (including Migration 0013).")

        # Steps 3-5: Seed synthetic approved knowledge corpus with real embeddings
        db_url = URL.create(
            "postgresql+asyncpg",
            username=values["SHANAYA_POSTGRES_USER"],
            password=values["SHANAYA_POSTGRES_PASSWORD"],
            host=settings.db_host,
            port=settings.db_port,
            database=database.database_name,
        )
        engine = create_async_engine(db_url, echo=False)
        await seed_knowledge_corpus(engine, settings)
        await engine.dispose()

        # Check redis and mailpit
        redis = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
        await redis.ping()
        await redis.aclose()

        mailpit_port = values["SHANAYA_MAILPIT_UI_PORT"]
        mailpit_url = f"http://127.0.0.1:{mailpit_port}"
        profile_path = API / ".env.llm-profile.json"

        # Step 6: Create test env file with RAG enabled
        with tempfile.TemporaryDirectory(prefix="shanaya-rag-acceptance-") as temp_dir:
            temp_path = Path(temp_dir)
            temp_path.chmod(0o700)
            env_test_file = temp_path / "browser_rag.env"

            lines = env_path.read_text().splitlines()
            out_lines = []
            for line in lines:
                if line.startswith("SHANAYA_DB_NAME="):
                    out_lines.append(f"SHANAYA_DB_NAME={database.database_name}")
                elif line.startswith("SHANAYA_KNOWLEDGE_RAG_ENABLED="):
                    out_lines.append("SHANAYA_KNOWLEDGE_RAG_ENABLED=true")
                elif line.startswith("SHANAYA_KNOWLEDGE_EMBEDDING_VERSION="):
                    out_lines.append("SHANAYA_KNOWLEDGE_EMBEDDING_VERSION=qwen3-embedding-0.6b-97b0c614-cpu")
                elif line.startswith("SHANAYA_PRIVATE_MEMORY_ENABLED="):
                    out_lines.append("SHANAYA_PRIVATE_MEMORY_ENABLED=false")
                else:
                    out_lines.append(line)

            out_lines.append("SHANAYA_KNOWLEDGE_EMBEDDING_WORKER_URL=http://127.0.0.1:19102")
            out_lines.append("SHANAYA_SMTP_TIMEOUT=15")
            out_lines.append("SHANAYA_KNOWLEDGE_MIN_SIMILARITY=0.35")
            out_lines.append("SHANAYA_PERSONA_HISTORY_MESSAGES=4")
            env_test_file.write_text("\n".join(out_lines) + "\n")
            env_test_file.chmod(0o600)

            child_env = {
                **os.environ,
                "SHANAYA_ENV_FILE": str(env_test_file),
                "SHANAYA_TEST_ENV_FILE": str(env_test_file),
                "SHANAYA_RAG_E2E_ENV_FILE": str(env_test_file),
                "SHANAYA_RAG_E2E_MAILPIT_URL": mailpit_url,
                "SHANAYA_RAG_E2E_LLM_PROFILE": str(profile_path),
                "SHANAYA_MAILPIT_URL": mailpit_url,
                "SHANAYA_BROWSER_AI": "live",
                "SHANAYA_BROWSER_LLM_PROFILE": str(profile_path),
            }

            command = ["npx", "playwright", "test", "--config", "playwright.rag-multilingual.config.ts"]
            print("\nLaunching Playwright browser multilingual RAG acceptance test...")
            t0 = time.monotonic()
            proc = subprocess.run(command, cwd=ROOT, env=child_env, check=False)
            duration = time.monotonic() - t0
            print(f"\nPlaywright execution completed in {duration:.2f}s with exit code {proc.returncode}")

            if proc.returncode != 0:
                raise RuntimeError(f"Playwright test failed with exit code {proc.returncode}")

    except Exception as run_err:
        import traceback
        print("ERROR IN RUN TRY BLOCK:")
        traceback.print_exc()
        raise
    finally:
        if database.created:
            try:
                import asyncpg
                admin_conn = await asyncpg.connect(
                    user=values["SHANAYA_POSTGRES_USER"],
                    password=values["SHANAYA_POSTGRES_PASSWORD"],
                    database="postgres",
                    host=settings.db_host,
                    port=settings.db_port,
                )
                try:
                    await admin_conn.execute(
                        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = $1 AND pid <> pg_backend_pid();",
                        database.database_name,
                    )
                finally:
                    await admin_conn.close()
            except Exception:
                pass
            await database.drop(protected)
            print(f"Dropped disposable database {database.database_name} safely.")


def main():
    try:
        asyncio.run(run())
        sys.exit(0)
    except Exception as exc:
        print(f"Acceptance suite failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
