"""Short transaction boundaries. No private prompts/text in durable job metadata."""

from datetime import timedelta
from uuid import UUID
from uuid import uuid4
from sqlalchemy import bindparam, select, update, func, text

from shanaya_api.auth.sessions import lock_identity, valid_session
from shanaya_api.core.errors import ApiError
from shanaya_api.credits.service import (
    authorize_and_reserve_turn,
    finalize_turn_charge,
    refund_generation_charge,
)
from shanaya_api.db.models import (
    Conversation,
    Generation,
    Message,
    Session,
    User,
    UserPreferences,
    utcnow,
)
from shanaya_api.persona.context import HistoryMessage, Snapshot
from shanaya_api.schemas.conversations import MessageOutput, Mode
from shanaya_api.schemas.generations import GenerationOutput

ACTIVE = ("pending", "running", "cancelling")
TERMINAL = ("completed", "failed", "cancelled")
ADMISSION_LOCK = 5005001


def conflict(message="The conversation or generation changed. Refresh and try again."):
    return ApiError(409, "generation_conflict", message)


def snapshot_invalidated():
    return ApiError(409, "knowledge_snapshot_invalidated",
                    "A selected knowledge reference is no longer authorized. Retry the response.")


async def scoped(db, owner_id, conversation_id, generation_id=None, *, lock=False):
    conversation = await db.scalar(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.owner_id == owner_id)
        .with_for_update()
        if lock
        else select(Conversation).where(
            Conversation.id == conversation_id, Conversation.owner_id == owner_id
        )
    )
    if conversation is None:
        raise ApiError(404, "not_found", "Resource not found.")
    if generation_id is None:
        return conversation, None
    query = select(Generation).where(
        Generation.id == generation_id,
        Generation.owner_id == owner_id,
        Generation.conversation_id == conversation_id,
    )
    generation = await db.scalar(query.with_for_update() if lock else query)
    if generation is None:
        raise ApiError(404, "not_found", "Resource not found.")
    return conversation, generation


async def output(db, generation):
    message = (
        await db.scalar(
            select(Message).where(
                Message.generation_id == generation.id,
                Message.owner_id == generation.owner_id,
            )
        )
        if generation.status == "completed"
        else None
    )
    return GenerationOutput(
        id=generation.id,
        conversation_id=generation.conversation_id,
        client_generation_id=generation.client_generation_id,
        user_message_id=generation.user_message_id,
        status=generation.status,
        context_version=generation.context_version,
        selected_mode=generation.selected_mode,
        effective_style=generation.effective_style,
        persona_version=generation.persona_version,
        prompt_version=generation.prompt_version,
        policy_version=generation.policy_version,
        error_code=generation.error_code,
        created_at=generation.created_at,
        updated_at=generation.updated_at,
        assistant_message=MessageOutput.model_validate(message) if message else None,
        finish_reason=generation.finish_reason,
        usage=generation.usage,
    )


async def expire_locked(db, conversation_id):
    rows = (
        await db.scalars(
            select(Generation)
            .where(
                Generation.conversation_id == conversation_id,
                Generation.status.in_(ACTIVE),
            )
            .with_for_update()
        )
    ).all()
    now = utcnow()
    for row in rows:
        if row.lease_expires_at <= now or row.deadline_at <= now:
            was_cancelling = row.status == "cancelling"
            row.status = "cancelled" if was_cancelling else "failed"
            row.error_code = (
                (row.error_code or "user_cancelled")
                if was_cancelling
                else (
                    "pending_expired"
                    if row.lease_token is None
                    else "generation_interrupted"
                )
            )
            row.lease_token = None
            row.updated_at = now
            if row.billing_action == "image_request":
                await refund_generation_charge(
                    db,
                    row.owner_id,
                    generation_id=row.id,
                    reason=f"Image Request {row.status}: {row.error_code}",
                )
    await db.flush()


async def invalidate_locked(db, conversation_id, reason="conversation_changed"):
    rows = (
        await db.scalars(
            select(Generation)
            .where(
                Generation.conversation_id == conversation_id,
                Generation.status.in_(ACTIVE),
            )
            .with_for_update()
        )
    ).all()
    for row in rows:
        row.status = "cancelled" if row.status == "pending" else "cancelling"
        row.error_code = reason
        row.updated_at = utcnow()


