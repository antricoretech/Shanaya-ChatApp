"""Admin AI Inspector API: conversations, transcripts, long/short-term memories, extraction & recall diagnostics."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select

from shanaya_api.ai_inspector.exporter import build_conversation_export
from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    Conversation,
    ConversationExport,
    Generation,
    MemoryExtractionLog,
    MemoryRetrievalDiagnostic,
    Message,
    PrivateMemory,
    ResponseIssue,
    User,
    UserPreferences,
    utcnow,
)
from shanaya_api.private_memory.crypto import decrypt, encrypt
from shanaya_api.private_memory.durable_queue import get_memory_queue_health, process_durable_memory_jobs

router = APIRouter(prefix="/ai-inspector", tags=["admin-ai-inspector"])


class AdminMemoryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=500)
    category: Literal["preference", "fact", "boundary", "goal", "other"] = "fact"
    memory_type: Literal["long_term", "short_term"] = "long_term"
    importance: float = Field(default=0.8, ge=0.0, le=1.0)
    event_at: datetime | None = None
    expires_at: datetime | None = None
    source_conversation_id: UUID | None = None


class AdminMemoryPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    content: str | None = Field(default=None, min_length=1, max_length=500)
    category: Literal["preference", "fact", "boundary", "goal", "other"] | None = None
    memory_type: Literal["long_term", "short_term"] | None = None
    importance: float | None = Field(default=None, ge=0.0, le=1.0)
    event_at: datetime | None = None
    expires_at: datetime | None = None


def _serialize_admin_memory(row: PrivateMemory, settings: Any) -> dict[str, Any]:
    now = utcnow()
    exp = row.expires_at
    is_expired = bool(exp is not None and exp <= now)
    return {
        "id": str(row.id),
        "owner_id": str(row.owner_id),
        "title": decrypt(settings, row.encrypted_title),
        "content": decrypt(settings, row.encrypted_content),
        "category": row.category,
        "origin": row.origin,
        "memory_type": row.memory_type or "long_term",
        "importance": float(row.importance or 0.7),
        "event_at": row.event_at.isoformat() if row.event_at else None,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "is_expired": is_expired,
        "source_conversation_id": str(row.source_conversation_id) if row.source_conversation_id else None,
        "last_recalled_at": row.last_recalled_at.isoformat() if row.last_recalled_at else None,
        "recall_count": int(row.recall_count or 0),
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


@router.get("/conversations")
async def list_inspector_conversations(
    request: Request,
    search: str = Query("", max_length=120),
    mode: str = Query("", max_length=32),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        stmt = (
            select(Conversation, User.email, User.display_name)
            .join(User, User.id == Conversation.owner_id)
            .order_by(Conversation.updated_at.desc())
        )
        if mode.strip():
            stmt = stmt.where(Conversation.mode == mode.strip())
        if search.strip():
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                (User.email.ilike(q))
                | (User.display_name.ilike(q))
                | (Conversation.title.ilike(q))
            )

        rows = (await db.execute(stmt.offset(offset).limit(limit))).all()
        items = []
        for conv, email, dname in rows:
            msg_count = (await db.scalar(select(func.count(Message.id)).where(Message.conversation_id == conv.id))) or 0
            mem_count = (await db.scalar(select(func.count(PrivateMemory.id)).where(PrivateMemory.owner_id == conv.owner_id))) or 0
            items.append({
                "id": str(conv.id),
                "owner_id": str(conv.owner_id),
                "user_email": email,
                "user_display_name": dname,
                "title": conv.title,
                "mode": conv.mode,
                "message_count": int(msg_count),
                "user_memory_count": int(mem_count),
                "archived": conv.archived_at is not None,
                "updated_at": conv.updated_at.isoformat(),
                "created_at": conv.created_at.isoformat(),
            })

    return {"items": items, "limit": limit, "offset": offset}


@router.get("/conversations/{conversation_id}")
async def get_inspector_conversation_detail(
    request: Request,
    conversation_id: UUID,
    q: str = Query("", max_length=120),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin: AdminIdentity = Depends(require_admin("audit:read")),
):
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = (
            await db.execute(
                select(Conversation, User.email, User.display_name)
                .join(User, User.id == Conversation.owner_id)
                .where(Conversation.id == conversation_id)
            )
        ).first()
        if not row:
            raise ApiError(404, "conversation_not_found", "Conversation not found.")
        conv, email, dname = row

        msg_stmt = select(Message).where(Message.conversation_id == conversation_id)
        if q.strip():
            msg_stmt = msg_stmt.where(Message.content.ilike(f"%{q.strip()}%"))
        total_messages = (
            await db.scalar(select(func.count()).select_from(msg_stmt.subquery()))
        ) or 0
        messages = (
            await db.scalars(msg_stmt.order_by(Message.sequence.asc()).offset(offset).limit(limit))
        ).all()

        pref = await db.get(UserPreferences, conv.owner_id)
        mem_rows = (
            await db.scalars(
                select(PrivateMemory)
                .where(PrivateMemory.owner_id == conv.owner_id)
                .order_by(PrivateMemory.updated_at.desc())
                .limit(100)
            )
        ).all()

        memories = []
        for m in mem_rows:
            try:
                memories.append(_serialize_admin_memory(m, settings))
            except Exception:
                continue

        diag_rows = (
            await db.scalars(
                select(MemoryRetrievalDiagnostic)
                .where(MemoryRetrievalDiagnostic.conversation_id == conversation_id)
                .order_by(MemoryRetrievalDiagnostic.created_at.desc())
                .limit(30)
            )
        ).all()
        diagnostics = [
            {
                "id": str(d.id),
                "generation_id": str(d.generation_id) if d.generation_id else None,
                "strategy": d.strategy,
                "candidate_count": d.candidate_count,
                "selected_count": d.selected_count,
                "selected_memory_ids": d.selected_memory_ids,
                "latency_ms": d.latency_ms,
                "degraded_reason": d.degraded_reason,
                "created_at": d.created_at.isoformat(),
            }
            for d in diag_rows
        ]

        await log_admin_action(
            db,
            admin,
            "ai_inspector.view_transcript",
            "conversation",
            str(conversation_id),
            {"owner_id": str(conv.owner_id), "search_used": bool(q.strip())},
        )

    return {
        "conversation": {
            "id": str(conv.id),
            "owner_id": str(conv.owner_id),
            "user_email": email,
            "user_display_name": dname,
            "title": conv.title,
            "mode": conv.mode,
            "version": conv.version,
            "consent": {
                "private_memory_enabled": bool(pref and pref.private_memory_enabled),
                "automatic_memory_enabled": bool(pref.automatic_memory_enabled if pref and pref.automatic_memory_enabled is not None else True),
                "semantic_enabled": bool(pref and pref.private_memory_semantic_enabled),
            },
            "created_at": conv.created_at.isoformat(),
            "updated_at": conv.updated_at.isoformat(),
        },
        "transcript": {
            "total": int(total_messages),
            "limit": limit,
            "offset": offset,
            "items": [
                {
                    "id": str(m.id),
                    "sequence": m.sequence,
                    "role": m.role,
                    "content": m.content,
                    "generation_id": str(m.generation_id) if m.generation_id else None,
                    "created_at": m.created_at.isoformat(),
                }
                for m in messages
            ],
        },
        "memories": {
            "long_term": [m for m in memories if m["memory_type"] == "long_term"],
            "short_term": [m for m in memories if m["memory_type"] == "short_term"],
        },
        "retrieval_diagnostics": diagnostics,
    }


@router.post("/users/{user_id}/memories", status_code=201)
async def admin_create_memory(
    request: Request,
    user_id: UUID,
    body: AdminMemoryCreate,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    settings = request.app.state.settings
    if settings.memory_encryption_key is None:
        raise ApiError(422, "memory_key_missing", "Memory encryption key is not configured.")
    now = utcnow()
    new_id = uuid4()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        row = PrivateMemory(
            id=new_id,
            owner_id=user_id,
            encrypted_title=encrypt(settings, body.title.strip()),
            encrypted_content=encrypt(settings, body.content.strip()),
            category=body.category,
            origin="user_authored",
            memory_type=body.memory_type,
            source_conversation_id=body.source_conversation_id,
            importance=body.importance,
            event_at=body.event_at,
            expires_at=body.expires_at,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        await db.flush()
        await log_admin_action(
            db,
            admin,
            "ai_inspector.memory_create",
            "private_memory",
            str(new_id),
            {"owner_id": str(user_id), "memory_type": body.memory_type},
        )
        return _serialize_admin_memory(row, settings)


@router.patch("/memories/{memory_id}")
async def admin_update_memory(
    request: Request,
    memory_id: UUID,
    body: AdminMemoryPatch,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    settings = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(PrivateMemory, memory_id)
        if not row:
            raise ApiError(404, "memory_not_found", "Memory not found.")
        if body.title is not None:
            row.encrypted_title = encrypt(settings, body.title.strip())
        if body.content is not None:
            row.encrypted_content = encrypt(settings, body.content.strip())
        if body.category is not None:
            row.category = body.category
        if body.memory_type is not None:
            row.memory_type = body.memory_type
        if body.importance is not None:
            row.importance = body.importance
        if body.event_at is not None:
            row.event_at = body.event_at
        if body.expires_at is not None:
            row.expires_at = body.expires_at
        row.updated_at = utcnow()
        await log_admin_action(
            db,
            admin,
            "ai_inspector.memory_update",
            "private_memory",
            str(memory_id),
            {"owner_id": str(row.owner_id)},
        )
        return _serialize_admin_memory(row, settings)


@router.delete("/memories/{memory_id}")
async def admin_delete_memory(
    request: Request,
    memory_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(PrivateMemory, memory_id)
        if not row:
            raise ApiError(404, "memory_not_found", "Memory not found.")
        owner_id = row.owner_id
        await db.delete(row)
        await log_admin_action(
            db,
            admin,
            "ai_inspector.memory_delete",
            "private_memory",
            str(memory_id),
            {"owner_id": str(owner_id)},
        )
    return {"deleted": True, "id": str(memory_id)}


@router.get("/operations")
async def get_inspector_operations(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    resources = request.app.state.resources
    queue_health = await get_memory_queue_health(resources.redis)
    now = utcnow()
    async with resources.sessions() as db:
        ext_rows = (
            await db.scalars(
                select(MemoryExtractionLog).order_by(MemoryExtractionLog.created_at.desc()).limit(40)
            )
        ).all()
        diag_rows = (
            await db.scalars(
                select(MemoryRetrievalDiagnostic).order_by(MemoryRetrievalDiagnostic.created_at.desc()).limit(40)
            )
        ).all()
        expired_count = (
            await db.scalar(
                select(func.count(PrivateMemory.id)).where(
                    PrivateMemory.expires_at.is_not(None),
                    PrivateMemory.expires_at <= now,
                )
            )
        ) or 0
        total_memories = (await db.scalar(select(func.count(PrivateMemory.id)))) or 0
        short_term_active = (
            await db.scalar(
                select(func.count(PrivateMemory.id)).where(
                    PrivateMemory.memory_type == "short_term",
                    (PrivateMemory.expires_at.is_(None)) | (PrivateMemory.expires_at > now),
                )
            )
        ) or 0

    return {
        "queue_health": queue_health,
        "stats": {
            "total_memories": int(total_memories),
            "short_term_active": int(short_term_active),
            "expired_pending_cleanup": int(expired_count),
        },
        "extraction_logs": [
            {
                "id": str(e.id),
                "owner_id": str(e.owner_id),
                "conversation_id": str(e.conversation_id) if e.conversation_id else None,
                "job_id": e.job_id,
                "status": e.status,
                "extracted_count": e.extracted_count,
                "updated_count": e.updated_count,
                "memory_type": e.memory_type,
                "summary": e.summary,
                "error_message": e.error_message,
                "attempts": e.attempts,
                "created_at": e.created_at.isoformat(),
            }
            for e in ext_rows
        ],
        "retrieval_diagnostics": [
            {
                "id": str(d.id),
                "owner_id": str(d.owner_id),
                "conversation_id": str(d.conversation_id) if d.conversation_id else None,
                "generation_id": str(d.generation_id) if d.generation_id else None,
                "strategy": d.strategy,
                "candidate_count": d.candidate_count,
                "selected_count": d.selected_count,
                "latency_ms": d.latency_ms,
                "degraded_reason": d.degraded_reason,
                "created_at": d.created_at.isoformat(),
            }
            for d in diag_rows
        ],
    }


@router.post("/operations/process-queue")
async def admin_process_memory_queue(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    resources = request.app.state.resources
    settings = request.app.state.settings
    processed = await process_durable_memory_jobs(
        resources,
        settings,
        getattr(request.app.state, "knowledge_embedding_provider", None),
        max_jobs=25,
    )
    now = utcnow()
    async with resources.sessions() as db, db.begin():
        purged_res = await db.execute(
            delete(PrivateMemory).where(
                PrivateMemory.expires_at.is_not(None),
                PrivateMemory.expires_at <= now,
            )
        )
        purged = int(getattr(purged_res, "rowcount", 0) or 0)
        await log_admin_action(
            db,
            admin,
            "ai_inspector.process_queue",
            "memory_queue",
            "durable_queue",
            {"processed_jobs": processed, "purged_expired": purged},
        )
    return {"processed_jobs": processed, "purged_expired": purged}


class ConversationExportRequest(BaseModel):
    format: Literal["json", "txt", "csv", "md", "zip"] = "zip"
    redact: bool = True
    start_sequence: int | None = Field(default=None, ge=1)
    end_sequence: int | None = Field(default=None, ge=1)
    flagged_message_id: UUID | None = None
    investigation_note: str | None = Field(default=None, max_length=2000)


class ResponseIssuePatch(BaseModel):
    status: Literal["open", "investigating", "resolved", "false_positive", "expected_behavior"] | None = None
    investigation_note: str | None = Field(default=None, max_length=2000)
    resolution_ref: str | None = Field(default=None, max_length=200)


@router.get("/issues")
async def list_response_issues(
    request: Request,
    search: str = Query("", max_length=120),
    category: str = Query("", max_length=48),
    severity: str = Query("", max_length=16),
    status: str = Query("", max_length=24),
    provider: str = Query("", max_length=48),
    model: str = Query("", max_length=120),
    mode: str = Query("", max_length=24),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        stmt = select(ResponseIssue).order_by(ResponseIssue.last_seen_at.desc())
        if category.strip():
            stmt = stmt.where(ResponseIssue.category == category.strip())
        if severity.strip():
            stmt = stmt.where(ResponseIssue.severity == severity.strip())
        if status.strip():
            stmt = stmt.where(ResponseIssue.status == status.strip())
        if provider.strip():
            stmt = stmt.where(ResponseIssue.provider == provider.strip())
        if model.strip():
            stmt = stmt.where(ResponseIssue.model == model.strip())
        if mode.strip():
            stmt = stmt.where(ResponseIssue.conversation_mode == mode.strip())
        if search.strip():
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                (ResponseIssue.user_snippet.ilike(q))
                | (ResponseIssue.assistant_snippet.ilike(q))
                | (ResponseIssue.investigation_note.ilike(q))
            )
        total = (await db.scalar(select(func.count()).select_from(stmt.subquery()))) or 0
        rows = (await db.scalars(stmt.offset(offset).limit(limit))).all()

    return {
        "total": int(total),
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": str(r.id),
                "signature": r.signature,
                "owner_id": str(r.owner_id) if r.owner_id else None,
                "conversation_id": str(r.conversation_id) if r.conversation_id else None,
                "message_id": str(r.message_id) if r.message_id else None,
                "generation_id": str(r.generation_id) if r.generation_id else None,
                "category": r.category,
                "severity": r.severity,
                "status": r.status,
                "provider": r.provider,
                "model": r.model,
                "conversation_mode": r.conversation_mode,
                "occurrence_count": r.occurrence_count,
                "user_snippet": r.user_snippet,
                "assistant_snippet": r.assistant_snippet,
                "investigation_note": r.investigation_note,
                "resolution_ref": r.resolution_ref,
                "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
                "first_seen_at": r.first_seen_at.isoformat(),
                "last_seen_at": r.last_seen_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.patch("/issues/{issue_id}")
async def update_response_issue(
    request: Request,
    issue_id: UUID,
    body: ResponseIssuePatch,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(ResponseIssue, issue_id)
        if not row:
            raise ApiError(404, "issue_not_found", "Response issue not found.")
        if body.status is not None:
            row.status = body.status
            if body.status in ("resolved", "false_positive", "expected_behavior"):
                row.resolved_by_admin_id = admin.admin_id
                row.resolved_at = now
        if body.investigation_note is not None:
            row.investigation_note = body.investigation_note.strip()
        if body.resolution_ref is not None:
            row.resolution_ref = body.resolution_ref.strip()
        row.updated_at = now
        await log_admin_action(
            db,
            admin,
            "ai_inspector.issue_update",
            "response_issue",
            str(issue_id),
            {"status": row.status, "resolution_ref": row.resolution_ref},
        )
        return {
            "id": str(row.id),
            "status": row.status,
            "investigation_note": row.investigation_note,
            "resolution_ref": row.resolution_ref,
            "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
        }


@router.post("/conversations/{conversation_id}/export")
async def export_inspector_conversation(
    request: Request,
    conversation_id: UUID,
    body: ConversationExportRequest,
    admin: AdminIdentity = Depends(require_admin("audit:read")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        row = (
            await db.execute(
                select(Conversation, User.email, User.display_name)
                .join(User, User.id == Conversation.owner_id)
                .where(Conversation.id == conversation_id)
            )
        ).first()
        if not row:
            raise ApiError(404, "conversation_not_found", "Conversation not found.")
        conv, email, dname = row

        msg_stmt = select(Message).where(Message.conversation_id == conversation_id)
        if body.start_sequence is not None:
            msg_stmt = msg_stmt.where(Message.sequence >= body.start_sequence)
        if body.end_sequence is not None:
            msg_stmt = msg_stmt.where(Message.sequence <= body.end_sequence)
        msgs = (await db.scalars(msg_stmt.order_by(Message.sequence.asc()))).all()

        gens = (
            await db.scalars(
                select(Generation).where(Generation.conversation_id == conversation_id).order_by(Generation.created_at.asc())
            )
        ).all()
        diags = (
            await db.scalars(
                select(MemoryRetrievalDiagnostic)
                .where(MemoryRetrievalDiagnostic.conversation_id == conversation_id)
                .order_by(MemoryRetrievalDiagnostic.created_at.asc())
            )
        ).all()

        export_id = uuid4()
        db.add(
            ConversationExport(
                id=export_id,
                conversation_id=conversation_id,
                owner_id=conv.owner_id,
                created_by_admin_id=admin.admin_id,
                format=body.format,
                redacted=body.redact,
                flagged_message_id=body.flagged_message_id,
                investigation_note=body.investigation_note,
                expires_at=now + timedelta(hours=24),
                created_at=now,
            )
        )
        await log_admin_action(
            db,
            admin,
            "ai_inspector.export_conversation",
            "conversation",
            str(conversation_id),
            {"export_id": str(export_id), "format": body.format, "redacted": body.redact},
        )

    payload, media_type, filename = build_conversation_export(
        conversation={
            "id": str(conv.id),
            "owner_id": str(conv.owner_id),
            "user_email": email,
            "user_display_name": dname,
            "title": conv.title,
            "mode": conv.mode,
            "created_at": conv.created_at.isoformat(),
        },
        messages=[
            {
                "id": str(m.id),
                "sequence": m.sequence,
                "role": m.role,
                "content": m.content,
                "generation_id": str(m.generation_id) if m.generation_id else None,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
        generations=[
            {
                "id": str(g.id),
                "status": g.status,
                "selected_mode": g.selected_mode,
                "effective_style": g.effective_style,
                "persona_version": g.persona_version,
                "prompt_version": g.prompt_version,
                "policy_version": g.policy_version,
                "error_code": g.error_code,
                "timings": g.timings or "not_recorded",
                "created_at": g.created_at.isoformat(),
            }
            for g in gens
        ],
        retrieval_diagnostics=[
            {
                "id": str(d.id),
                "generation_id": str(d.generation_id) if d.generation_id else None,
                "strategy": d.strategy,
                "candidate_count": d.candidate_count,
                "selected_count": d.selected_count,
                "selected_memory_ids": d.selected_memory_ids,
                "latency_ms": d.latency_ms,
                "degraded_reason": d.degraded_reason,
                "created_at": d.created_at.isoformat(),
            }
            for d in diags
        ],
        export_format=body.format,
        redact=body.redact,
        flagged_message_id=str(body.flagged_message_id) if body.flagged_message_id else None,
        investigation_note=body.investigation_note,
        app_revision=getattr(request.app.state.settings, "prompt_version", None),
    )

    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

