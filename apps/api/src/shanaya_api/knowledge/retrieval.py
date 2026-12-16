"""Exact vector + PostgreSQL lexical candidates with pre-fusion eligibility."""

from dataclasses import dataclass
import asyncio
import sys
import logging
from time import monotonic
from typing import Any
from uuid import UUID

from sqlalchemy import bindparam, text
from pgvector.sqlalchemy import Vector

from shanaya_api.knowledge.embeddings import EmbeddingProvider, EmbeddingVector
from shanaya_api.knowledge.policy import should_retrieve

logger = logging.getLogger("shanaya_api.knowledge")
RRF_K = 60


@dataclass(frozen=True)
class RetrievedPassage:
    chunk_id: UUID
    revision_id: UUID
    chunk_sha256: str
    source_id: UUID
    content: str
    source_title: str
    author_or_publisher: str
    provenance_uri: str
    original_edition: str | None
    translator: str | None
    language: str
    category: str
    content_type: str
    vector_similarity: float | None
    lexical_score: float | None
    hybrid_score: float


@dataclass(frozen=True)
class RetrievalOutcome:
    passages: tuple[RetrievedPassage, ...]
    elapsed_seconds: float
    reason: str
    embedding_version: str | None = None
    embedding_seconds: float = 0.0
    database_seconds: float = 0.0
    embedding_fingerprint: str | None = None