async def reject_active_message(db, conversation_id):
    await expire_locked(db, conversation_id)
    if await db.scalar(
        select(Generation.id).where(
            Generation.conversation_id == conversation_id, Generation.status.in_(ACTIVE)
        )
    ):
        raise conflict("Stop the active generation before adding another message.")


async def reserve(resources, settings, identity, conversation_id, body, config):
    async with resources.sessions() as db, db.begin():
        await lock_identity(db, identity, settings)
        conversation, _ = await scoped(db, identity.user_id, conversation_id, lock=True)
        previous = await db.scalar(
            select(Generation).where(
                Generation.owner_id == identity.user_id,
                Generation.client_generation_id == body.client_generation_id,
            )
        )
        if previous:
            if (
                previous.conversation_id != conversation_id
                or previous.user_message_id != body.user_message_id
                or previous.context_version != body.expected_conversation_version
                or previous.retry_of_generation_id != body.retry_of_generation_id
            ):
                raise conflict()
            return await output(db, previous), False
        await expire_locked(db, conversation_id)
        if (
            conversation.archived_at
            or conversation.version != body.expected_conversation_version
        ):
            raise conflict()
        latest = await db.scalar(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.owner_id == identity.user_id,
            )
            .order_by(Message.sequence.desc())
            .limit(1)
        )
        if latest is None or latest.id != body.user_message_id or latest.role != "user":
            raise conflict("Only the latest unanswered user message can be generated.")
        active = await db.scalar(
            select(Generation.id).where(
                Generation.conversation_id == conversation_id,
                Generation.status.in_(ACTIVE),
            )
        )
        completed = await db.scalar(
            select(Generation.id).where(
                Generation.user_message_id == body.user_message_id,
                Generation.status == "completed",
            )
        )
        if active or completed:
            raise conflict()
        if body.retry_of_generation_id:
            _, prior = await scoped(
                db, identity.user_id, conversation_id, body.retry_of_generation_id
            )
            if prior.user_message_id != body.user_message_id or prior.status not in {
                "failed",
                "cancelled",
            }:
                raise conflict()
        now = utcnow()
        gen_id = uuid4()
        lowered = (latest.content or "").lower()
        is_image_req = getattr(body, "action_type", None) == "image_request" or (
            getattr(settings, "image_provider_mode", "disabled") != "disabled"
            and any(
                kw in lowered
                for kw in (
                    "selfie",
                    "send me a pic",
                    "send a pic",
                    "send me a photo",
                    "send a photo",
                    "send pic",
                    "send photo",
                    "photo bhej",
                    "pic bhej",
                    "selfie bhej",
                    "snap a",
                )
            )
        )
        billing_action, billing_source, credits_charged = await authorize_and_reserve_turn(
            db,
            identity.user_id,
            generation_id=gen_id,
            is_image_request=is_image_req,
        )
        from shanaya_api.db.models import User as _User
        from shanaya_api.growth.service import process_referral_on_first_chat
        _chat_user = await db.scalar(select(_User).where(_User.id == identity.user_id))
        if _chat_user is not None:
            await process_referral_on_first_chat(db, _chat_user)
        row = Generation(
            id=gen_id,
            owner_id=identity.user_id,
            conversation_id=conversation_id,
            user_message_id=body.user_message_id,
            client_generation_id=body.client_generation_id,
            retry_of_generation_id=body.retry_of_generation_id,
            context_version=conversation.version,
            selected_mode=conversation.mode,
            persona_version=config.persona_version,
            prompt_version=config.prompt_version,
            policy_version=config.policy_version,
            selector_version=config.selector_version,
            retrieval_policy_version=(prior.retrieval_policy_version if body.retry_of_generation_id else None),
            retrieval_snapshot=(prior.retrieval_snapshot if body.retry_of_generation_id else None),
            billing_action=billing_action,
            billing_source=billing_source,
            credits_charged=credits_charged,
            lease_expires_at=now
            + timedelta(seconds=settings.generation_pending_seconds),
            deadline_at=now + timedelta(seconds=settings.generation_pending_seconds),
        )
        db.add(row)
        await db.flush()
        return await output(db, row), True


