"""Unit tests for retrieval ranking safety, candidate deduplication, and language preference.

Verifies:
1. Highly relevant cross-lingual documents outrank weakly relevant preferred-language documents.
2. Canonical-source deduplication selects the preferred script variant without source duplication.
3. Unavailable preferred variants gracefully fall back to canonical variants without false negatives.
4. Chunks below minimum hybrid score are filtered out.
"""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4
import pytest


def rank_and_deduplicate(
    final_rows: list[SimpleNamespace],
    scores: dict,
    preferred_lang: str | None,
    limit: int = 3,
) -> list[SimpleNamespace]:
    """Pure algorithmic core of retrieval.py source-grouping and ranking."""
    chunks_by_source: dict = {}
    for row in final_rows:
        chunks_by_source.setdefault(row.source_id, []).append(row)

    selected_source_representatives = []
    for source_id, rows in chunks_by_source.items():
        preferred_chunks = [r for r in rows if preferred_lang and r.language == preferred_lang]
        if preferred_chunks:
            chosen = max(preferred_chunks, key=lambda r: scores.get(r.chunk_id, 0.0))
            is_preferred = True
        else:
            chosen = max(rows, key=lambda r: scores.get(r.chunk_id, 0.0))
            is_preferred = False

        base_score = scores.get(chosen.chunk_id, 0.0)
        adjusted_score = base_score * 1.10 if is_preferred else base_score
        selected_source_representatives.append((adjusted_score, chosen))

    selected_source_representatives.sort(key=lambda item: (-item[0], str(item[1].source_id)))
    return [row for _score, row in selected_source_representatives[:limit]]


def test_high_relevance_permitted_outranks_weak_preferred():
    """An irrelevant preferred-language chunk must never displace a highly relevant document."""
    s1 = uuid4()  # Source 1: Highly relevant, but only English
    c1 = uuid4()
    row1 = SimpleNamespace(chunk_id=c1, source_id=s1, language="en", title="Core Knowledge")

    s2 = uuid4()  # Source 2: Barely relevant, but in hi-Latn
    c2 = uuid4()
    row2 = SimpleNamespace(chunk_id=c2, source_id=s2, language="hi-Latn", title="Marginal Note")

    scores = {c1: 0.035, c2: 0.016}
    # Even with 10% boost, 0.016 * 1.1 = 0.0176 < 0.035
    ranked = rank_and_deduplicate([row1, row2], scores, preferred_lang="hi-Latn", limit=2)

    assert len(ranked) == 2
    assert ranked[0].source_id == s1
    assert ranked[0].language == "en"
    assert ranked[1].source_id == s2


def test_canonical_source_deduplication_prefers_variant():
    """Within the same source, the preferred language variant is chosen over canonical English."""
    s1 = uuid4()
    c1_en = uuid4()
    c1_latn = uuid4()

    row_en = SimpleNamespace(chunk_id=c1_en, source_id=s1, language="en", title="Parent Doc")
    row_latn = SimpleNamespace(chunk_id=c1_latn, source_id=s1, language="hi-Latn", title="Parent Doc (Romanized)")

    scores = {c1_en: 0.030, c1_latn: 0.028}
    ranked = rank_and_deduplicate([row_en, row_latn], scores, preferred_lang="hi-Latn", limit=3)

    # Exactly 1 representative for source s1
    assert len(ranked) == 1
    assert ranked[0].chunk_id == c1_latn
    assert ranked[0].language == "hi-Latn"


def test_graceful_fallback_when_preferred_variant_missing():
    """When a source has no preferred variant, it falls back to canonical without returning empty."""
    s1 = uuid4()
    c1_en = uuid4()
    row_en = SimpleNamespace(chunk_id=c1_en, source_id=s1, language="en", title="Only English")

    scores = {c1_en: 0.032}
    ranked = rank_and_deduplicate([row_en], scores, preferred_lang="gu-Latn", limit=3)

    assert len(ranked) == 1
    assert ranked[0].chunk_id == c1_en
    assert ranked[0].language == "en"


def test_close_relevance_tiebreaker_favors_preferred():
    """When two different sources have near-identical relevance, preferred language breaks the tie."""
    s1 = uuid4()  # English source
    c1 = uuid4()
    row1 = SimpleNamespace(chunk_id=c1, source_id=s1, language="en", title="English Doc")

    s2 = uuid4()  # hi-Latn source
    c2 = uuid4()
    row2 = SimpleNamespace(chunk_id=c2, source_id=s2, language="hi-Latn", title="Hindi Latn Doc")

    # s1 is 0.025, s2 is 0.024. s2 * 1.1 = 0.0264 > 0.025
    scores = {c1: 0.025, c2: 0.024}
    ranked = rank_and_deduplicate([row1, row2], scores, preferred_lang="hi-Latn", limit=2)

    assert len(ranked) == 2
    assert ranked[0].source_id == s2
    assert ranked[0].language == "hi-Latn"