async def retrieve(
    resources,
    settings,
    provider: EmbeddingProvider | None,
    query: str,
    *,
    language: str | None = None,
    script: str | None = None,
    category: str | None = None,
) -> RetrievalOutcome:
    started = monotonic()
    if not settings.knowledge_rag_enabled:
        return RetrievalOutcome((), monotonic() - started, "disabled")
    if not should_retrieve(query):
        return RetrievalOutcome((), monotonic() - started, "not_knowledge_intent")
    if provider is None:
        return await _lexical_fallback_retrieve(resources, settings, query, category=category, started=started)
    try:
        readiness_fn = getattr(provider, "readiness", None)
        if readiness_fn is None:
            if provider.version != settings.knowledge_embedding_version:
                return RetrievalOutcome((), monotonic() - started, "embedding_provider_unavailable")
            expected_fingerprint = None
        else:
            readiness = await asyncio.wait_for(
                readiness_fn(), timeout=settings.knowledge_embedding_timeout_seconds
            )
            if (
                not readiness.ready
                or readiness.version != settings.knowledge_embedding_version
                or readiness.dimensions != 1024
                or not readiness.fingerprint_sha256
            ):
                return RetrievalOutcome((), monotonic() - started, "embedding_worker_unavailable")
            expected_fingerprint = readiness.fingerprint_sha256
            async with resources.sessions() as db:
                active = (await db.execute(text("""
                    SELECT fingerprint_sha256, dimensions, normalization, similarity_metric
                    FROM knowledge_active_embedding_versions
                    WHERE version = :version
                """), {"version": settings.knowledge_embedding_version})).first()
            if (
                active is None
                or active.fingerprint_sha256 != expected_fingerprint
                or active.dimensions != 1024
                or active.normalization != "l2"
                or active.similarity_metric != "cosine"
            ):
                return RetrievalOutcome((), monotonic() - started, "embedding_identity_mismatch")
        embedding_started = monotonic()
        vector = EmbeddingVector.validate(await asyncio.wait_for(
            provider.embed_query(query, timeout_seconds=settings.knowledge_embedding_timeout_seconds),
            timeout=settings.knowledge_embedding_timeout_seconds,
        ))
        embedding_seconds = monotonic() - embedding_started
    except Exception:
        logger.info("knowledge_retrieval_fallback", extra={"reason": "embedding_failed"})
        return RetrievalOutcome((), monotonic() - started, "embedding_failed", provider.version)

    # Determine preferred language and eligible fallback languages
    preferred_lang = language
    if language == "hi-Latn" or (language == "hi" and script == "latin"):
        preferred_lang = "hi-Latn"
        eligible_languages: tuple[str, ...] | None = ("hi-Latn", "hi", "mul")
    elif language == "gu-Latn" or (language == "gu" and script == "latin"):
        preferred_lang = "gu-Latn"
        eligible_languages = ("gu-Latn", "gu", "mul")
    elif language == "hi":
        eligible_languages = ("hi", "mul")
    elif language == "gu":
        eligible_languages = ("gu", "mul")
    elif language == "hinglish":
        eligible_languages = ("hinglish", "en", "mul")
    elif language == "en":
        eligible_languages = ("en", "mul")
    elif language is not None:
        eligible_languages = (language, "mul", "en")
    else:
        eligible_languages = None

    # Both candidate queries read only the security-barrier view of published,
    # active, rights-cleared material. Version/category/language/relevance
    # predicates are inside each query before RRF is calculated.
    if eligible_languages is not None:
        lang_filter = "AND (language IN :eligible_languages)"
    else:
        lang_filter = ""

    common = f"""
      FROM knowledge_published_chunks
      WHERE embedding_version = :version
        {lang_filter}
        AND (CAST(:category AS text) IS NULL OR category = :category)
    """

    vector_binds = [bindparam("query_vector", type_=Vector(1024))]
    lexical_binds = []
    if eligible_languages is not None:
        vector_binds.append(bindparam("eligible_languages", expanding=True))
        lexical_binds.append(bindparam("eligible_languages", expanding=True))

    vector_sql = text("""
      SELECT chunk_id, 1 - (embedding <=> :query_vector) AS similarity
    """ + common + """
        AND 1 - (embedding <=> :query_vector) >= :minimum_similarity
      ORDER BY embedding <=> :query_vector
      LIMIT :candidate_limit
    """).bindparams(*vector_binds)

    lexical_sql = text("""
      SELECT chunk_id, ts_rank_cd(search_vector, websearch_to_tsquery('simple', :query)) AS lexical_score
    """ + common + """
        AND search_vector @@ websearch_to_tsquery('simple', :query)
      ORDER BY lexical_score DESC
      LIMIT :candidate_limit
    """).bindparams(*lexical_binds) if lexical_binds else text("""
      SELECT chunk_id, ts_rank_cd(search_vector, websearch_to_tsquery('simple', :query)) AS lexical_score
    """ + common + """
        AND search_vector @@ websearch_to_tsquery('simple', :query)
      ORDER BY lexical_score DESC
      LIMIT :candidate_limit
    """)

    params: dict[str, Any] = {
        "version": provider.version,
        "category": category,
        "candidate_limit": settings.knowledge_candidate_limit,
        "minimum_similarity": settings.knowledge_min_similarity,
    }
    if eligible_languages is not None:
        params["eligible_languages"] = list(eligible_languages)

    database_started = monotonic()
    vector_vals = list(vector.values)
    async with resources.sessions() as db:
        vector_rows = (await db.execute(vector_sql, {**params, "query_vector": vector_vals})).all()
        lexical_rows = (await db.execute(lexical_sql, {**params, "query": query})).all()
        ranks: dict[UUID, dict[str, float]] = {}
        for rank, row in enumerate(vector_rows, 1):
            ranks.setdefault(row.chunk_id, {})["vector_rank"] = rank
            ranks[row.chunk_id]["similarity"] = float(row.similarity)
        for rank, row in enumerate(lexical_rows, 1):
            ranks.setdefault(row.chunk_id, {})["lexical_rank"] = rank
            ranks[row.chunk_id]["lexical_score"] = float(row.lexical_score)
        scores = {
            chunk_id: (
                (1.0 / (RRF_K + values["vector_rank"]) if "vector_rank" in values else 0)
                + (1.0 / (RRF_K + values["lexical_rank"]) if "lexical_rank" in values else 0)
            )
            for chunk_id, values in ranks.items()
        }
        candidate_ids = [
            chunk_id for chunk_id, score in sorted(scores.items(), key=lambda item: (-item[1], str(item[0])))
            if score >= settings.knowledge_min_hybrid_score
        ][: settings.knowledge_candidate_limit]
        if not candidate_ids:
            return RetrievalOutcome((), monotonic() - started, "no_relevant_results", provider.version)

        # Revalidation: candidate IDs are joined again against the same
        # publication/rights/active-version view immediately before assembly.
        final_binds = [bindparam("chunk_ids", expanding=True)]
        if eligible_languages is not None:
            final_binds.append(bindparam("eligible_languages", expanding=True))

        final_sql = text("""
          SELECT chunk_id, revision_id, chunk_sha256, chunk_content, source_id, source_title,
                 author_or_publisher, provenance_uri, original_edition, translator,
                 language, category, content_type
          FROM knowledge_published_chunks
          WHERE embedding_version = :version AND chunk_id IN :chunk_ids
            """ + lang_filter + """
            AND (CAST(:category AS text) IS NULL OR category = :category)
        """).bindparams(*final_binds)
        final_rows = (await db.execute(final_sql, {
            **params,
            "chunk_ids": candidate_ids,
        })).all()

    if not final_rows:
        return RetrievalOutcome((), monotonic() - started, "eligibility_revalidation_removed_all", provider.version)

    # Group candidate chunks by canonical source_id to perform source deduplication
    # and select the best eligible variant per source.
    chunks_by_source: dict[UUID, list[Any]] = {}
    for row in final_rows:
        chunks_by_source.setdefault(row.source_id, []).append(row)

    # For each source, choose the best representative chunk:
    # 1. Prefer a chunk whose language matches preferred_lang.
    # 2. Otherwise prefer the chunk with the highest hybrid score.
    selected_source_representatives: list[tuple[float, Any]] = []
    for source_id, rows in chunks_by_source.items():
        preferred_chunks = [r for r in rows if preferred_lang and r.language == preferred_lang]
        if preferred_chunks:
            chosen = max(preferred_chunks, key=lambda r: scores.get(r.chunk_id, 0.0))
            is_preferred = True
        else:
            chosen = max(rows, key=lambda r: scores.get(r.chunk_id, 0.0))
            is_preferred = False

        base_score = scores.get(chosen.chunk_id, 0.0)
        # Apply a modest preference bonus (10%) among relevant candidates without
        # allowing irrelevant passages to outrank genuinely relevant content.
        adjusted_score = base_score * 1.10 if is_preferred else base_score
        selected_source_representatives.append((adjusted_score, chosen))

    # Rank sources by adjusted relevance score
    selected_source_representatives.sort(key=lambda item: (-item[0], str(item[1].source_id)))

    passages_list = []
    for _score, row in selected_source_representatives[: settings.knowledge_retrieval_limit]:
        passages_list.append(
            RetrievedPassage(
                chunk_id=row.chunk_id,
                revision_id=row.revision_id,
                chunk_sha256=row.chunk_sha256,
                source_id=row.source_id,
                content=row.chunk_content,
                source_title=row.source_title,
                author_or_publisher=row.author_or_publisher,
                provenance_uri=row.provenance_uri,
                original_edition=row.original_edition,
                translator=row.translator,
                language=row.language,
                category=row.category,
                content_type=row.content_type,
                vector_similarity=ranks.get(row.chunk_id, {}).get("similarity"),
                lexical_score=ranks.get(row.chunk_id, {}).get("lexical_score"),
                hybrid_score=scores.get(row.chunk_id, 0.0),
            )
        )
    passages = tuple(passages_list)
    reason = "results" if passages else "eligibility_revalidation_removed_all"
    return RetrievalOutcome(
        passages, monotonic() - started, reason, provider.version,
        embedding_seconds=embedding_seconds,
        database_seconds=monotonic() - database_started,
        embedding_fingerprint=expected_fingerprint,
    )


