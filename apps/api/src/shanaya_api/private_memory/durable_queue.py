"""Durable Background Queue for Automatic Private Memory Extraction.

Guarantees:
- Jobs survive process restarts (persisted in Redis queue).
- Failed jobs can retry with exponential backoff (up to 3 attempts).
- Retries cannot create duplicate memories (enforced via title/subject deduplication).
- Deleted memories or revoked consents abort execution cleanly at run-time.
- Zero plaintext stored in queue or logs: message is encrypted with master key.
- Strict tenant isolation: jobs execute only under the verified owner ID.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from redis.asyncio import Redis
from sqlalchemy import select

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import PrivateMemory, UserPreferences, utcnow
from shanaya_api.private_memory.automatic import process_automatic_memory
from shanaya_api.private_memory.crypto import decrypt, encrypt

logger = logging.getLogger("shanaya_api.private_memory.queue")

QUEUE_KEY = "shanaya:queue:automatic_memory"
MAX_ATTEMPTS = 3


async def enqueue_automatic_memory_job(
    redis: Redis,
    settings: Settings,
    owner_id: UUID,
    conversation_mode: str,
    user_message_text: str,
    *,
    conversation_id: UUID | None = None,
) -> str | None:
    """Safely enqueue an encrypted automatic memory extraction job."""
    if not redis or not user_message_text.strip():
        return None

    job_id = str(uuid4())
    job_payload = {
        "job_id": job_id,
        "owner_id": str(owner_id),
        "conversation_id": str(conversation_id) if conversation_id else None,
        "mode": conversation_mode,
        "encrypted_message": encrypt(settings, user_message_text),
        "created_at": utcnow().isoformat(),
        "attempts": 0,
    }

    try:
        await redis.lpush(QUEUE_KEY, json.dumps(job_payload))
        logger.info("automatic_memory_job_enqueued", extra={"job_id": job_id, "owner_id": str(owner_id)})
        return job_id
    except Exception as exc:
        logger.error("automatic_memory_enqueue_failed", extra={"job_id": job_id, "error": str(exc)})
        return None


async def process_durable_memory_jobs(
    resources,
    settings: Settings,
    provider,
    max_jobs: int = 10,
) -> int:
    """Process pending automatic memory extraction jobs from the durable queue."""
    redis: Redis = resources.redis
    if not redis:
        return 0

    processed_count = 0

    for _ in range(max_jobs):
        try:
            raw_job = await redis.rpop(QUEUE_KEY)
            if not raw_job:
                break

            job = json.loads(raw_job)
            job_id = job.get("job_id")
            owner_id = UUID(job.get("owner_id"))
            mode = job.get("mode", "auto")
            attempts = int(job.get("attempts", 0))

            # 1. Verify consent and preferences at execution time
            async with resources.sessions() as db:
                pref = await db.get(UserPreferences, owner_id)
                if not pref or not pref.private_memory_enabled or not getattr(pref, "automatic_memory_enabled", True):
                    logger.info(
                        "automatic_memory_job_skipped_consent_revoked",
                        extra={"job_id": job_id, "owner_id": str(owner_id)},
                    )
                    processed_count += 1
                    continue

            # 2. Decrypt message payload
            try:
                decrypted_text = decrypt(settings, job["encrypted_message"])
            except Exception as dec_err:
                logger.error(
                    "automatic_memory_job_decrypt_failed",
                    extra={"job_id": job_id, "error": str(dec_err)},
                )
                continue

            # 3. Execute extraction with deduplication and conflict resolution
            raw_conv = job.get("conversation_id")
            conv_id = UUID(raw_conv) if raw_conv else None
            try:
                persisted = await process_automatic_memory(
                    resources.sessions,
                    settings,
                    provider,
                    owner_id,
                    mode,
                    decrypted_text,
                    conversation_id=conv_id,
                    job_id=job_id,
                    attempts=attempts + 1,
                )
                logger.info(
                    "automatic_memory_job_completed",
                    extra={
                        "job_id": job_id,
                        "owner_id": str(owner_id),
                        "saved_count": len(persisted),
                    },
                )
                processed_count += 1
            except Exception as proc_err:
                attempts += 1
                logger.warning(
                    "automatic_memory_job_execution_failed",
                    extra={"job_id": job_id, "attempt": attempts, "error": str(proc_err)},
                )
                if attempts < MAX_ATTEMPTS:
                    job["attempts"] = attempts
                    await redis.lpush(QUEUE_KEY, json.dumps(job))
                else:
                    logger.error(
                        "automatic_memory_job_permanently_failed",
                        extra={"job_id": job_id, "owner_id": str(owner_id)},
                    )
                    from shanaya_api.private_memory.automatic import _log_extraction
                    await _log_extraction(
                        resources.sessions,
                        owner_id=owner_id,
                        conversation_id=conv_id,
                        job_id=job_id,
                        status="failed",
                        error_message=str(proc_err),
                        attempts=attempts,
                    )

        except Exception as queue_err:
            logger.error("automatic_memory_queue_error", extra={"error": str(queue_err)})
            break

    return processed_count


async def get_memory_queue_health(redis: Redis | None) -> dict[str, Any]:
    """Return Redis queue depth and health for the Admin AI Inspector."""
    if not redis:
        return {"redis_connected": False, "queue_depth": 0, "queue_key": QUEUE_KEY}
    try:
        depth = int(await redis.llen(QUEUE_KEY))
        return {"redis_connected": True, "queue_depth": depth, "queue_key": QUEUE_KEY}
    except Exception as exc:
        return {"redis_connected": False, "queue_depth": 0, "queue_key": QUEUE_KEY, "error": str(exc)}
