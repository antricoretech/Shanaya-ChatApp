"""Benchmark encrypted private memory semantic retrieval across 0, 10, 100, 250, and 1,000 memories."""

import asyncio
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
API_DIR = ROOT / "apps" / "api"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(API_DIR / "src"))

os.environ.setdefault("SHANAYA_ENV_FILE", os.path.expanduser("~/Library/Application Support/Shanaya/local-product/.env"))

from shanaya_api.core.settings import load_settings
from shanaya_api.core.resources import build_resources
from shanaya_api.knowledge.embeddings import HttpEmbeddingWorkerClient, EmbeddingVector
from shanaya_api.knowledge.models import VECTOR_DIMENSIONS
from shanaya_api.private_memory.crypto import encrypt, decrypt, encrypt_bytes
from shanaya_api.private_memory.semantic import _pack, _unpack, search_private_memories
from shanaya_api.db.models import PrivateMemory, PrivateMemoryEmbedding, User, UserPreferences, utcnow
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import create_async_engine

ARTIFACT_DIR = Path("/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265")

async def run_benchmark():
    settings = load_settings()
    engine = create_async_engine(settings.database_url)
    provider = HttpEmbeddingWorkerClient(settings.knowledge_embedding_worker_url)
    readiness = await provider.readiness()
    fingerprint = readiness.fingerprint_sha256

    # 1. Create dedicated benchmark user
    bench_uid = uuid4()
    now = utcnow()
    async with engine.begin() as conn:
        from sqlalchemy import text
        await conn.execute(
            text("""
            INSERT INTO users (id, email, email_normalized, display_name, password_hash, credential_version, status, email_verified_at, created_at, updated_at)
            VALUES (:id, :email, :email, 'Benchmark User', 'dummy', 1, 'active', :now, :now, :now)
            """),
            {"id": bench_uid, "email": f"bench_{bench_uid.hex[:8]}@example.com", "now": now},
        )
        await conn.execute(
            text("""
            INSERT INTO user_preferences (user_id, release_notifications, private_memory_enabled, private_memory_consent_at,
                                         private_memory_consent_version, private_memory_semantic_enabled,
                                         private_memory_semantic_consent_at, private_memory_semantic_consent_version,
                                         adult_intimacy_opt_in, automatic_memory_enabled)
            VALUES (:uid, true, true, :now, :pol, true, :now, :spol, false, true)
            """),
            {
                "uid": bench_uid,
                "now": now,
                "pol": settings.memory_policy_version,
                "spol": settings.memory_semantic_policy_version,
            },
        )

    # Base target vector: user's favorite book
    target_text = "My all-time favorite book is The God of Small Things by Arundhati Roy."
    target_vec_raw = await provider.embed_query(target_text, timeout_seconds=10.0)
    target_vec = EmbeddingVector.validate(target_vec_raw).values

    # Pre-generate some filler vectors by slight variations
    filler_texts = [
        "I enjoy drinking green tea every morning.",
        "I work in cybersecurity and software engineering.",
        "I prefer cool rainy weather and evening walks.",
        "My favorite holiday destination is Kyoto in autumn.",
        "I like reading classical Urdu poetry and ghazals.",
        "I prefer dark roast espresso without sugar.",
        "I listen to acoustic instrumental music when studying.",
        "I practice active mindfulness meditation before sleeping.",
        "I enjoy visiting historical architectural monuments.",
        "I dislike crowded noisy spaces during weekends.",
    ]
    filler_vecs = []
    for txt in filler_texts:
        v = await provider.embed_query(txt, timeout_seconds=10.0)
        filler_vecs.append((txt, EmbeddingVector.validate(v).values))

    scale_levels = [0, 10, 100, 250, 1000]
    benchmark_results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "vector_dimensions": 1024,
        "encryption": "Fernet AES-128-CBC with PKCS7 and HMAC-SHA256",
        "search_strategy": "Two-Step Scoped Candidate Scan (In-process dot product + Top-K entity fetch)",
        "levels": {},
    }

    print("================================================================================")
    print("ENCRYPTED PRIVATE MEMORY SCALABILITY BENCHMARK (0 to 1,000 MEMORIES)")
    print("================================================================================")

    current_count = 0

    for target_count in scale_levels:
        needed = target_count - current_count
        if needed > 0:
            print(f"\nSeeding {needed} encrypted memories (reaching {target_count})...")
            records_to_insert = []
            now = utcnow()
            for i in range(needed):
                idx = current_count + i
                mem_id = uuid4()
                # Memory #0 is the special target memory (oldest memory!)
                if idx == 0:
                    title = "Favorite Literature"
                    content = target_text
                    vec = target_vec
                else:
                    ftxt, fvec = filler_vecs[idx % len(filler_vecs)]
                    title = f"Personal Note {idx}"
                    content = f"{ftxt} (Note sequence {idx})"
                    vec = fvec

                enc_title = encrypt(settings, title)
                enc_content = encrypt(settings, content)
                enc_vec = encrypt_bytes(settings, _pack(vec))
                records_to_insert.append({
                    "id": mem_id,
                    "owner_id": bench_uid,
                    "title": enc_title,
                    "content": enc_content,
                    "category": "preference",
                    "origin": "user_authored",
                    "vec": enc_vec,
                    "now": now,
                })

            # Bulk insert in batches of 100
            async with engine.begin() as conn:
                for b_start in range(0, len(records_to_insert), 100):
                    batch = records_to_insert[b_start:b_start + 100]
                    from sqlalchemy import text
                    for r in batch:
                        await conn.execute(
                            text("""
                            INSERT INTO private_memories (id, owner_id, encrypted_title, encrypted_content, category, origin, created_at, updated_at)
                            VALUES (:id, :owner_id, :title, :content, :category, :origin, :now, :now)
                            """),
                            {"id": r["id"], "owner_id": r["owner_id"], "title": r["title"], "content": r["content"], "category": r["category"], "origin": r["origin"], "now": r["now"]},
                        )
                        await conn.execute(
                            text("""
                            INSERT INTO private_memory_embeddings (memory_id, owner_id, embedding_version, embedding_fingerprint, encrypted_vector, dimensions, created_at)
                            VALUES (:id, :owner_id, :ver, :fp, :vec, :dim, :now)
                            """),
                            {"id": r["id"], "owner_id": r["owner_id"], "ver": settings.private_memory_embedding_version, "fp": fingerprint, "vec": r["vec"], "dim": 1024, "now": r["now"]},
                        )
            current_count = target_count

        # Run Search Benchmark
        print(f"Executing search against {target_count} encrypted memories...")
        query = "Which book do I love reading the most?"
        
        # Measure search latency
        latencies = []
        retrieved_items = []
        for _ in range(3):  # 3 iterations for stable average
            t0 = time.perf_counter()
            from sqlalchemy.ext.asyncio import AsyncSession
            async with AsyncSession(engine) as session:
                results = await search_private_memories(
                    session, settings, provider, bench_uid, query, limit=3
                )
            t_ms = round((time.perf_counter() - t0) * 1000, 2)
            latencies.append(t_ms)
            retrieved_items = results

        avg_latency = round(sum(latencies) / len(latencies), 2)
        top_match_title = retrieved_items[0]["memory"]["title"] if retrieved_items else None
        top_match_sim = round(retrieved_items[0]["similarity"], 4) if retrieved_items else None
        
        # Verify correctness: for count >= 10, the oldest target memory (#0) MUST be recalled with high score
        recalled_target = False
        if target_count > 0:
            recalled_target = any("The God of Small Things" in item["memory"]["content"] for item in retrieved_items)
            print(f"  Level {target_count} memories -> Latency: {avg_latency} ms | Top similarity: {top_match_sim} | Target recalled: {recalled_target}")
        else:
            print(f"  Level 0 memories -> Latency: {avg_latency} ms | Results count: {len(retrieved_items)}")

        benchmark_results["levels"][str(target_count)] = {
            "total_memories": target_count,
            "query": query,
            "latency_ms": avg_latency,
            "results_count": len(retrieved_items),
            "top_match_title": top_match_title,
            "top_match_similarity": top_match_sim,
            "target_recalled_correctly": recalled_target if target_count > 0 else True,
        }

    # Clean up benchmark user
    print("\nCleaning up benchmark user...")
    async with engine.begin() as conn:
        from sqlalchemy import text
        await conn.execute(text("DELETE FROM private_memory_embeddings WHERE owner_id = :uid"), {"uid": bench_uid})
        await conn.execute(text("DELETE FROM private_memories WHERE owner_id = :uid"), {"uid": bench_uid})
        await conn.execute(text("DELETE FROM user_preferences WHERE user_id = :uid"), {"uid": bench_uid})
        await conn.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": bench_uid})

    out_file = ARTIFACT_DIR / "encrypted_memory_scaling_benchmark.json"
    out_file.write_text(json.dumps(benchmark_results, indent=2))
    print(f"\nAll benchmark results saved to {out_file}")
    await provider.close()
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(run_benchmark())