async def _lexical_fallback_retrieve(
    resources,
    settings,
    query: str,
    *,
    category: str | None = None,
    started: float = 0.0,
) -> RetrievalOutcome:
    """PostgreSQL full-text search fallback when the local CPU embedding worker is offline."""
    import re
    words = [w for w in re.findall(r"[A-Za-z0-9]{3,}", query or "") if w.lower() not in {
        "the", "and", "for", "with", "you", "are", "that", "this", "what", "how",
        "can", "will", "just", "some", "more", "like", "have", "from", "your", "about",
        "tell", "know", "please", "shanaya", "kya", "hai", "hain", "aur", "tum",
    }]
    if not words:
        return RetrievalOutcome((), monotonic() - started, "no_relevant_results")
    or_query = " | ".join(words[:10])
    sql = text("""
        SELECT DISTINCT ON (source_id)
               chunk_id, revision_id, chunk_sha256, chunk_content, source_id, source_title,
               author_or_publisher, provenance_uri, original_edition, translator,
               language, category, content_type,
               ts_rank_cd(search_vector, to_tsquery('simple', :or_query)) AS lexical_score
        FROM knowledge_published_chunks
        WHERE search_vector @@ to_tsquery('simple', :or_query)
          AND (CAST(:category AS text) IS NULL OR category = :category)
        ORDER BY source_id, lexical_score DESC
    """)
    db_started = monotonic()
    async with resources.sessions() as db:
        rows = (await db.execute(sql, {"or_query": or_query, "category": category})).all()
    db_elapsed = monotonic() - db_started
    if not rows:
        return RetrievalOutcome((), monotonic() - started, "no_relevant_results", database_seconds=db_elapsed)
    sorted_rows = sorted(rows, key=lambda r: float(r.lexical_score or 0.0), reverse=True)[: settings.knowledge_retrieval_limit]
    passages = tuple(
        RetrievedPassage(
            chunk_id=row.chunk_id,
            revision_id=row.revision_id,
            chunk_sha256=row.chunk_sha256,
            source_id=row.source_id,
            content=row.chunk_content,
            source_title=row.source_title,
            author_or_publisher=row.author_or_publisher,
            provenance_uri=row.provenance_uri,
            original_edition=row.original_edition,
            translator=row.translator,
            language=row.language,
            category=row.category,
            content_type=row.content_type,
            vector_similarity=None,
            lexical_score=float(row.lexical_score or 0.0),
            hybrid_score=float(row.lexical_score or 0.0),
        )
        for row in sorted_rows
    )
    return RetrievalOutcome(passages, monotonic() - started, "lexical_fallback", database_seconds=db_elapsed)