async def get_retrieval_snapshot(resources, owner_id: UUID, generation_id: UUID):
    async with resources.sessions() as db:
        row = await db.scalar(select(Generation.retrieval_snapshot).where(
            Generation.id == generation_id, Generation.owner_id == owner_id
        ))
        return row


async def save_retrieval_snapshot(
    resources, owner_id: UUID, generation_id: UUID, token: UUID,
    policy_version: str, retrieval_snapshot: dict,
):
    async with resources.sessions() as db, db.begin():
        row = await db.scalar(select(Generation).where(
            Generation.id == generation_id, Generation.owner_id == owner_id
        ).with_for_update())
        if row is None or row.status != "running" or row.lease_token != token:
            raise conflict()
        if row.retrieval_snapshot is not None:
            prior_snapshot = {key: value for key, value in row.retrieval_snapshot.items()
                              if key != "citation_ids"}
            if (row.retrieval_policy_version != policy_version
                    or prior_snapshot != retrieval_snapshot):
                raise conflict("This generation already has a different retrieval snapshot.")
            return
        row.retrieval_policy_version = policy_version
        row.retrieval_snapshot = retrieval_snapshot
        row.updated_at = utcnow()


async def _revalidate_retrieval_snapshot(db, row, citation_ids):
    snapshot = row.retrieval_snapshot
    if (row.retrieval_policy_version is None or not isinstance(snapshot, dict)
            or snapshot.get("policy_version") != row.retrieval_policy_version):
        raise snapshot_invalidated()
    selected = snapshot.get("selected")
    version = snapshot.get("embedding_version")
    if (not isinstance(selected, list)
            or (selected and not isinstance(version, str))
            or (version is not None and not isinstance(version, str))):
        raise snapshot_invalidated()
    try:
        expected = {
            UUID(item["chunk_id"]): item for item in selected
        }
    except (KeyError, TypeError, ValueError):
        raise snapshot_invalidated() from None
    if len(expected) != len(selected) or any(
        not isinstance(number, int) or number < 1 or number > len(selected)
        for number in citation_ids
    ):
        raise snapshot_invalidated()
    if selected:
        rows = (await db.execute(
            text("""
                SELECT chunk_id, revision_id, chunk_sha256, source_id
                FROM knowledge_published_chunks
                WHERE embedding_version=:version AND chunk_id IN :chunk_ids
            """).bindparams(bindparam("chunk_ids", expanding=True)),
            {"version": version, "chunk_ids": list(expected)},
        )).all()
        current = {item.chunk_id: item for item in rows}
        if len(current) != len(expected):
            raise snapshot_invalidated()
        for chunk_id, ref in expected.items():
            item = current[chunk_id]
            if (str(item.revision_id) != ref.get("revision_id")
                    or item.chunk_sha256 != ref.get("chunk_sha256")
                    or str(item.source_id) != ref.get("source_id")):
                raise snapshot_invalidated()
    row.retrieval_snapshot = {**snapshot, "citation_ids": list(citation_ids)}


