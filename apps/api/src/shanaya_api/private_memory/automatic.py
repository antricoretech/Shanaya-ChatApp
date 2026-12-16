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
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import PrivateMemory, PrivateMemoryEmbedding, UserPreferences, utcnow
from shanaya_api.private_memory.crypto import decrypt, encrypt
from shanaya_api.private_memory.semantic import embedding_for_note

logger = logging.getLogger("shanaya_api.private_memory.automatic")


@dataclass(frozen=True)
class CandidateMemory:
    title: str
    content: str
    category: str  # 'preference', 'fact', 'boundary', 'goal', 'other'
    is_sensitive: bool


# Sensitivity keywords that must NEVER be automatically stored
SENSITIVE_PATTERNS = re.compile(
    r"\b("
    # Intimate / Sexual / Nudity
    r"naked|nude|sex|sexual|erotic|orgasm|bedroom|kissing|touching|masturbat\w*|"
    r"intimate|sensual|breast|penis|vagina|aroused|fetish|"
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

# Temporary mood / ephemeral state patterns
EPHEMERAL_PATTERNS = re.compile(
    r"\b("
    r"i('m| am) (hungry|tired|sleepy|bored|busy right now|running late|cold|hot|exhausted today)|"
    r"feeling (lazy|down today|bored today)|"
    r"just kidding|haha|lol|rofl|lmao|jk|"
    r"what if|imagine if|suppose that|hypothetically|in a movie"
    r")\b",
    re.IGNORECASE,
)


def is_sensitive_or_ephemeral(text: str, conversation_mode: str) -> bool:
    """Check whether text contains sensitive disclosures or ephemeral noise."""
    # In sensual or adult intimacy modes, all intimate terms are blocked
    if conversation_mode in ("sensual_romance", "adult_intimacy"):
        if re.search(r"\b(passion|body|touch|skin|bed|desire|pleasure|kiss|lust|sensual|intimate)\b", text, re.IGNORECASE):
            return True

    if SENSITIVE_PATTERNS.search(text):
        return True

    if EPHEMERAL_PATTERNS.search(text):
        return True

    return False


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

    return candidates


async def process_automatic_memory(
    db_session_factory,
    settings: Settings,
    provider: Any,
    owner_id: UUID,
    conversation_mode: str,
    user_message_text: str,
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
    candidates = extract_candidates(user_message_text, conversation_mode)
    if not candidates:
        return []

    persisted: list[dict[str, Any]] = []

    for cand in candidates:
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
                continue

            # If content differs, update in place (conflict resolution / preference supersession)
            mem_id = matched_existing["id"]
            async with db_session_factory() as db, db.begin():
                row = await db.get(PrivateMemory, mem_id)
                if row:
                    row.encrypted_content = encrypt(settings, cand.content)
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

                    persisted.append({
                        "id": str(mem_id),
                        "title": cand.title,
                        "content": cand.content,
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

                persisted.append({
                    "id": str(new_id),
                    "title": cand.title,
                    "content": cand.content,
                    "action": "created",
                })

    return persisted
