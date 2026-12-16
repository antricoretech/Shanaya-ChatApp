import base64
import json
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select, tuple_

from shanaya_api.auth.sessions import authenticated, mutation, lock_identity
from shanaya_api.generations.service import invalidate_locked, reject_active_message
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import Conversation, Message, UserPreferences, utcnow
from shanaya_api.schemas.conversations import (ConversationInput, ConversationOutput, ConversationPage, ConversationUpdate,
                                              MessageInput, MessageOutput, MessagePage, MessageReactionInput, Mode)

router = APIRouter(prefix="/conversations", tags=["Private conversations"])


def conflict():
    return ApiError(409, "conflict", "The resource changed or this retry identifier was already used. Refresh and try again.")


async def owned(db, conversation_id, owner, *, lock=False):
    query = select(Conversation).where(Conversation.id == conversation_id, Conversation.owner_id == owner)
    value = await db.scalar(query.with_for_update() if lock else query)
    if value is None:
        raise ApiError(404, "not_found", "Resource not found.")
    return value


def encode_cursor(value):
    return base64.urlsafe_b64encode(json.dumps([value.created_at.isoformat(), str(value.id)]).encode()).decode().rstrip("=")


def decode_cursor(value):
    try:
        data = json.loads(base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True))
        if not isinstance(data, list) or len(data) != 2:
            raise ValueError()
        date, identifier = datetime.fromisoformat(data[0]), UUID(data[1])
        if date.tzinfo is None:
            raise ValueError()
        return date, identifier
    except (ValueError, TypeError, KeyError, OverflowError):
        raise ApiError(400, "invalid_cursor", "The pagination cursor is invalid.") from None


@router.get("", response_model=ConversationPage)
async def list_conversations(request: Request, cursor: str | None = Query(default=None, max_length=256),
                             limit: int = Query(default=30, ge=1, le=100), identity=Depends(authenticated)):
    query = select(Conversation).where(Conversation.owner_id == identity.user_id)
    if cursor:
        query = query.where(tuple_(Conversation.created_at, Conversation.id) < tuple_(*decode_cursor(cursor)))
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(query.order_by(Conversation.created_at.desc(), Conversation.id.desc()).limit(limit + 1))).all()
        return ConversationPage(items=[ConversationOutput.model_validate(v) for v in rows[:limit]],
                                next_cursor=encode_cursor(rows[limit - 1]) if len(rows) > limit else None)


@router.post("", response_model=ConversationOutput, status_code=201)
async def create(body: ConversationInput, request: Request, response: Response, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        existing = await db.scalar(select(Conversation).where(Conversation.owner_id == identity.user_id,
                                                             Conversation.client_request_id == body.client_request_id))
        if existing:
            if existing.title != body.title or existing.mode != body.mode:
                raise conflict()
            response.status_code = 200
            return existing
        if body.mode == Mode.ADULT_INTIMACY:
            prefs = await db.get(UserPreferences, identity.user_id)
            if not prefs or not prefs.adult_intimacy_opt_in:
                from fastapi import HTTPException
                raise HTTPException(status_code=403, detail="Adult Intimacy mode requires explicit opt-in confirmation in Profile settings.")
        value = Conversation(owner_id=identity.user_id, client_request_id=body.client_request_id, title=body.title, mode=body.mode.value)
        db.add(value)
        await db.flush()
        return ConversationOutput.model_validate(value)


@router.get("/{conversation_id}", response_model=ConversationOutput)
async def detail(conversation_id: UUID, request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        return await owned(db, conversation_id, identity.user_id)


@router.patch("/{conversation_id}", response_model=ConversationOutput)
async def edit(conversation_id: UUID, body: ConversationUpdate, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        value = await owned(db, conversation_id, identity.user_id, lock=True)
        if value.version != body.expected_version:
            raise conflict()
        if body.mode is not None or body.archived is not None:
            await invalidate_locked(db,conversation_id)
        if body.mode is not None:
            if body.mode == Mode.ADULT_INTIMACY:
                prefs = await db.get(UserPreferences, identity.user_id)
                if not prefs or not prefs.adult_intimacy_opt_in:
                    from fastapi import HTTPException
                    raise HTTPException(status_code=403, detail="Adult Intimacy mode requires explicit opt-in confirmation in Profile settings.")
            value.mode = body.mode.value
        if body.archived is not None:
            value.archived_at = utcnow() if body.archived else None
        value.version, value.updated_at = value.version + 1, utcnow()
        return ConversationOutput.model_validate(value)


@router.delete("/{conversation_id}", status_code=204)
async def delete(conversation_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        value = await owned(db, conversation_id, identity.user_id, lock=True)
        await db.delete(value)


@router.get("/{conversation_id}/messages", response_model=MessagePage)
async def history(conversation_id: UUID, request: Request, before_sequence: int | None = Query(default=None, ge=1),
                  limit: int = Query(default=50, ge=1, le=100), identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        await owned(db, conversation_id, identity.user_id)
        query = select(Message).where(Message.conversation_id == conversation_id, Message.owner_id == identity.user_id)
        if before_sequence is not None:
            query = query.where(Message.sequence < before_sequence)
        rows = (await db.scalars(query.order_by(Message.sequence.desc()).limit(limit + 1))).all()
        page = rows[:limit]
        return MessagePage(items=[MessageOutput.model_validate(v) for v in reversed(page)],
                           next_before_sequence=page[-1].sequence if len(rows) > limit else None)


@router.post("/{conversation_id}/messages", response_model=MessageOutput, status_code=201)
async def send(conversation_id: UUID, body: MessageInput, request: Request, response: Response, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        conversation = await owned(db, conversation_id, identity.user_id, lock=True)
        existing = await db.scalar(select(Message).where(Message.conversation_id == conversation_id,
                                                        Message.client_message_id == body.client_message_id))
        if existing:
            if existing.content != body.content:
                raise conflict()
            response.status_code = 200
            return existing
        await reject_active_message(db,conversation_id)
        if conversation.archived_at:
            raise ApiError(409, "archived", "Restore this conversation before adding messages.")
        value = Message(conversation_id=conversation.id, owner_id=identity.user_id, sequence=conversation.next_sequence,
                        client_message_id=body.client_message_id, content=body.content, role="user")
        db.add(value)
        conversation.next_sequence += 1
        conversation.version, conversation.updated_at = conversation.version + 1, utcnow()
        await db.flush()
        return MessageOutput.model_validate(value)


@router.patch("/{conversation_id}/messages/{message_id}/reaction", response_model=MessageOutput)
async def react_to_message(
    conversation_id: UUID,
    message_id: UUID,
    body: MessageReactionInput,
    request: Request,
    identity=Depends(mutation),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        await owned(db, conversation_id, identity.user_id)
        msg = await db.scalar(
            select(Message).where(
                Message.id == message_id,
                Message.conversation_id == conversation_id,
                Message.owner_id == identity.user_id,
            ).with_for_update()
        )
        if msg is None:
            raise ApiError(404, "not_found", "Resource not found.")
        msg.reaction = body.reaction
        await db.flush()
        return MessageOutput.model_validate(msg)
