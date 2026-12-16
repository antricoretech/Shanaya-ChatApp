"""Opt-in local semantic search for manually authored private notes.

The CPU worker is a loopback dependency. Vectors are encrypted before database
storage and compared only after selecting rows for the authenticated owner.
This module is not connected to chat or the global knowledge/RAG pipeline.
"""
import math
import struct
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select

from shanaya_api.core.errors import ApiError
from shanaya_api.core.settings import Settings
from shanaya_api.db.models import PrivateMemory, PrivateMemoryEmbedding
from shanaya_api.knowledge.embeddings import EmbeddingVector
from shanaya_api.knowledge.models import VECTOR_DIMENSIONS
from shanaya_api.private_memory.crypto import decrypt, decrypt_bytes, encrypt_bytes

PINNED_MODEL_REVISION = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
PINNED_MODEL_VERSION = f"qwen3-embedding-0.6b-{PINNED_MODEL_REVISION[:8]}-cpu"
MAX_MEMORY_NOTES = 1000
MAX_SEARCH_RESULTS = 5
MINIMUM_COSINE_SIMILARITY = 0.35  # Provisional; feature stays off pending quality review.


def _enabled(settings: Settings) -> bool:
    return bool(
        settings.private_memory_semantic_enabled
        and settings.private_memory_enabled
        and settings.private_memory_privacy_gate_approved
        and settings.memory_encryption_key is not None
    )


async def _worker_fingerprint(settings: Settings, provider) -> str:
    if not _enabled(settings) or provider is None:
        raise ApiError(503, "memory_search_unavailable", "Private semantic search is unavailable.")
    try:
        readiness = await provider.readiness()
        identity = readiness.identity or {}
        runtime = identity.get("runtime_config") or {}
        valid = (
            readiness.ready
            and readiness.version == settings.private_memory_embedding_version == PINNED_MODEL_VERSION
            and readiness.dimensions == VECTOR_DIMENSIONS
            and identity.get("provider") == "qwen3-local"
            and identity.get("model_name") == "Qwen3-Embedding-0.6B"
            and identity.get("model_revision") == PINNED_MODEL_REVISION
            and runtime.get("device") == "cpu"
            and isinstance(readiness.fingerprint_sha256, str)
            and len(readiness.fingerprint_sha256) == 64
        )
    except Exception:
        valid = False
    if not valid:
        raise ApiError(503, "memory_search_unavailable", "The approved local embedding worker is unavailable.")
    return readiness.fingerprint_sha256


def _pack(values: Sequence[float]) -> bytes:
    vector = EmbeddingVector.validate(values)
    return struct.pack(f"<{VECTOR_DIMENSIONS}f", *vector.values)


def _unpack(settings: Settings, value: str) -> tuple[float, ...]:
    payload = decrypt_bytes(settings, value)
    if len(payload) != VECTOR_DIMENSIONS * 4:
        raise ApiError(503, "memory_unavailable", "Saved private memory could not be read with the configured key.")
    try:
        return EmbeddingVector.validate(struct.unpack(f"<{VECTOR_DIMENSIONS}f", payload)).values
    except (ValueError, struct.error):
        raise ApiError(503, "memory_unavailable", "Saved private memory could not be read with the configured key.") from None


async def embedding_for_note(settings: Settings, provider, title: str, content: str):
    fingerprint = await _worker_fingerprint(settings, provider)
    try:
        vectors = await provider.embed_documents(
            [f"{title.strip()}\n{content.strip()}"],
            timeout_seconds=settings.knowledge_embedding_timeout_seconds,
        )
        if len(vectors) != 1:
            raise ValueError("embedding_count_mismatch")
        vector = _pack(vectors[0])
    except Exception:
        raise ApiError(503, "memory_search_unavailable", "The approved local embedding worker is unavailable.") from None
    return {
        "embedding_version": settings.private_memory_embedding_version,
        "embedding_fingerprint": fingerprint,
        "encrypted_vector": encrypt_bytes(settings, vector),
        "dimensions": VECTOR_DIMENSIONS,
    }