async def retrieve_snapshot(resources, snapshot: dict) -> RetrievalOutcome:
    """Rehydrate exactly the saved references, failing closed on any revocation."""
    started = monotonic()
    selected = snapshot.get("selected") if isinstance(snapshot, dict) else None
    version = snapshot.get("embedding_version") if isinstance(snapshot, dict) else None
    if (not isinstance(selected, list)
            or (selected and not isinstance(version, str))
            or (version is not None and not isinstance(version, str))):
        return RetrievalOutcome((), monotonic() - started, "snapshot_invalid")
    if not selected:
        return RetrievalOutcome((), monotonic() - started, "snapshot_replayed", version)
    identifiers = []
    expected = {}
    try:
        for item in selected:
            chunk_id = UUID(item["chunk_id"])
            expected[chunk_id] = item
            identifiers.append(chunk_id)
    except (KeyError, TypeError, ValueError):
        return RetrievalOutcome((), monotonic() - started, "snapshot_invalid", version)
    if snapshot.get("embedding_fingerprint") is not None:
        async with resources.sessions() as db:
            active = (await db.execute(text("""
                SELECT fingerprint_sha256 FROM knowledge_active_embedding_versions
                WHERE version=:version
            """), {"version": version})).first()
        if active is None or active.fingerprint_sha256 != snapshot.get("embedding_fingerprint"):
            return RetrievalOutcome((), monotonic() - started, "snapshot_invalidated", version)
    async with resources.sessions() as db:
        rows = (await db.execute(text("""
            SELECT chunk_id, revision_id, chunk_sha256, chunk_content, source_id,
                   source_title, author_or_publisher, provenance_uri,
                   original_edition, translator, language, category, content_type,
                   embedding_version
            FROM knowledge_published_chunks
            WHERE embedding_version=:version AND chunk_id IN :chunk_ids
        """).bindparams(bindparam("chunk_ids", expanding=True)), {
            "version": version, "chunk_ids": identifiers,
        })).all()
    by_id = {row.chunk_id: row for row in rows}
    if len(by_id) != len(expected):
        return RetrievalOutcome((), monotonic() - started, "snapshot_invalidated", version)
    passages = []
    for chunk_id in identifiers:
        row = by_id.get(chunk_id)
        ref = expected[chunk_id]
        if (row is None or str(row.revision_id) != ref.get("revision_id")
                or row.chunk_sha256 != ref.get("chunk_sha256")
                or str(row.source_id) != ref.get("source_id")):
            return RetrievalOutcome((), monotonic() - started, "snapshot_invalidated", version)
        passages.append(RetrievedPassage(
            chunk_id=row.chunk_id, revision_id=row.revision_id,
            chunk_sha256=row.chunk_sha256, source_id=row.source_id,
            content=row.chunk_content, source_title=row.source_title,
            author_or_publisher=row.author_or_publisher, provenance_uri=row.provenance_uri,
            original_edition=row.original_edition, translator=row.translator,
            language=row.language, category=row.category, content_type=row.content_type,
            vector_similarity=None, lexical_score=None,
            hybrid_score=float(ref.get("hybrid_score", 0.0)),
        ))
    return RetrievalOutcome(tuple(passages), monotonic() - started, "snapshot_replayed", version)