async def claim(
    resources, settings, identity, conversation_id, generation_id, engine, profile
):
    async with resources.sessions() as db, db.begin():
        # Serialize the durable admission decision across API processes, then
        # release this transaction before any provider or tokenizer work.
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:key)"), {"key": ADMISSION_LOCK}
        )
        await lock_identity(db, identity, settings)
        conversation, row = await scoped(
            db, identity.user_id, conversation_id, generation_id, lock=True
        )
        await expire_locked(db, conversation_id)
        if row.status in TERMINAL:
            return await output(db, row), None, None
        if row.status != "pending":
            raise conflict(
                "This attempt is already executing. Recover its status instead."
            )
        if conversation.archived_at or conversation.version != row.context_version:
            raise conflict()
        if (
            row.persona_version,
            row.prompt_version,
            row.policy_version,
            row.selector_version,
        ) != (
            engine.config.persona_version,
            engine.config.prompt_version,
            engine.config.policy_version,
            engine.config.selector_version,
        ):
            raise conflict()
        occupied = await db.scalar(
            select(func.count())
            .select_from(Generation)
            .where(
                Generation.status.in_(("running", "cancelling")),
                Generation.lease_expires_at > utcnow(),
                Generation.deadline_at > utcnow(),
            )
        )
        if occupied:
            raise ApiError(
                429,
                "inference_busy",
                "The local model is busy. Try again shortly.",
                headers={"Retry-After": "2"},
            )
        rows = (
            await db.scalars(
                select(Message)
                .where(
                    Message.conversation_id == conversation_id,
                    Message.owner_id == identity.user_id,
                )
                .order_by(Message.sequence.desc())
                .limit(settings.persona_history_messages)
            )
        ).all()
        if not rows or rows[0].id != row.user_message_id or rows[0].role != "user":
            raise conflict()
        preferences = await db.get(UserPreferences, identity.user_id)
        snapshot = Snapshot(
            conversation_id=conversation.id,
            owner_id=identity.user_id,
            selected_mode=Mode(conversation.mode),
            conversation_version=conversation.version,
            language_preference=preferences.language_preference if preferences else "auto",
            messages=tuple(
                HistoryMessage(
                    id=m.id,
                    sequence=m.sequence,
                    role=m.role,
                    content=m.content,
                    created_at=m.created_at,
                )
                for m in reversed(rows)
            ),
        )
        row.status = "running"
        row.session_id = identity.session_id
        row.lease_token = uuid4()
        row.updated_at = utcnow()
        row.deadline_at = utcnow() + timedelta(
            seconds=settings.generation_total_seconds
        )
        row.lease_expires_at = utcnow() + timedelta(
            seconds=settings.generation_lease_seconds
        )
        row.effective_style = engine.preview(snapshot).effective_preview_style.value
        row.profile = {
            key: getattr(profile, key)
            for key in (
                "model_key",
                "repository",
                "revision",
                "artifact",
                "sha256",
                "quantization",
                "runtime_version",
            )
        }
        row.profile["parameters"] = profile.parameters.model_dump()
        await db.flush()
        return await output(db, row), snapshot, row.lease_token


async def heartbeat(
    resources, settings, identity, conversation_id, generation_id, token
):
    async with resources.sessions() as db, db.begin():
        # No long-held locks. Every heartbeat is conditional on the same fence.
        row = await db.get(Generation, generation_id)
        if row is None:
            return "conversation_changed"
        session = await db.get(Session, identity.session_id)
        user = await db.get(User, identity.user_id)
        conversation = await db.get(Conversation, conversation_id)
        if (
            row.lease_token != token
            or row.status not in ("running", "cancelling")
            or row.lease_expires_at <= utcnow()
        ):
            return row.error_code or "generation_interrupted"
        if row.status == "cancelling":
            return row.error_code or "user_cancelled"
        if (
            not valid_session(session, settings)
            or user is None
            or user.status != "active"
        ):
            return "session_expired"
        if (
            conversation is None
            or conversation.archived_at
            or conversation.version != row.context_version
        ):
            return "conversation_changed"
        if row.deadline_at <= utcnow():
            return "provider_timeout"
        changed = await db.execute(
            update(Generation)
            .where(
                Generation.id == generation_id,
                Generation.lease_token == token,
                Generation.status == "running",
                Generation.lease_expires_at > utcnow(),
            )
            .values(
                lease_expires_at=utcnow()
                + timedelta(seconds=settings.generation_lease_seconds),
                updated_at=utcnow(),
            )
        )
        return None if changed.rowcount == 1 else "generation_interrupted"


