"""Admin REST API router package for Shanaya Admin Panel V1."""
from fastapi import APIRouter

from shanaya_api.api.v1.admin.ai_inspector import router as ai_inspector_router
from shanaya_api.api.v1.admin.ai_providers import router as ai_providers_router
from shanaya_api.api.v1.admin.analytics import router as analytics_router
from shanaya_api.api.v1.admin.auth import router as auth_router
from shanaya_api.api.v1.admin.auth_email import router as auth_email_router
from shanaya_api.api.v1.admin.catalog import router as catalog_router
from shanaya_api.api.v1.admin.credits import router as admin_credits_router
from shanaya_api.api.v1.admin.dashboard import router as dashboard_router
from shanaya_api.api.v1.admin.growth import router as admin_growth_router
from shanaya_api.api.v1.admin.health import router as health_router
from shanaya_api.api.v1.admin.image_monitor import router as image_monitor_router
from shanaya_api.api.v1.admin.promotions import router as admin_promotions_router
from shanaya_api.api.v1.admin.monetization import router as admin_monetization_router
from shanaya_api.api.v1.admin.jobs import router as jobs_router
from shanaya_api.api.v1.admin.launch import router as launch_router
from shanaya_api.api.v1.admin.knowledge import router as knowledge_router
from shanaya_api.api.v1.admin.legal import router as legal_router
from shanaya_api.api.v1.admin.operators import router as operators_router
from shanaya_api.api.v1.admin.persona import router as persona_router
from shanaya_api.api.v1.admin.seo import router as seo_router
from shanaya_api.api.v1.admin.settings import router as settings_router
from shanaya_api.api.v1.admin.users import router as users_router

router = APIRouter(prefix="/admin", tags=["admin"])
router.include_router(auth_router)
router.include_router(auth_email_router)
router.include_router(dashboard_router)
router.include_router(ai_providers_router)
router.include_router(ai_inspector_router)
router.include_router(analytics_router)
router.include_router(users_router)
router.include_router(operators_router)
router.include_router(catalog_router)
router.include_router(admin_credits_router)
router.include_router(admin_growth_router)
router.include_router(knowledge_router)
router.include_router(persona_router)
router.include_router(seo_router)
router.include_router(legal_router)
router.include_router(settings_router)
router.include_router(jobs_router)
router.include_router(health_router)
router.include_router(image_monitor_router)
router.include_router(admin_promotions_router)
router.include_router(admin_monetization_router)
router.include_router(launch_router)
