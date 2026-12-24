"""Context-aware ranked memory recall and retrieval diagnostics."""
from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import MemoryRetrievalDiagnostic, PrivateMemory, utcnow
from shanaya_api.private_memory.crypto import decrypt

logger = logging.getLogger("shanaya_api.private_memory.recall")


def _keyword_overlap(query: str, title: str, content: str) -> float:
    q_tokens = {t for t in query.lower().split() if len(t) > 2}
    if not q_tokens:
        return 0.0
    doc_tokens = set(f"{title} {content}".lower().split())
    hits = len(q_tokens & doc_tokens)
    return min(1.0, hits / max(1, min(len(q_tokens), 5)))


def _score_memory(
    *,
    query_text: str,
    title: str,
    content: str,
    importance: float,
    updated_at: datetime,
    memory_type: str,
    event_at: datetime | None,
    semantic_sim: float | None,
    now: datetime,
) -> float:
    relevance = semantic_sim if semantic_sim is not None else _keyword_overlap(query_text, title, content)
    age_days = max(0.0, (now - updated_at).total_seconds() / 86400.0)
    recency = math.exp(-age_days / 30.0)
    timing_boost = 0.0
    if memory_type == "short_term" and event_at is not None:
        hours_away = abs((event_at - now).total_seconds()) / 3600.0
        if hours_away <= 48.0:
            timing_boost = 0.35 * (1.0 - (hours_away / 48.0))
    return round((relevance * 0.45) + (importance * 0.30) + (recency * 0.25) + timing_boost, 4)


async def recall_ranked_memories(
    db,
    settings: Settings,
    provider: Any,
    owner_id: UUID,
    query_text: str,
    *,
    conversation_id: UUID | None = None,
    generation_id: UUID | None = None,
    semantic_enabled: bool = False,
    limit: int = 4,
) -> tuple[tuple[dict[str, Any], ...], dict[str, Any]]:
    """Recall top-ranked non-expired memories with graceful fallback and diagnostics."""
    t0 = time.monotonic()
    now = utcnow()
    strategy = "ranked_recency"
    degraded_reason: str | None = None
    semantic_scores: dict[str, float] = {}

    if semantic_enabled:
        if provider is not None:
            try:
                from shanaya_api.private_memory.semantic import search_private_memories

                sem_results = await search_private_memories(
                    db, settings, provider, owner_id, query_text, limit=max(limit, 5)
                )
                strategy = "semantic"
                for r in sem_results:
                    mem = r.get("memory") or {}
                    if mem.get("id"):
                        semantic_scores[str(mem["id"])] = float(r.get("similarity") or 0.0)
            except Exception as exc:
                strategy = "fallback_recency"
                degraded_reason = f"semantic_error:{type(exc).__name__}"
                logger.warning("memory_semantic_fallback", extra={"error": str(exc)})
        else:
            strategy = "fallback_recency"
            degraded_reason = "embedding_provider_unavailable"

    stmt = (
        select(PrivateMemory)
        .where(
            PrivateMemory.owner_id == owner_id,
            (PrivateMemory.expires_at.is_(None)) | (PrivateMemory.expires_at > now),
        )
        .order_by(PrivateMemory.updated_at.desc())
        .limit(25)
    )
    rows = (await db.scalars(stmt)).all()

    scored: list[tuple[float, dict[str, Any], PrivateMemory]] = []
    for row in rows:
        try:
            title = decrypt(settings, row.encrypted_title)
            content = decrypt(settings, row.encrypted_content)
        except Exception:
            continue
        m_type = row.memory_type if isinstance(getattr(row, "memory_type", None), str) else "long_term"
        raw_imp = getattr(row, "importance", None)
        imp = float(raw_imp) if isinstance(raw_imp, (int, float)) else 0.7
        raw_ev = getattr(row, "event_at", None)
        ev_at = raw_ev if isinstance(raw_ev, datetime) else None
        raw_exp = getattr(row, "expires_at", None)
        exp_at = raw_exp if isinstance(raw_exp, datetime) else None
        raw_upd = getattr(row, "updated_at", None)
        upd_at = raw_upd if isinstance(raw_upd, datetime) else now
        if upd_at.tzinfo is None:
            upd_at = upd_at.replace(tzinfo=timezone.utc)
        if ev_at is not None and ev_at.tzinfo is None:
            ev_at = ev_at.replace(tzinfo=timezone.utc)

        score = _score_memory(
            query_text=query_text,
            title=title,
            content=content,
            importance=imp,
            updated_at=upd_at,
            memory_type=m_type,
            event_at=ev_at,
            semantic_sim=semantic_scores.get(str(row.id)),
            now=now,
        )
        scored.append((
            score,
            {
                "id": str(row.id),
                "title": title,
                "content": content,
                "category": row.category,
                "memory_type": m_type,
                "event_at": ev_at.isoformat() if ev_at else None,
                "expires_at": exp_at.isoformat() if exp_at else None,
                "score": score,
            },
            row,
        ))

    scored.sort(key=lambda item: item[0], reverse=True)
    chosen = scored[:limit]
    selected_dicts = tuple(item[1] for item in chosen)

    # Best-effort recall counters & diagnostic log
    latency_ms = int((time.monotonic() - t0) * 1000)
    try:
        for _, _, row in chosen:
            if hasattr(row, "last_recalled_at"):
                row.last_recalled_at = now
            if hasattr(row, "recall_count"):
                row.recall_count = int(getattr(row, "recall_count", 0) or 0) + 1
        db.add(
            MemoryRetrievalDiagnostic(
                owner_id=owner_id,
                conversation_id=conversation_id,
                generation_id=generation_id,
                strategy=strategy,
                candidate_count=len(rows),
                selected_count=len(selected_dicts),
                selected_memory_ids=[d["id"] for d in selected_dicts],
                latency_ms=latency_ms,
                degraded_reason=degraded_reason,
            )
        )
    except Exception:
        pass

    diag = {
        "strategy": strategy,
        "candidate_count": len(rows),
        "selected_count": len(selected_dicts),
        "latency_ms": latency_ms,
        "degraded_reason": degraded_reason,
    }
    return selected_dicts, diag
