from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, func, select

from shanaya_api.auth.sessions import authenticated, lock_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import PrivateMemory, PrivateMemoryEmbedding, UserPreferences, utcnow
from shanaya_api.private_memory.crypto import decrypt, encrypt
from shanaya_api.private_memory.semantic import (
    MAX_MEMORY_NOTES, embedding_for_note, embeddings_for_notes, search_private_memories,
)
from shanaya_api.schemas.private_memory import (
    MemoryAutoToggleInput, MemoryConsentInput, MemoryCreate, MemoryOutput, MemorySearchInput,
    MemorySearchResult, MemorySemanticConsentInput, MemoryStatusOutput, MemoryUpdate,
)

router = APIRouter(prefix="/private-memory", tags=["Private memory"])


def gate_available(settings) -> bool:
    return bool(settings.private_memory_enabled and settings.private_memory_privacy_gate_approved
                and settings.memory_encryption_key is not None)


def output(row: PrivateMemory, settings) -> MemoryOutput:
    return MemoryOutput(
        id=row.id,
        title=decrypt(settings, row.encrypted_title),
        content=decrypt(settings, row.encrypted_content),
        category=row.category,
        origin=row.origin,
        memory_type=getattr(row, "memory_type", "long_term") or "long_term",
        importance=float(getattr(row, "importance", 0.7) or 0.7),
        event_at=getattr(row, "event_at", None),
        expires_at=getattr(row, "expires_at", None),
        source_conversation_id=getattr(row, "source_conversation_id", None),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def preferences(db, owner_id):
    value = await db.get(UserPreferences, owner_id)
    if value is None:
        value = UserPreferences(user_id=owner_id)
        db.add(value)
        await db.flush()
    return value


async def require_consent(db, owner_id):
    value = await db.get(UserPreferences, owner_id)
    if value is None or not value.private_memory_enabled:
        raise ApiError(403, "memory_consent_required", "Opt in before using private memory.")
    return value


async def require_semantic_consent(db, owner_id):
    value = await db.get(UserPreferences, owner_id)
    if value is None or not value.private_memory_enabled or not value.private_memory_semantic_enabled:
        raise ApiError(403, "memory_semantic_consent_required", "Opt in to local semantic processing before using semantic search.")
    return value


@router.get("/status", response_model=MemoryStatusOutput)
async def status(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        value = await db.get(UserPreferences, identity.user_id)
        consented = bool(value and value.private_memory_enabled)
        semantic_consented = bool(value and value.private_memory_semantic_enabled)
        auto_enabled = bool(value.automatic_memory_enabled if value and value.automatic_memory_enabled is not None else True)
        count = 0
        if consented:
            count = await db.scalar(select(func.count()).select_from(PrivateMemory).where(
                PrivateMemory.owner_id == identity.user_id)) or 0
        return MemoryStatusOutput(available=gate_available(request.app.state.settings),
            consented=consented, policy_version=request.app.state.settings.memory_policy_version,
            stored_count=count,
            semantic_available=bool(request.app.state.settings.private_memory_semantic_enabled
                                     and gate_available(request.app.state.settings)
                                     and request.app.state.settings.knowledge_embedding_worker_url),
            semantic_consented=semantic_consented,
            semantic_policy_version=request.app.state.settings.memory_semantic_policy_version,
            automatic_memory_enabled=auto_enabled)


@router.put("/auto-memory", response_model=MemoryStatusOutput)
async def toggle_auto_memory(body: MemoryAutoToggleInput, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        val = await preferences(db, identity.user_id)
        val.automatic_memory_enabled = body.enabled
    return await status(request, identity)


@router.put("/consent", response_model=MemoryStatusOutput)
async def consent(body: MemoryConsentInput, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    if body.enabled and not gate_available(settings):
        raise ApiError(403, "memory_gate_closed", "Private memory is not enabled pending the privacy/security review.")
    if body.enabled and body.policy_version != settings.memory_policy_version:
        raise ApiError(409, "memory_policy_changed", "Review the current private memory notice before opting in.")
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, settings, recent=body.enabled)
        value = await preferences(db, identity.user_id)
        if body.enabled:
            value.private_memory_enabled = True
            value.private_memory_consent_at = utcnow()
            value.private_memory_consent_version = settings.memory_policy_version
        else:
            value.private_memory_semantic_enabled = False
            value.private_memory_semantic_consent_at = None
            value.private_memory_semantic_consent_version = None
            value.private_memory_enabled = False
            value.private_memory_consent_at = None
            value.private_memory_consent_version = None
            await db.execute(delete(PrivateMemory).where(PrivateMemory.owner_id == identity.user_id))
    return await status(request, identity)


@router.put("/semantic-consent", response_model=MemoryStatusOutput)
async def semantic_consent(body: MemorySemanticConsentInput, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    if body.enabled and not settings.private_memory_semantic_enabled:
        raise ApiError(403, "memory_search_disabled", "Private semantic search is unavailable pending review.")
    if body.enabled and not gate_available(settings):
        raise ApiError(403, "memory_gate_closed", "Private memory is not enabled pending the privacy/security review.")
    if body.enabled and body.policy_version != settings.memory_semantic_policy_version:
        raise ApiError(409, "memory_policy_changed", "Review the current semantic-memory notice before opting in.")
    embedded = {}
    observed = {}
    if body.enabled:
        async with request.app.state.resources.sessions() as db, db.begin():
            await lock_identity(db, identity, settings, recent=True)
            value = await preferences(db, identity.user_id)
            if not value.private_memory_enabled:
                raise ApiError(403, "memory_consent_required", "Enable manual private memory before semantic processing.")
            rows = (await db.scalars(select(PrivateMemory).where(
                PrivateMemory.owner_id == identity.user_id).order_by(PrivateMemory.id))).all()
            if len(rows) > MAX_MEMORY_NOTES:
                raise ApiError(409, "memory_limit_reached", "Remove saved notes before enabling semantic search.")
            observed = {row.id: row.updated_at for row in rows}
            notes = [{"id": row.id, "title": decrypt(settings, row.encrypted_title),
                      "content": decrypt(settings, row.encrypted_content)} for row in rows]
        if notes:
            embedded = await embeddings_for_notes(
                settings, request.app.state.knowledge_embedding_provider, notes,
            )

        async with request.app.state.resources.sessions() as db, db.begin():
            await lock_identity(db, identity, settings, recent=True)
            value = await preferences(db, identity.user_id)
            if not value.private_memory_enabled:
                raise ApiError(403, "memory_consent_required", "Enable manual private memory before semantic processing.")
            rows = (await db.scalars(select(PrivateMemory).where(
                PrivateMemory.owner_id == identity.user_id).order_by(PrivateMemory.id).with_for_update())).all()
            if {row.id: row.updated_at for row in rows} != observed:
                raise ApiError(409, "memory_changed", "Private notes changed during indexing. Review and try again.")
            value.private_memory_semantic_enabled = True
            value.private_memory_semantic_consent_at = utcnow()
            value.private_memory_semantic_consent_version = settings.memory_semantic_policy_version
            await db.execute(delete(PrivateMemoryEmbedding).where(
                PrivateMemoryEmbedding.owner_id == identity.user_id))
            now = utcnow()
            for row in rows:
                values = embedded.get(row.id)
                if values is not None:
                    db.add(PrivateMemoryEmbedding(
                        memory_id=row.id, owner_id=identity.user_id, created_at=now, **values,
                    ))
    else:
        async with request.app.state.resources.sessions() as db, db.begin():
            await lock_identity(db, identity, settings, recent=False)
            value = await preferences(db, identity.user_id)
            value.private_memory_semantic_enabled = False
            value.private_memory_semantic_consent_at = None
            value.private_memory_semantic_consent_version = None
            await db.execute(delete(PrivateMemoryEmbedding).where(
                PrivateMemoryEmbedding.owner_id == identity.user_id))
    return await status(request, identity)


@router.get("", response_model=list[MemoryOutput])
async def list_memories(request: Request, identity=Depends(authenticated)):
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db:
        await require_consent(db, identity.user_id)
        rows = (await db.scalars(select(PrivateMemory).where(
            PrivateMemory.owner_id == identity.user_id).order_by(
            PrivateMemory.updated_at.desc(), PrivateMemory.id))).all()
        return [output(row, settings) for row in rows]


@router.post("", response_model=MemoryOutput, status_code=201)
async def create_memory(body: MemoryCreate, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    if not gate_available(settings):
        raise ApiError(403, "memory_gate_closed", "Private memory is not enabled pending the privacy/security review.")
    embedding_values = None
    async with request.app.state.resources.sessions() as db:
        preferences = await db.get(UserPreferences, identity.user_id)
        note_count = await db.scalar(select(func.count()).select_from(PrivateMemory).where(
            PrivateMemory.owner_id == identity.user_id)) or 0
        if note_count >= MAX_MEMORY_NOTES:
            raise ApiError(409, "memory_limit_reached", "Delete a saved note before adding another.")
        should_embed = bool(settings.private_memory_semantic_enabled and preferences
                            and preferences.private_memory_enabled and preferences.private_memory_semantic_enabled)
    if settings.private_memory_semantic_enabled:
        if should_embed:
            embedding_values = await embedding_for_note(
                settings, request.app.state.knowledge_embedding_provider,
                body.title, body.content,
            )
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, settings)
        await require_consent(db, identity.user_id)
        current_count = await db.scalar(select(func.count()).select_from(PrivateMemory).where(
            PrivateMemory.owner_id == identity.user_id)) or 0
        if current_count >= MAX_MEMORY_NOTES:
            raise ApiError(409, "memory_limit_reached", "Delete a saved note before adding another.")
        if embedding_values is not None:
            await require_semantic_consent(db, identity.user_id)
        now = utcnow()
        row = PrivateMemory(id=uuid4(), owner_id=identity.user_id,
            encrypted_title=encrypt(settings, body.title.strip()),
            encrypted_content=encrypt(settings, body.content.strip()),
            category=body.category, origin="user_authored", created_at=now, updated_at=now)
        db.add(row); await db.flush()
        if embedding_values is not None:
            db.add(PrivateMemoryEmbedding(
                memory_id=row.id, owner_id=identity.user_id,
                created_at=now, **embedding_values,
            ))
        result = output(row, settings)
    return result


@router.patch("/{memory_id}", response_model=MemoryOutput)
async def edit_memory(memory_id: UUID, body: MemoryUpdate, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    if not gate_available(settings):
        raise ApiError(403, "memory_gate_closed", "Private memory editing is paused pending the privacy/security review.")
    embedding_values = None
    observed_updated_at = None
    if settings.private_memory_semantic_enabled and (body.title is not None or body.content is not None):
        async with request.app.state.resources.sessions() as db:
            preferences = await db.get(UserPreferences, identity.user_id)
            if preferences and preferences.private_memory_semantic_enabled:
                existing = await db.scalar(select(PrivateMemory).where(
                    PrivateMemory.id == memory_id, PrivateMemory.owner_id == identity.user_id))
                if existing is None:
                    raise ApiError(404, "not_found", "Resource not found.")
                title = body.title if body.title is not None else decrypt(settings, existing.encrypted_title)
                content = body.content if body.content is not None else decrypt(settings, existing.encrypted_content)
                observed_updated_at = existing.updated_at
        if observed_updated_at is not None:
            embedding_values = await embedding_for_note(
                settings, request.app.state.knowledge_embedding_provider, title, content,
            )
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, settings)
        await require_consent(db, identity.user_id)
        if embedding_values is not None:
            await require_semantic_consent(db, identity.user_id)
        row = await db.scalar(select(PrivateMemory).where(
            PrivateMemory.id == memory_id, PrivateMemory.owner_id == identity.user_id).with_for_update())
        if row is None:
            raise ApiError(404, "not_found", "Resource not found.")
        if observed_updated_at is not None and row.updated_at != observed_updated_at:
            raise ApiError(409, "memory_changed", "This note changed during the update. Reload it and try again.")
        if body.title is not None:
            row.encrypted_title = encrypt(settings, body.title.strip())
        if body.content is not None:
            row.encrypted_content = encrypt(settings, body.content.strip())
        if body.category is not None:
            row.category = body.category
        row.updated_at = utcnow()
        if embedding_values is not None:
            embedding = await db.get(PrivateMemoryEmbedding, memory_id)
            if embedding is None:
                embedding = PrivateMemoryEmbedding(memory_id=memory_id, owner_id=identity.user_id,
                                                   created_at=row.updated_at, **embedding_values)
                db.add(embedding)
            else:
                for key, value in embedding_values.items():
                    setattr(embedding, key, value)
                embedding.created_at = row.updated_at
        result = output(row, settings)
    return result


@router.post("/search", response_model=list[MemorySearchResult])
async def search_memories(body: MemorySearchInput, request: Request, identity=Depends(authenticated)):
    settings = request.app.state.settings
    if not settings.private_memory_semantic_enabled or not gate_available(settings):
        raise ApiError(403, "memory_search_disabled", "Private semantic search is unavailable pending review.")
    async with request.app.state.resources.sessions() as db:
        await require_semantic_consent(db, identity.user_id)
    async with request.app.state.resources.sessions() as db:
        results = await search_private_memories(
            db, settings, request.app.state.knowledge_embedding_provider,
            identity.user_id, body.query, body.limit,
        )
        return results


@router.get("/export", response_model=list[MemoryOutput])
async def export_memories(request: Request, identity=Depends(authenticated)):
    return await list_memories(request, identity)


@router.delete("", status_code=204)
async def delete_all_memories(request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        await db.execute(delete(PrivateMemoryEmbedding).where(PrivateMemoryEmbedding.owner_id == identity.user_id))
        await db.execute(delete(PrivateMemory).where(PrivateMemory.owner_id == identity.user_id))


@router.delete("/{memory_id}", status_code=204)
async def delete_memory(memory_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        row = await db.scalar(select(PrivateMemory).where(
            PrivateMemory.id == memory_id, PrivateMemory.owner_id == identity.user_id).with_for_update())
        if row is None:
            raise ApiError(404, "not_found", "Resource not found.")
        await db.delete(row)
