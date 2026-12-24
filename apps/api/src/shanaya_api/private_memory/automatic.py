"""Automatic Private Memory Engine.

Extracts stable, non-sensitive personal preferences and factual context
from conversational user messages with privacy gates, sensitivity classification,
deduplication, and conflict resolution.

Eligible memories:
- Preferred language, communication style, form of address
- Favorite hobbies, foods, beverages, entertainment topics
- Learning goals, career/work domain
- Explicit user likes, dislikes, and conversational boundaries

Strict Safety Boundaries:
- NEVER silently extract intimate/sexual disclosures from sensual_romance or adult_intimacy.
- NEVER extract health, medical, financial, banking, or precise location data.
- NEVER extract from hypothetical statements, fictional roleplay, jokes, or quotes.
- Distinguishes stable facts from temporary moods.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import (
    MemoryExtractionLog,
    PrivateMemory,
    PrivateMemoryEmbedding,
    UserPreferences,
    utcnow,
)
from shanaya_api.private_memory.crypto import decrypt, encrypt
from shanaya_api.private_memory.semantic import embedding_for_note

logger = logging.getLogger("shanaya_api.private_memory.automatic")


@dataclass(frozen=True)
class CandidateMemory:
    title: str
    content: str
    category: str  # 'preference', 'fact', 'boundary', 'goal', 'other'
    is_sensitive: bool
    memory_type: str = "long_term"  # 'long_term' | 'short_term'
    importance: float = 0.7
    event_at: datetime | None = None
    expires_at: datetime | None = None


# Sensitivity keywords that must NEVER be automatically stored
SENSITIVE_PATTERNS = re.compile(
    r"\b("
    # Intimate / Sexual / Nudity (EN + Hinglish)
    r"naked|nude|sex|sexual|erotic|orgasm|bedroom|kissing|touching|masturbat\w*|"
    r"intimate|sensual|breast|boobs|penis|vagina|pussy|chut|lund|gand|aroused|fetish|"
    r"lingerie|bra|panty|panties|bikini|69|"
    # Medical / Health / Mental Illness
    r"depressed|depression|bipolar|cancer|hiv|aids|medication|prescription|doctor|"
    r"diagnosis|hospital|therapy|therapist|disease|illness|symptom|"
    # Financial / Credentials
    r"credit card|debit card|bank account|password|pin code|cvv|salary|net worth|"
    r"ssn|social security|pan card|aadhaar|"
    # Precise Location & Address
    r"address|apartment|flat number|street address|pin code|zip code"
    r")\b",
    re.IGNORECASE,
)

# Temporary mood / ephemeral / fictional / quoted noise patterns
EPHEMERAL_PATTERNS = re.compile(
    r"\b("
    r"i('m| am) (hungry|tired|sleepy|bored|busy right now|running late|cold|hot|exhausted today)|"
    r"feeling (lazy|down today|bored today)|"
    r"just kidding|haha|lol|rofl|lmao|jk|"
    r"what if|imagine if|imagine that|suppose that|hypothetically|in a movie|let'?s pretend|roleplay as|in this story|"
    r"he said|she said|they said|someone told me|rumor has it"
    r")\b",
    re.IGNORECASE,
)

_QUOTED_TEXT_RE = re.compile(r'^\s*["\u201c\'].+["\u201d\']\s*$')
_INLINE_QUOTED_EVENT_RE = re.compile(r'["\u201c\'][^"\u201d\']{4,}["\u201d\']')


def is_sensitive_or_ephemeral(text: str, conversation_mode: str) -> bool:
    """Check whether text contains sensitive disclosures or ephemeral noise."""
    # In sensual or adult intimacy modes, all intimate terms are blocked
    if conversation_mode in ("sensual_romance", "adult_intimacy"):
        if re.search(r"\b(passion|body|touch|skin|bed|desire|pleasure|kiss|lust|sensual|intimate)\b", text, re.IGNORECASE):
            return True

    stripped = text.strip()
    if _QUOTED_TEXT_RE.match(stripped):
        return True

    # Reject reported/quoted speech like: She said "Tomorrow I have an interview"
    if _INLINE_QUOTED_EVENT_RE.search(stripped) and re.search(r"\b(said|wrote|quoted|asked|told)\b", stripped, re.IGNORECASE):
        return True

    if SENSITIVE_PATTERNS.search(text):
        return True

    if EPHEMERAL_PATTERNS.search(text):
        return True

    return False


_EVENT_NOUNS = (
    r"interview|exam|test|meeting|presentation|flight|trip|vacation|"
    r"wedding|birthday|anniversary|concert|appointment|conference|event|"
    r"travelling|traveling|travel"
)
_MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_WEEKDAY_MAP = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def _extract_explicit_event_date(low: str, now: datetime) -> tuple[datetime, str] | None:
    """Parse explicit calendar dates like '28 December', 'December 28', or '2026-12-28'."""
    iso_m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", low)
    if iso_m:
        try:
            dt = now.replace(year=int(iso_m.group(1)), month=int(iso_m.group(2)), day=int(iso_m.group(3)))
            return dt, dt.strftime("%d %b %Y")
        except ValueError:
            pass

    d_m = re.search(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b",
        low,
    )
    if not d_m:
        m_d = re.search(
            r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?\b",
            low,
        )
        if m_d:
            month_num = _MONTH_MAP[m_d.group(1)]
            day_num = int(m_d.group(2))
        else:
            return None
    else:
        day_num = int(d_m.group(1))
        month_num = _MONTH_MAP[d_m.group(2)]

    try:
        candidate = now.replace(year=now.year, month=month_num, day=day_num)
        if candidate.date() < now.date():
            candidate = candidate.replace(year=now.year + 1)
        return candidate, candidate.strftime("%d %b")
    except ValueError:
        return None


def _extract_short_term_events(clean: str, now: datetime) -> list[CandidateMemory]:
    """Detect date-anchored upcoming events (short-term memories with auto-expiry)."""
    events: list[CandidateMemory] = []
    low = clean.lower()

    # Ignore already-completed past events (e.g. "Yesterday I attended an event.")
    if re.search(r"\b(yesterday|attended|was over|finished|completed|tha|thi)\b", low) and not re.search(
        r"\b(postponed|rescheduled|moved|shifted|cancelled|canceled)\b", low
    ):
        return events

    event_match = re.search(
        rf"\b(?:my|the|an?|i have(?: an?)?|i've got(?: an?)?|mera|meri|maro|mari)\s+(?:[a-zA-Z]{{1,20}}\s+){{0,3}}?({_EVENT_NOUNS})\b"
        rf"|\b(?:i am|i'm|main|hu)\s+(?:going to\s+|going on a\s+|heading to a\s+|flying to\s+)?(travelling|traveling|travel|trip|vacation|conference|wedding)\b",
        clean,
        re.IGNORECASE,
    )
    if not event_match:
        return events

    event_label = (event_match.group(1) or event_match.group(2) or "").strip().lower()
    if event_label in ("traveling", "travelling"):
        canonical_title = "Upcoming: Travel"
    else:
        canonical_title = f"Upcoming: {event_label.title()[:40]}"

    # Handle cancellation: immediately expire matching event memory
    if re.search(r"\b(cancelled|canceled|called off)\b", low):
        events.append(
            CandidateMemory(
                title=canonical_title,
                content=f"{event_label.title()} has been cancelled.",
                category="goal" if any(w in event_label for w in ("interview", "exam", "test", "presentation")) else "fact",
                is_sensitive=False,
                memory_type="short_term",
                importance=0.5,
                event_at=now,
                expires_at=now - timedelta(seconds=1),
            )
        )
        return events

    event_at: datetime | None = None
    ttl_hours = 48
    timing_label = "upcoming"

    explicit_dt = _extract_explicit_event_date(low, now)
    if explicit_dt is not None:
        event_at, timing_label = explicit_dt
        ttl_hours = 48
    elif re.search(r"\b(today|tonight|aaj|aaj raat|aaje)\b", low):
        event_at = now
        ttl_hours = 36
        timing_label = "today"
    elif re.search(r"\b(tomorrow|kal|aavtikale)\b", low):
        event_at = now + timedelta(days=1)
        ttl_hours = 48
        timing_label = "tomorrow"
    elif re.search(r"\b(this weekend|aa weekend|weekend)\b", low):
        days_until_sat = (5 - now.weekday()) % 7 or 7
        event_at = now + timedelta(days=days_until_sat)
        ttl_hours = 72
        timing_label = "this weekend"
    elif re.search(r"\b(next week|agle hafte|aavta aathvadiye)\b", low):
        event_at = now + timedelta(days=7)
        ttl_hours = 96
        timing_label = "next week"
    elif re.search(r"\b(next month|agle mahine|aavta mahine)\b", low):
        event_at = now + timedelta(days=30)
        ttl_hours = 96
        timing_label = "next month"
    else:
        wd_m = re.search(r"\b(?:to|on|next)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", low)
        if wd_m:
            target_wd = _WEEKDAY_MAP[wd_m.group(1)]
            delta = (target_wd - now.weekday()) % 7 or 7
            event_at = now + timedelta(days=delta)
            ttl_hours = 48
            timing_label = wd_m.group(1)

    if event_at is None:
        return events

    action_verb = "Rescheduled" if re.search(r"\b(postponed|rescheduled|moved|shifted)\b", low) else "Has"
    expires_at = event_at + timedelta(hours=ttl_hours)
    events.append(
        CandidateMemory(
            title=canonical_title,
            content=f"{action_verb} {event_label} ({timing_label}, around {event_at.strftime('%Y-%m-%d')}).",
            category="goal" if any(w in event_label for w in ("interview", "exam", "test", "presentation")) else "fact",
            is_sensitive=False,
            memory_type="short_term",
            importance=0.88,
            event_at=event_at,
            expires_at=expires_at,
        )
    )
    return events


def extract_candidates(text: str, conversation_mode: str) -> list[CandidateMemory]:
    """Identify stable, eligible candidate memories using deterministic heuristics."""
    if is_sensitive_or_ephemeral(text, conversation_mode):
        return []

    candidates: list[CandidateMemory] = []
    clean = text.strip()

    # 1. Preferred Name / Form of address
    # English: "Call me [Name]", "You can call me [Name]", "My name is [Name]"
    # Hindi/Hinglish: "Mera naam [Name] hai", "Mujhe [Name] bulao"
    # Gujarati: "Maru naam [Name] chhe"
    m = re.search(r"\b(?:call me|you can call me|my name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b", clean, re.IGNORECASE)
    if not m:
        m = re.search(r"\b(?:mera naam|mujhe)\s+([A-Z][a-z]+)\s+(?:hai|bulao|kehte hain)\b", clean, re.IGNORECASE)
    if not m:
        m = re.search(r"\b(?:maru naam)\s+([A-Z][a-z]+)\s+chhe\b", clean, re.IGNORECASE)
    if m:
        name = m.group(1).strip()
        candidates.append(CandidateMemory(
            title="Preferred Name",
            content=f"Prefers to be addressed as {name}.",
            category="preference",
            is_sensitive=False
        ))

    # 2. Favorite Food, Beverage, or Cuisine
    # "My favorite drink/food/coffee/tea is [X]"
    # "I love drinking [X]", "Mujhe [X] chai pasand hai", "Mane [X] game chhe"
    m_bev = re.search(r"\b(?:my favorite|i (?:really )?(?:love|prefer|enjoy))\s+(?:drinking\s+|cup of\s+)?([a-zA-Z\s]{3,35}?(?:chai|tea|coffee|latte|espresso|kadak chai|adrak chai))\b", clean, re.IGNORECASE)
    if not m_bev:
        m_bev = re.search(r"\b(?:mujhe\s+|mane\s+)?([a-zA-Z\s]{3,35}?(?:chai|coffee|tea|latte))\s+(?:meri favorite hai|(?:bohot\s+|bahu\s+)?pasand hai|game chhe)\b", clean, re.IGNORECASE)
    if m_bev:
        bev = m_bev.group(1).strip()
        candidates.append(CandidateMemory(
            title="Favorite Beverage",
            content=f"Enjoys {bev}.",
            category="preference",
            is_sensitive=False
        ))

    # 3. Profession / Work / Career
    # "I work as a [X]", "I am a [software engineer/designer/writer/doctor]", "Main [X] me kaam karta hoon"
    m_job = re.search(r"\b(?:i work as a|i am a|i work in)\s+([a-zA-Z\s]{3,30}?(?:developer|engineer|designer|architect|writer|researcher|marketer|founder|manager|student))\b", clean, re.IGNORECASE)
    if not m_job:
        m_job = re.search(r"\bmain\s+([a-zA-Z\s]{3,30}?)\s+(?:me kaam karta hoon|hoon)\b", clean, re.IGNORECASE)
    if m_job:
        job = m_job.group(1).strip()
        candidates.append(CandidateMemory(
            title="Career & Profession",
            content=f"Works as or specializes in {job}.",
            category="fact",
            is_sensitive=False
        ))

    # 4. Learning Goal / Study Focus
    # "I am learning [X]", "I want to learn [X]", "Main [X] seekh raha hoon"
    m_goal = re.search(r"\b(?:i am learning|i want to learn|i am studying)\s+([a-zA-Z\s]{3,35}?)(?:\.|$|,|and)", clean, re.IGNORECASE)
    if m_goal:
        topic = m_goal.group(1).strip()
        candidates.append(CandidateMemory(
            title="Learning Goal",
            content=f"Actively studying or learning {topic}.",
            category="goal",
            is_sensitive=False
        ))

    # 5. City of Residence / Origin
    # "I live in [City]", "Main [City] me rehta hoon", "Hu [City] ma rahu chhu"
    m_city = re.search(r"\b(?:i live in|i am based in)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b", clean, re.IGNORECASE)
    if not m_city:
        m_city = re.search(r"\bmain\s+([A-Z][a-z]+)\s+me\s+rehta\s+hoon\b", clean, re.IGNORECASE)
    if not m_city:
        m_city = re.search(r"\bhu\s+([A-Z][a-z]+)\s+ma\s+rahu\s+chhu\b", clean, re.IGNORECASE)
    if m_city:
        city = m_city.group(1).strip()
        candidates.append(CandidateMemory(
            title="Location / City",
            content=f"Lives in or is based in {city}.",
            category="fact",
            is_sensitive=False
        ))

    # 6. Explicit Hobby / Leisure Interest
    # "In my free time I love [X]", "My favorite hobby is [X]", "I enjoy [reading books / listening to jazz / photography]"
    m_hobby = re.search(r"\b(?:my favorite hobby is|in my free time i (?:love|enjoy)|i (?:really )?enjoy)\s+([a-zA-Z\s]{3,40}?(?:reading|photography|chess|gardening|baking|cooking|hiking|jazz|poetry|music))\b", clean, re.IGNORECASE)
    if m_hobby:
        hobby = m_hobby.group(1).strip()
        candidates.append(CandidateMemory(
            title="Hobby & Interests",
            content=f"Enjoys {hobby} during leisure time.",
            category="preference",
            is_sensitive=False
        ))

    # 7. Dislikes / Conversational Boundaries (EN + Hinglish)
    m_bound = re.search(
        r"\b(?:i (?:really )?(?:hate|dislike|don't like)|please don'?t call me)\s+([a-zA-Z0-9\s]{2,40}?)(?:\.|!|$|,)"
        r"|\bmujhe\s+([a-zA-Z0-9\s]{2,35}?)\s+(?:pasand nahi|bilkul pasand nahi|accha nahi lagta)\b",
        clean,
        re.IGNORECASE,
    )
    if m_bound:
        disliked = (m_bound.group(1) or m_bound.group(2) or "").strip()
        if disliked:
            candidates.append(CandidateMemory(
                title="Personal Boundary / Dislike",
                content=f"Dislikes or avoids: {disliked}.",
                category="boundary",
                is_sensitive=False,
                importance=0.9,
            ))

    # 8. Favorite Music / Movie / Entertainment
    m_media = re.search(
        r"\b(?:my favorite (?:movie|song|artist|singer|show|band) is|i love listening to)\s+([a-zA-Z0-9\s&'\-]{2,40}?)(?:\.|!|$|,)"
        r"|\bmujhe\s+([a-zA-Z0-9\s]{2,35}?)\s+(?:ke gaane|movie|songs)\s+(?:pasand hai|bahut pasand)\b",
        clean,
        re.IGNORECASE,
    )
    if m_media:
        fav_media = (m_media.group(1) or m_media.group(2) or "").strip()
        if fav_media:
            candidates.append(CandidateMemory(
                title="Favorite Music & Media",
                content=f"Enjoys {fav_media}.",
                category="preference",
                is_sensitive=False,
                importance=0.75,
            ))

    # 9. Short-Term Date-Anchored Events (tomorrow/kal, today/aaj, next week, weekend)
    candidates.extend(_extract_short_term_events(clean, utcnow()))

    return candidates


async def _log_extraction(
    db_session_factory,
    *,
    owner_id: UUID,
    conversation_id: UUID | None,
    job_id: str | None,
    status: str,
    extracted_count: int = 0,
    updated_count: int = 0,
    memory_type: str = "long_term",
    summary: str | None = None,
    error_message: str | None = None,
    attempts: int = 1,
) -> None:
    try:
        async with db_session_factory() as db, db.begin():
            db.add(
                MemoryExtractionLog(
                    owner_id=owner_id,
                    conversation_id=conversation_id,
                    job_id=job_id,
                    status=status,
                    extracted_count=extracted_count,
                    updated_count=updated_count,
                    memory_type=memory_type,
                    summary=summary[:240] if summary else None,
                    error_message=error_message[:400] if error_message else None,
                    attempts=attempts,
                )
            )
    except Exception:
        pass


async def process_automatic_memory(
    db_session_factory,
    settings: Settings,
    provider: Any,
    owner_id: UUID,
    conversation_mode: str,
    user_message_text: str,
    *,
    conversation_id: UUID | None = None,
    job_id: str | None = None,
    attempts: int = 1,
) -> list[dict[str, Any]]:
    """Inspect user message and automatically store eligible non-sensitive preferences."""
    if not (
        settings.private_memory_enabled
        and settings.private_memory_privacy_gate_approved
        and settings.memory_encryption_key is not None
    ):
        return []

    # 1. Check user preferences: must have private memory and automatic memory enabled
    async with db_session_factory() as db:
        pref = await db.get(UserPreferences, owner_id)
        if not pref or not pref.private_memory_enabled:
            return []
        if not getattr(pref, "automatic_memory_enabled", True):
            return []

        # Check total note capacity
        count = await db.scalar(
            select(func.count()).select_from(PrivateMemory).where(PrivateMemory.owner_id == owner_id)
        ) or 0
        if count >= 1000:
            logger.info("automatic_memory_limit_reached", extra={"owner_id": str(owner_id)})
            return []

        # Fetch existing decrypted memories for deduplication and conflict resolution
        existing_rows = (await db.scalars(
            select(PrivateMemory).where(PrivateMemory.owner_id == owner_id)
        )).all()

        existing_memories = [
            {
                "id": r.id,
                "title": decrypt(settings, r.encrypted_title),
                "content": decrypt(settings, r.encrypted_content),
                "category": r.category,
                "origin": r.origin,
            }
            for r in existing_rows
        ]

    # 2. Extract eligible candidates
    if is_sensitive_or_ephemeral(user_message_text, conversation_mode):
        await _log_extraction(
            db_session_factory,
            owner_id=owner_id,
            conversation_id=conversation_id,
            job_id=job_id,
            status="blocked_sensitive",
            summary="Filtered sensitive, ephemeral, or fictional content",
            attempts=attempts,
        )
        return []

    candidates = extract_candidates(user_message_text, conversation_mode)
    if not candidates:
        await _log_extraction(
            db_session_factory,
            owner_id=owner_id,
            conversation_id=conversation_id,
            job_id=job_id,
            status="skipped",
            summary="No eligible memory candidates",
            attempts=attempts,
        )
        return []

    persisted: list[dict[str, Any]] = []
    dedup_count = 0
    upd_count = 0
    cre_count = 0
    last_type = "long_term"

    for cand in candidates:
        last_type = cand.memory_type
        # Check against existing memories for duplicate or conflict
        matched_existing = None
        for ex in existing_memories:
            # Check by exact title or key subject
            if ex["title"].lower() == cand.title.lower():
                matched_existing = ex
                break

        now = utcnow()

        if matched_existing:
            # If content is identical, skip (deduplication)
            if matched_existing["content"].lower() == cand.content.lower():
                dedup_count += 1
                continue

            # If content differs, update in place (conflict resolution / preference supersession)
            mem_id = matched_existing["id"]
            async with db_session_factory() as db, db.begin():
                row = await db.get(PrivateMemory, mem_id)
                if row:
                    row.encrypted_content = encrypt(settings, cand.content)
                    row.memory_type = cand.memory_type
                    row.importance = cand.importance
                    row.event_at = cand.event_at
                    row.expires_at = cand.expires_at
                    if conversation_id is not None:
                        row.source_conversation_id = conversation_id
                    row.updated_at = now
                    # Update embedding if semantic memory is active
                    if pref.private_memory_semantic_enabled and provider is not None:
                        try:
                            embed_data = await embedding_for_note(
                                settings, provider, cand.title, cand.content
                            )
                            emb_row = await db.get(PrivateMemoryEmbedding, mem_id)
                            if emb_row:
                                for k, v in embed_data.items():
                                    setattr(emb_row, k, v)
                                emb_row.created_at = now
                            else:
                                db.add(PrivateMemoryEmbedding(
                                    memory_id=mem_id, owner_id=owner_id, created_at=now, **embed_data
                                ))
                        except Exception as e:
                            logger.warning("automatic_memory_reembed_failed", extra={"error": str(e)})

                    upd_count += 1
                    persisted.append({
                        "id": str(mem_id),
                        "title": cand.title,
                        "content": cand.content,
                        "memory_type": cand.memory_type,
                        "action": "updated",
                    })
        else:
            # Create new automatic memory
            new_id = uuid4()
            async with db_session_factory() as db, db.begin():
                new_row = PrivateMemory(
                    id=new_id,
                    owner_id=owner_id,
                    encrypted_title=encrypt(settings, cand.title),
                    encrypted_content=encrypt(settings, cand.content),
                    category=cand.category,
                    origin="auto_extracted",
                    memory_type=cand.memory_type,
                    source_conversation_id=conversation_id,
                    importance=cand.importance,
                    event_at=cand.event_at,
                    expires_at=cand.expires_at,
                    created_at=now,
                    updated_at=now,
                )
                db.add(new_row)
                await db.flush()

                # Embed if semantic memory is enabled
                if pref.private_memory_semantic_enabled and provider is not None:
                    try:
                        embed_data = await embedding_for_note(
                            settings, provider, cand.title, cand.content
                        )
                        db.add(PrivateMemoryEmbedding(
                            memory_id=new_id, owner_id=owner_id, created_at=now, **embed_data
                        ))
                    except Exception as e:
                        logger.warning("automatic_memory_embed_failed", extra={"error": str(e)})

                cre_count += 1
                persisted.append({
                    "id": str(new_id),
                    "title": cand.title,
                    "content": cand.content,
                    "memory_type": cand.memory_type,
                    "action": "created",
                })

    log_status = "completed" if cre_count > 0 else ("updated" if upd_count > 0 else "deduplicated")
    await _log_extraction(
        db_session_factory,
        owner_id=owner_id,
        conversation_id=conversation_id,
        job_id=job_id,
        status=log_status,
        extracted_count=cre_count,
        updated_count=upd_count,
        memory_type=last_type,
        summary=f"Created {cre_count}, updated {upd_count}, deduplicated {dedup_count}",
        attempts=attempts,
    )
    return persisted
