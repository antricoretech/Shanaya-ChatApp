from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from shanaya_api.api.v1.generations import router as generation_router
from shanaya_api.inference.openai_compatible import OpenAICompatibleAdapter
from shanaya_api.api.v1.persona import router as persona_router
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.service import PersonaEngine
from shanaya_api.inference.disabled import DisabledInferenceAdapter
from shanaya_api.api.v1.health import router
from shanaya_api.api.v1.auth import router as auth_router
from shanaya_api.api.v1.accounts import router as account_router
from shanaya_api.api.v1.conversations import router as conversation_router
from shanaya_api.api.v1.catalog import router as catalog_router
from shanaya_api.api.v1.membership import router as membership_router
from shanaya_api.api.v1.private_memory import router as private_memory_router
from shanaya_api.api.v1.seo import router as seo_router
from shanaya_api.api.v1.admin import router as admin_router
from shanaya_api.core.errors import SafeErrorMiddleware, http_error_handler, validation_error_handler, ApiError, api_error_handler
from shanaya_api.core.logging import configure_logging
from shanaya_api.core.middleware import JsonCORSMiddleware, RequestContextMiddleware
from shanaya_api.core.resources import Resources, build_resources
from shanaya_api.core.settings import Environment, Settings, load_settings
from shanaya_api.db.migrations import expected_heads
from shanaya_api.schemas.foundation import ErrorResponse
from shanaya_api.membership.plans import DEFAULT_CATALOG, load_plan_catalog


def create_app(settings: Settings | None = None,
               resource_factory: Callable[[Settings], Resources] = build_resources,
               inference_factory=None) -> FastAPI:
    settings = settings if settings is not None else load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        if settings.outbox_key is None:
            raise RuntimeError("Configure SHANAYA_OUTBOX_KEY before starting the API")
        import asyncio
        from shanaya_api.auth.security import dummy_hash
        await asyncio.to_thread(dummy_hash)
        resources = resource_factory(settings)
        app.state.resources = resources
        if hasattr(app.state.inference_adapter, "resources"):
            app.state.inference_adapter.resources = resources
        try:
            from shanaya_api.runtime_settings import apply_runtime_settings_to_app
            from shanaya_api.persona_admin import apply_persona_override_to_app
            from shanaya_api.credits.seed import seed_default_packs_and_plans
            async with resources.sessions() as session:
                await apply_runtime_settings_to_app(app, session)
                await apply_persona_override_to_app(app, session)
                await seed_default_packs_and_plans(session)
        except Exception:
            pass
        worker = None
        try:
            if settings.knowledge_embedding_worker_url:
                from shanaya_api.knowledge.embeddings import HttpEmbeddingWorkerClient
                worker = HttpEmbeddingWorkerClient(settings.knowledge_embedding_worker_url)
                app.state.knowledge_embedding_provider = worker
            try:
                from shanaya_api.private_memory.durable_queue import process_durable_memory_jobs
                await process_durable_memory_jobs(resources, settings, worker, max_jobs=20)
            except Exception:
                pass
            yield
        finally:
            close=getattr(app.state.inference_adapter,'close',None)
            if close: await close()
            if worker is not None:
                await worker.close()
                app.state.knowledge_embedding_provider = None
            await resources.close()
            del app.state.resources

    docs = settings.environment != Environment.PRODUCTION
    app = FastAPI(title="Shanaya API", version="0.1.0", lifespan=lifespan,
                  docs_url="/docs" if docs else None, redoc_url=None,
                  openapi_url="/openapi.json" if docs else None,
                  responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 429, 500, 503)})
    app.state.settings = settings
    app.state.base_settings = settings
    app.state.custom_inference_factory = bool(inference_factory)
    app.state.persona_engine = PersonaEngine(load_persona(settings.persona_release))
    app.state.plan_catalog = (load_plan_catalog(settings.membership_plan_config_path)
                              if settings.environment == Environment.DEVELOPMENT
                              else DEFAULT_CATALOG)
    # The embedding worker is an optional loopback client. No model weights are
    # loaded by FastAPI request workers; the default remains unavailable/off.
    app.state.knowledge_embedding_provider = None
    app.state.inference_adapter = inference_factory(settings) if inference_factory else (OpenAICompatibleAdapter(settings) if settings.llm_enabled else DisabledInferenceAdapter())
    app.state.migration_heads = expected_heads()
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(HTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.include_router(router, prefix="/v1")
    app.include_router(auth_router, prefix="/v1")
    app.include_router(account_router, prefix="/v1")
    app.include_router(conversation_router, prefix="/v1")
    app.include_router(persona_router, prefix="/v1")
    app.include_router(generation_router, prefix="/v1")
    app.include_router(catalog_router, prefix="/v1")
    from shanaya_api.api.v1.credits import router as credits_router
    from shanaya_api.api.v1.growth import router as growth_router
    from shanaya_api.api.v1.payments import router as payments_router
    from shanaya_api.api.v1.promotions import router as promotions_router
    from shanaya_api.api.v1.monetization import router as monetization_router
    from shanaya_api.api.v1.launch import router as public_launch_router
    app.include_router(membership_router, prefix="/v1")
    app.include_router(credits_router, prefix="/v1")
    app.include_router(growth_router, prefix="/v1")
    app.include_router(payments_router, prefix="/v1")
    app.include_router(promotions_router, prefix="/v1")
    app.include_router(monetization_router, prefix="/v1")
    app.include_router(public_launch_router, prefix="/v1")
    app.include_router(private_memory_router, prefix="/v1")
    app.include_router(seo_router, prefix="/v1")
    from shanaya_api.api.v1.admin.legal import public_router as public_legal_router
    app.include_router(public_legal_router, prefix="/v1")
    app.include_router(admin_router, prefix="/v1")
    # Last added is outermost: safe failures pass through CORS and request IDs.
    app.add_middleware(SafeErrorMiddleware)
    from shanaya_api.auth.middleware import PrivateResponseMiddleware, BoundedBodyMiddleware
    from shanaya_api.launch.middleware import LaunchGateMiddleware
    app.add_middleware(LaunchGateMiddleware)
    app.add_middleware(BoundedBodyMiddleware)
    app.add_middleware(PrivateResponseMiddleware)
    app.add_middleware(JsonCORSMiddleware, allow_origins=settings.cors_origins,
                       allow_credentials=settings.cors_credentials, allow_methods=settings.cors_methods,
                       allow_headers=["Content-Type", "X-Request-ID", "X-CSRF-Token"],
                       expose_headers=["X-Request-ID"])
    app.add_middleware(RequestContextMiddleware)
    from fastapi.openapi.utils import get_openapi
    from pydantic import TypeAdapter
    from shanaya_api.schemas.generations import PublicGenerationEvent
    def openapi():
        if app.openapi_schema: return app.openapi_schema
        document=get_openapi(title=app.title,version=app.version,routes=app.routes)
        payload=TypeAdapter(PublicGenerationEvent).json_schema(ref_template='#/components/schemas/{model}')
        components=document.setdefault('components',{}).setdefault('schemas',{})
        components.update(payload.pop('$defs',{}));components['PublicGenerationEvent']=payload
        app.openapi_schema=document
        return document
    app.openapi=openapi
    return app