async def terminate(
    resources, identity, conversation_id, generation_id, token, reason, *, failed=False
):
    async with resources.sessions() as db, db.begin():
        # Consistent owner -> conversation -> generation lock order. Deleted rows
        # are never recreated by a late task.
        await db.scalar(
            select(User).where(User.id == identity.user_id).with_for_update()
        )
        conversation = await db.scalar(
            select(Conversation)
            .where(
                Conversation.id == conversation_id,
                Conversation.owner_id == identity.user_id,
            )
            .with_for_update()
        )
        if conversation is None:
            return None
        row = await db.scalar(
            select(Generation)
            .where(
                Generation.id == generation_id, Generation.owner_id == identity.user_id
            )
            .with_for_update()
        )
        if row is None:
            return None
        if row.status in TERMINAL:
            return await output(db, row)
        if row.lease_token != token:
            return await output(db, row)
        cancelling = row.status == "cancelling"
        row.status = "failed" if failed and not cancelling else "cancelled"
        row.error_code = (row.error_code or reason) if cancelling else reason
        row.lease_token = None
        row.updated_at = utcnow()
        if row.billing_action == "image_request":
            await refund_generation_charge(
                db,
                identity.user_id,
                generation_id=row.id,
                reason=f"Image Request {row.status}: {row.error_code}",
            )
        await db.flush()
        return await output(db, row)


async def complete(
    resources,
    settings,
    identity,
    conversation_id,
    generation_id,
    token,
    approved,
    result,
    timings,
    citation_ids=(),
):
    from shanaya_api.core.telemetry import measured_transaction
    async with resources.sessions() as db, measured_transaction(db, timings):
        await lock_identity(db, identity, settings)
        conversation, row = await scoped(
            db, identity.user_id, conversation_id, generation_id, lock=True
        )
        if row.status == "completed":
            return await output(db, row)
        if (
            row.status != "running"
            or row.lease_token != token
            or row.lease_expires_at <= utcnow()
            or row.deadline_at <= utcnow()
            or conversation.archived_at
            or conversation.version != row.context_version
        ):
            raise conflict()
        if row.retrieval_snapshot is None and not settings.knowledge_rag_enabled:
            # Backward-compatible empty snapshot for explicitly RAG-disabled
            # callers using the lower-level completion service in tests/tools.
            row.retrieval_policy_version = "disabled-v1"
            row.retrieval_snapshot = {
                "policy_version": "disabled-v1",
                "embedding_version": None,
                "embedding_fingerprint": None,
                "selected": [],
            }
        await _revalidate_retrieval_snapshot(db, row, citation_ids)
        message = Message(
            conversation_id=conversation_id,
            owner_id=identity.user_id,
            sequence=conversation.next_sequence,
            role="assistant",
            content=approved,
            generation_id=row.id,
        )
        db.add(message)
        conversation.next_sequence += 1
        conversation.version += 1
        conversation.updated_at = utcnow()
        await finalize_turn_charge(
            db,
            identity.user_id,
            generation_id=row.id,
            billing_action=row.billing_action,
            billing_source=row.billing_source,
            credits_charged=row.credits_charged,
        )
        row.status = "completed"
        row.lease_token = None
        row.updated_at = utcnow()
        row.finish_reason = result.finish_reason.value
        row.usage = result.usage.model_dump() if result.usage else None
        row.timings = timings
        await db.flush()
        return await output(db, row)


async def cancel(resources, settings, identity, conversation_id, generation_id):
    async with resources.sessions() as db, db.begin():
        await lock_identity(db, identity, settings)
        _, row = await scoped(
            db, identity.user_id, conversation_id, generation_id, lock=True
        )
        if row.status not in TERMINAL:
            row.status = "cancelled" if row.status == "pending" else "cancelling"
            row.error_code = "user_cancelled"
            row.updated_at = utcnow()
            await db.flush()
        return await output(db, row)


async def reap(resources, *, limit=100):
    async with resources.sessions() as db:
        candidates = (
            await db.execute(
                select(Generation.id, Generation.owner_id, Generation.conversation_id)
                .where(
                    Generation.status.in_(ACTIVE),
                    Generation.lease_expires_at <= utcnow(),
                )
                .limit(limit)
            )
        ).all()
    for gid, owner, cid in candidates:
        async with resources.sessions() as db, db.begin():
            await db.scalar(select(User).where(User.id == owner).with_for_update())
            await db.scalar(
                select(Conversation).where(Conversation.id == cid).with_for_update()
            )
            await expire_locked(db, cid)
    return len(candidates)
