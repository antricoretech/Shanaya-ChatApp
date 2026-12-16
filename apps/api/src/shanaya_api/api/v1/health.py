import asyncio

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from shanaya_api.cache.redis import redis_available
from shanaya_api.core.errors import error_response
from shanaya_api.db.session import get_resources
from shanaya_api.schemas.foundation import DependencyChecks, ErrorDetail, ErrorResponse, HealthResponse, ReadyResponse

router = APIRouter(tags=["operations"])


async def database_status(engine, heads: set[str], timeout: float, rag_enabled: bool = False) -> tuple[str, str]:
    try:
        async with asyncio.timeout(timeout):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
                exists = await connection.scalar(text("SELECT to_regclass('public.alembic_version')"))
                if exists is None:
                    return "ok", "not_current"
                applied = set((await connection.execute(text("SELECT version_num FROM alembic_version"))).scalars())
                accepted = heads | ({"0012_private_memory_semantic", "0013_expand_knowledge_languages"} if not rag_enabled else {"0013_expand_knowledge_languages"})
                is_valid = bool(applied and applied.issubset(accepted))
                return "ok", "ok" if is_valid else "not_current"
    except (SQLAlchemyError, OSError, TimeoutError):
        return "unavailable", "unavailable"


@router.get("/health", response_model=HealthResponse, operation_id="getHealth")
async def health() -> HealthResponse:
    return HealthResponse()


@router.get("/ready", response_model=ReadyResponse, operation_id="getReadiness",
            responses={503: {"model": ErrorResponse}})
async def ready(request: Request, resources=Depends(get_resources)):
    settings = request.app.state.settings
    rag_enabled = bool(settings.knowledge_rag_enabled)
    (database, migrations), redis_ok = await asyncio.gather(
        database_status(resources.engine, request.app.state.migration_heads, settings.dependency_timeout, rag_enabled=rag_enabled),
        redis_available(resources.redis, settings.dependency_timeout),
    )
    checks = DependencyChecks(database=database, migrations=migrations,
                              redis="ok" if redis_ok else "unavailable")
    failed = database != "ok" or migrations != "ok" or (settings.redis_required and not redis_ok)
    if failed:
        details = [ErrorDetail(code=value, location=[key]) for key, value in checks.model_dump().items() if value != "ok"]
        return error_response(503, "not_ready", "Required services are unavailable.", details)
    return ReadyResponse(status="ready" if redis_ok else "degraded", checks=checks)
