"""Admin system health diagnostic endpoint and service probes."""
from __future__ import annotations

import time

import httpx
from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, require_admin
from shanaya_api.schemas.admin import AdminServiceHealth

router = APIRouter()


@router.get("/system/health", response_model=list[AdminServiceHealth])
async def get_system_health(request: Request, admin: AdminIdentity = Depends(require_admin("health:read"))):
    return await probe_all_services(request)


async def probe_all_services(request: Request) -> list[AdminServiceHealth]:
    services: list[AdminServiceHealth] = []
    settings = request.app.state.settings

    services.append(AdminServiceHealth(
        name="FastAPI Application",
        status="healthy",
        details="Operational (version 0.1.0)",
    ))

    try:
        t0 = time.monotonic()
        async with request.app.state.resources.sessions() as db:
            await db.execute(select(func.now()))
        latency = (time.monotonic() - t0) * 1000
        services.append(AdminServiceHealth(
            name="PostgreSQL 17 (pgvector 0.8.7)",
            status="healthy",
            details="Connected & responsive",
            latency_ms=round(latency, 2),
        ))
    except Exception as exc:
        services.append(AdminServiceHealth(
            name="PostgreSQL Database",
            status="unavailable",
            details=f"Connection failure: {type(exc).__name__}",
        ))

    try:
        t0 = time.monotonic()
        redis = request.app.state.resources.redis
        await redis.ping()
        latency = (time.monotonic() - t0) * 1000
        services.append(AdminServiceHealth(
            name="Redis 8 (Alpine)",
            status="healthy",
            details="Connected & responsive",
            latency_ms=round(latency, 2),
        ))
    except Exception as exc:
        services.append(AdminServiceHealth(
            name="Redis Cache",
            status="unavailable",
            details=f"Ping failure: {type(exc).__name__}",
        ))

    try:
        t0 = time.monotonic()
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get("http://127.0.0.1:19050/api/v1/info")
            latency = (time.monotonic() - t0) * 1000
            if resp.status_code == 200:
                services.append(AdminServiceHealth(
                    name="Mailpit Email Inbox",
                    status="healthy",
                    details="Loopback mailer operational",
                    latency_ms=round(latency, 2),
                ))
            else:
                services.append(AdminServiceHealth(name="Mailpit", status="degraded", details=f"HTTP {resp.status_code}"))
    except Exception:
        services.append(AdminServiceHealth(name="Mailpit Email Inbox", status="unavailable", details="Not responding on 19050"))

    if settings.llm_enabled and settings.llm_base_url:
        services.append(AdminServiceHealth(
            name=f"Cloud LLM ({settings.llm_model})",
            status="healthy",
            details=f"Configured via {settings.llm_provider} (image: {settings.image_provider_mode})",
        ))
    else:
        services.append(AdminServiceHealth(
            name="Cloud LLM",
            status="disabled",
            details="LLM inference disabled",
        ))

    if settings.knowledge_embedding_worker_url:
        try:
            t0 = time.monotonic()
            async with httpx.AsyncClient(timeout=1.5) as client:
                resp = await client.get(f"{settings.knowledge_embedding_worker_url}/health")
                latency = (time.monotonic() - t0) * 1000
                if resp.status_code == 200:
                    services.append(AdminServiceHealth(
                        name="Qwen3 Embedding Worker",
                        status="healthy",
                        details="CPU loopback client active",
                        latency_ms=round(latency, 2),
                    ))
                else:
                    services.append(AdminServiceHealth(name="Embedding Worker", status="degraded", details=f"HTTP {resp.status_code}"))
        except Exception:
            services.append(AdminServiceHealth(name="Embedding Worker", status="unavailable", details="Worker not responding"))
    else:
        services.append(AdminServiceHealth(
            name="Qwen3 Embedding Worker",
            status="disabled",
            details="Disabled by operator gate (SHANAYA_KNOWLEDGE_RAG_ENABLED=false)",
        ))

    return services