async def embeddings_for_notes(settings: Settings, provider, notes):
    """Embed a bounded local consent batch without holding database transactions."""
    fingerprint = await _worker_fingerprint(settings, provider)
    values = {}
    try:
        items = list(notes)
        for offset in range(0, len(items), 4):
            batch = items[offset:offset + 4]
            texts = [f"{item['title'].strip()}\n{item['content'].strip()}" for item in batch]
            vectors = await provider.embed_documents(
                texts, timeout_seconds=settings.knowledge_embedding_timeout_seconds,
            )
            if len(vectors) != len(batch):
                raise ValueError("embedding_count_mismatch")
            for item, vector in zip(batch, vectors, strict=True):
                values[item["id"]] = {
                    "embedding_version": settings.private_memory_embedding_version,
                    "embedding_fingerprint": fingerprint,
                    "encrypted_vector": encrypt_bytes(settings, _pack(vector)),
                    "dimensions": VECTOR_DIMENSIONS,
                }
    except ApiError:
        raise
    except Exception:
        raise ApiError(503, "memory_search_unavailable", "The approved local embedding worker is unavailable.") from None
    return values


async def search_private_memories(
    db, settings: Settings, provider, owner_id: UUID, query: str, limit: int,
):
    fingerprint = await _worker_fingerprint(settings, provider)
    try:
        query_vectors = await provider.embed_query(
            query.strip(), timeout_seconds=settings.knowledge_embedding_timeout_seconds
        )
        query_vector = EmbeddingVector.validate(query_vectors).values
    except Exception:
        raise ApiError(503, "memory_search_unavailable", "The approved local embedding worker is unavailable.") from None

    statement = (
        select(
            PrivateMemoryEmbedding.memory_id,
            PrivateMemoryEmbedding.encrypted_vector,
            PrivateMemoryEmbedding.embedding_fingerprint,
        )
        .where(
            PrivateMemoryEmbedding.owner_id == owner_id,
            PrivateMemoryEmbedding.embedding_version == settings.private_memory_embedding_version,
        )
        .limit(MAX_MEMORY_NOTES)
    )
    rows = (await db.execute(statement)).all()
    if not rows:
        return []

    scored_candidates = []
    for memory_id, enc_vec, emb_fp in rows:
        if emb_fp != fingerprint:
            raise ApiError(503, "memory_search_unavailable", "Private memory embeddings need a local reindex.")
        vector = _unpack(settings, enc_vec)
        score = sum(left * right for left, right in zip(query_vector, vector, strict=True))
        if not math.isfinite(score):
            continue
        if score >= MINIMUM_COSINE_SIMILARITY:
            scored_candidates.append((score, memory_id))

    if not scored_candidates:
        return []

    scored_candidates.sort(key=lambda item: (-item[0], str(item[1])))
    top_candidates = scored_candidates[: max(1, min(limit, MAX_SEARCH_RESULTS))]
    top_ids = [item[1] for item in top_candidates]
    score_map = {item[1]: item[0] for item in top_candidates}

    mem_statement = (
        select(PrivateMemory)
        .where(
            PrivateMemory.owner_id == owner_id,
            PrivateMemory.id.in_(top_ids),
        )
    )
    mem_rows = (await db.scalars(mem_statement)).all()
    mem_dict = {m.id: m for m in mem_rows}

    results = []
    for mid in top_ids:
        mem = mem_dict.get(mid)
        if mem:
            results.append({
                "memory": {
                    "id": mem.id,
                    "title": decrypt(settings, mem.encrypted_title),
                    "content": decrypt(settings, mem.encrypted_content),
                    "category": mem.category,
                    "origin": mem.origin,
                    "created_at": mem.created_at,
                    "updated_at": mem.updated_at,
                },
                "similarity": max(-1.0, min(1.0, score_map[mid])),
            })
    return results
