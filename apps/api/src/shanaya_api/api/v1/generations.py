from pathlib import Path
import re
from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from starlette.responses import StreamingResponse
from sqlalchemy import select
from shanaya_api.auth.rate_limit import enforce_limit
from shanaya_api.cache.redis import redis_available
from shanaya_api.auth.sessions import authenticated, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import Generation
from shanaya_api.generations import service
from shanaya_api.generations.runner import deliver
from shanaya_api.schemas.generations import (
    GenerationInput,
    GenerationOutput,
    GenerationPage,
    InferenceStatus,
)

router = APIRouter(tags=["AI generations"])


async def status_for(adapter):
    probe = getattr(adapter, "probe", None)
    return (
        await probe()
        if probe
        else {"status": "disabled", "reason": "inference_disabled", "model_label": None}
    )


@router.get("/inference/status", response_model=InferenceStatus)
async def inference_status(request: Request, identity=Depends(authenticated)):
    return await status_for(request.app.state.inference_adapter)


@router.post(
    "/conversations/{conversation_id}/generations",
    response_model=GenerationOutput,
    status_code=201,
)
async def create_generation(
    conversation_id: UUID,
    body: GenerationInput,
    request: Request,
    response: Response,
    identity=Depends(mutation),
):
    resources = request.app.state.resources
    settings = request.app.state.settings
    # Existing idempotency keys remain recoverable during model/Redis outages.
    async with resources.sessions() as db:
        await service.scoped(db, identity.user_id, conversation_id)
        existing = await db.scalar(
            select(Generation.id).where(
                Generation.owner_id == identity.user_id,
                Generation.client_generation_id == body.client_generation_id,
            )
        )
    if not existing:
        if (await status_for(request.app.state.inference_adapter))["status"] != "ready":
            raise ApiError(
                503,
                "model_unavailable",
                "Your message is saved. The local AI model is unavailable.",
            )
        if settings.generation_rate_limit > 0:
            await enforce_limit(
                request,
                "generation",
                str(identity.user_id),
                limit=settings.generation_rate_limit,
                window=60,
            )
    result, created = await service.reserve(
        resources,
        settings,
        identity,
        conversation_id,
        body,
        request.app.state.persona_engine.config,
    )
    response.status_code = 201 if created else 200
    return result


@router.get(
    "/conversations/{conversation_id}/generations", response_model=GenerationPage
)
async def list_generations(
    conversation_id: UUID,
    request: Request,
    user_message_id: UUID | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    identity=Depends(authenticated),
):
    async with request.app.state.resources.sessions() as db:
        await service.scoped(db, identity.user_id, conversation_id)
        query = select(Generation).where(
            Generation.conversation_id == conversation_id,
            Generation.owner_id == identity.user_id,
        )
        if user_message_id:
            query = query.where(Generation.user_message_id == user_message_id)
        rows = (
            await db.scalars(
                query.order_by(
                    Generation.created_at.desc(), Generation.id.desc()
                ).limit(limit)
            )
        ).all()
        return GenerationPage(items=[await service.output(db, row) for row in rows])


@router.get(
    "/conversations/{conversation_id}/generations/{generation_id}",
    response_model=GenerationOutput,
)
async def generation_status(
    conversation_id: UUID,
    generation_id: UUID,
    request: Request,
    identity=Depends(authenticated),
):
    async with request.app.state.resources.sessions() as db:
        _, row = await service.scoped(
            db, identity.user_id, conversation_id, generation_id
        )
        return await service.output(db, row)


@router.post(
    "/conversations/{conversation_id}/generations/{generation_id}/cancel",
    response_model=GenerationOutput,
)
async def cancel_generation(
    conversation_id: UUID,
    generation_id: UUID,
    request: Request,
    identity=Depends(mutation),
):
    return await service.cancel(
        request.app.state.resources,
        request.app.state.settings,
        identity,
        conversation_id,
        generation_id,
    )


@router.post(
    "/conversations/{conversation_id}/generations/{generation_id}/stream",
    response_class=StreamingResponse,
    responses={
        200: {
            "description": "SSE frames; payloads follow PublicGenerationEvent components. Complete-response-gated delivery.",
            "content": {
                "text/event-stream": {
                    "schema": {"type": "string"},
                    "x-event-schema": {
                        "$ref": "#/components/schemas/PublicGenerationEvent"
                    },
                }
            },
        }
    },
)
async def stream_generation(
    conversation_id: UUID,
    generation_id: UUID,
    request: Request,
    identity=Depends(mutation),
):
    resources = request.app.state.resources
    settings = request.app.state.settings
    adapter = request.app.state.inference_adapter
    async with resources.sessions() as db:
        _, row = await service.scoped(
            db, identity.user_id, conversation_id, generation_id
        )
        state = await service.output(db, row)
    snapshot = None
    token = None
    if state.status not in service.TERMINAL:
        # A prior reservation consumed the quota, but starting new provider work
        # still requires the abuse-control service to be available now.
        if state.status == "pending" and not await redis_available(
            resources.redis, settings.dependency_timeout
        ):
            raise ApiError(
                503,
                "rate_limit_unavailable",
                "AI generation is temporarily unavailable.",
            )
        if (await status_for(adapter))["status"] != "ready":
            raise ApiError(
                503, "model_unavailable", "The local AI model is unavailable."
            )
        state, snapshot, token = await service.claim(
            resources,
            settings,
            identity,
            conversation_id,
            generation_id,
            request.app.state.persona_engine,
            adapter.profile,
        )
    return StreamingResponse(
        deliver(request, state, snapshot, token, identity),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store, no-transform",
            "X-Accel-Buffering": "no",
            "Referrer-Policy": "no-referrer",
        },
    )


_GENERATED_FILE_RE = re.compile(r"^[a-f0-9]{32}\.(jpg|png|webp|svg)$")


@router.get("/conversations/{conversation_id}/generated-images/{filename}")
async def get_generated_chat_image(
    conversation_id: UUID,
    filename: str,
    request: Request,
    identity=Depends(authenticated),
):
    if not _GENERATED_FILE_RE.fullmatch(filename):
        raise ApiError(404, "not_found", "Image not found.")
    async with request.app.state.resources.sessions() as db:
        await service.scoped(db, identity.user_id, conversation_id)
    media_root = Path(request.app.state.settings.media_storage_dir).resolve()
    target = (media_root / "generated" / str(conversation_id) / filename).resolve()
    if not target.is_file() or not target.is_relative_to(media_root):
        raise ApiError(404, "not_found", "Image not found.")
    return FileResponse(target, headers={"Cache-Control": "private, max-age=86400"})
