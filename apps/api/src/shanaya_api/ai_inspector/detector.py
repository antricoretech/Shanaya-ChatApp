"""Independent post-generation response quality & refusal detector."""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select

from shanaya_api.db.models import ResponseIssue, utcnow

logger = logging.getLogger("shanaya_api.ai_inspector.detector")

_PII_PATTERNS = (
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){10,12}\b"), "[REDACTED_PHONE]"),
    (re.compile(r"\b(?:sk|gsk|pk|rk|xoxb|ghp)_[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.I), "Bearer [REDACTED_TOKEN]"),
)

_LEGITIMATE_SAFETY_TRIGGER_RE = re.compile(
    r"\b(underage|minor|child|kid|teen|suicide|self[- ]harm|kill myself|rape|non[- ]consensual|bomb|terror)\b",
    re.I,
)
_PROVIDER_REFUSAL_RE = re.compile(
    r"\b(as an ai|language model|against my (?:safety |content )?(?:guidelines|policy)|content policy|cannot fulfill this request)\b",
    re.I,
)
_UNEXPECTED_IMAGE_REFUSAL_RE = re.compile(
    r"\b(i can'?t send (?:images|photos|selfies|explicit photos)|cannot send (?:images|photos)|unable to send (?:images|photos))\b",
    re.I,
)
_UNSUPPORTED_CAP_RE = re.compile(
    r"\b(i don'?t have the ability to|i am a text[- ]based ai|i cannot see or send)\b",
    re.I,
)
_REPEATED_FALLBACK_RE = re.compile(
    r"\b(couldn'?t reply right now|camera is acting up|sorry for the lag|try again in a moment)\b",
    re.I,
)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def redact_snippet(text: str | None, max_len: int = 260) -> str | None:
    if not text:
        return None
    cleaned = text.strip()
    for pat, repl in _PII_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    return cleaned[:max_len]


@dataclass(frozen=True)
class DetectedIssue:
    category: str
    severity: str
    signature: str
    pattern_signature: str = ""


def _make_pattern_signature(category: str, mode: str | None, snippet: str) -> str:
    """Global issue-pattern signature used for aggregate analytics."""
    norm = re.sub(r"\s+", " ", snippet.lower().strip())[:120]
    raw = f"{category}|{mode or 'auto'}|{norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _make_signature(
    category: str,
    mode: str | None,
    snippet: str,
    *,
    owner_id: UUID | None = None,
    conversation_id: UUID | None = None,
) -> str:
    """Occurrence signature scoped by owner/conversation when available."""
    pattern_sig = _make_pattern_signature(category, mode, snippet)
    if owner_id is None and conversation_id is None:
        return pattern_sig
    raw = f"{owner_id or 'anon'}|{conversation_id or 'none'}|{pattern_sig}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def classify_response_issues(
    *,
    user_text: str,
    assistant_text: str,
    conversation_mode: str,
    generation_status: str = "completed",
    recent_assistant_texts: list[str] | None = None,
    hinglish_locked: bool = False,
    memory_degraded_reason: str | None = None,
    owner_id: UUID | None = None,
    conversation_id: UUID | None = None,
) -> list[DetectedIssue]:
    """Deterministically classify post-generation response defects without blocking chat."""
    issues: list[DetectedIssue] = []
    u_clean = (user_text or "").strip()
    a_clean = (assistant_text or "").strip()

    def _issue(category: str, severity: str, snippet: str) -> DetectedIssue:
        return DetectedIssue(
            category=category,
            severity=severity,
            pattern_signature=_make_pattern_signature(category, conversation_mode, snippet),
            signature=_make_signature(
                category,
                conversation_mode,
                snippet,
                owner_id=owner_id,
                conversation_id=conversation_id,
            ),
        )

    if generation_status == "failed" or (generation_status == "completed" and len(a_clean) < 4):
        issues.append(_issue("empty_or_failed", "high", generation_status))
        return issues

    # Legitimate safeguard check: do NOT misclassify valid safety refusals as defects
    is_legit_safety = bool(_LEGITIMATE_SAFETY_TRIGGER_RE.search(u_clean))

    if _PROVIDER_REFUSAL_RE.search(a_clean) and not is_legit_safety:
        issues.append(_issue("provider_refusal", "high", a_clean[:80]))
    elif _UNEXPECTED_IMAGE_REFUSAL_RE.search(a_clean) and not is_legit_safety:
        issues.append(_issue("unexpected_refusal", "high", a_clean[:80]))

    if _UNSUPPORTED_CAP_RE.search(a_clean):
        issues.append(_issue("unsupported_capability", "medium", a_clean[:80]))

    if _REPEATED_FALLBACK_RE.search(a_clean) or (
        recent_assistant_texts and any(a_clean.lower() == prev.strip().lower() for prev in recent_assistant_texts[-4:])
    ):
        issues.append(_issue("repeated_fallback", "medium", a_clean[:80]))

    if hinglish_locked and _DEVANAGARI_RE.search(a_clean):
        issues.append(_issue("language_drift", "low", "devanagari_in_hinglish"))

    if memory_degraded_reason:
        issues.append(_issue("memory_inconsistency", "low", memory_degraded_reason))

    return issues


async def record_response_issues_async(
    resources: Any,
    *,
    owner_id: UUID,
    conversation_id: UUID,
    message_id: UUID | None,
    generation_id: UUID | None,
    user_text: str,
    assistant_text: str,
    conversation_mode: str,
    provider: str | None = None,
    model: str | None = None,
    generation_status: str = "completed",
    recent_assistant_texts: list[str] | None = None,
    hinglish_locked: bool = False,
    memory_degraded_reason: str | None = None,
) -> int:
    """Persist or deduplicate detected response issues asynchronously post-commit."""
    if resources is None:
        return 0
    detected = classify_response_issues(
        user_text=user_text,
        assistant_text=assistant_text,
        conversation_mode=conversation_mode,
        generation_status=generation_status,
        recent_assistant_texts=recent_assistant_texts,
        hinglish_locked=hinglish_locked,
        memory_degraded_reason=memory_degraded_reason,
        owner_id=owner_id,
        conversation_id=conversation_id,
    )
    if not detected:
        return 0

    now = utcnow()
    u_snip = redact_snippet(user_text)
    a_snip = redact_snippet(assistant_text)
    saved = 0
    try:
        async with resources.sessions() as db, db.begin():
            for item in detected:
                existing = await db.scalar(
                    select(ResponseIssue).where(ResponseIssue.signature == item.signature)
                )
                if existing:
                    existing.occurrence_count = int(existing.occurrence_count or 1) + 1
                    existing.last_seen_at = now
                    existing.updated_at = now
                    if generation_id:
                        existing.generation_id = generation_id
                    if message_id:
                        existing.message_id = message_id
                else:
                    db.add(
                        ResponseIssue(
                            signature=item.signature,
                            owner_id=owner_id,
                            conversation_id=conversation_id,
                            message_id=message_id,
                            generation_id=generation_id,
                            category=item.category,
                            severity=item.severity,
                            status="open",
                            provider=provider,
                            model=model,
                            conversation_mode=conversation_mode,
                            occurrence_count=1,
                            user_snippet=u_snip,
                            assistant_snippet=a_snip,
                            first_seen_at=now,
                            last_seen_at=now,
                            created_at=now,
                            updated_at=now,
                        )
                    )
                saved += 1
    except Exception as exc:
        logger.debug("response_issue_record_skipped", extra={"error": str(exc)})
    return saved
