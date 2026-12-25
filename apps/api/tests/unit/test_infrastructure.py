import asyncio
import json
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError
from redis.exceptions import ConnectionError as RedisConnectionError

from shanaya_api.cache.redis import redis_available
from shanaya_api.core.logging import JsonFormatter
from shanaya_api.core.resources import Resources
from shanaya_api.core.settings import Settings
from shanaya_api.db.base import Base
from shanaya_api.db.migrations import expected_heads
from shanaya_api.db.session import get_database_session


@pytest.mark.parametrize("origin", ["*", "https://*.example.com", "http://localhost:3000/path", "http://user:password@localhost:3000", "ftp://localhost"])
def test_settings_reject_unsafe_origins(settings, origin):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**settings.model_dump(), "cors_origins": [origin]})


def test_settings_hide_password_values(settings):
    data = {**settings.model_dump(), "db_password": "REPLACE_ME"}
    with pytest.raises(ValidationError) as caught:
        Settings(_env_file=None, **data)
    assert "input_value" not in str(caught.value)
    assert "unit-only-dummy" not in repr(settings)


@pytest.mark.parametrize("url", [
    "https://127.0.0.1:9100", "http://example.com:9100", "http://user:pass@127.0.0.1:9100",
    "http://127.0.0.1:9100/path", "http://127.0.0.1:9100?token=secret",
])
def test_embedding_worker_settings_reject_nonlocal_or_credentialed_urls(settings, url):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**settings.model_dump(), "knowledge_embedding_worker_url": url})


def test_connection_urls_escape_credentials(settings):
    settings = settings.model_copy(update={"db_password": settings.db_password.__class__("dummy:@/% credential")})
    assert settings.database_url.password == "dummy:@/% credential"
    assert "dummy:@/% credential" not in str(settings.database_url)


def test_redis_ipv6_loopback_url(settings):
    settings = settings.model_copy(update={"redis_host": "::1"})
    assert "@[::1]:6379/0" in settings.redis_url


async def test_session_dependency_rolls_back_and_closes(resources):
    session = AsyncMock()
    session.in_transaction = MagicMock(return_value=True)
    context = AsyncMock()
    context.__aenter__.return_value = session
    resources.sessions.return_value = context
    dependency = get_database_session(resources)
    assert await anext(dependency) is session
    await dependency.aclose()
    session.rollback.assert_awaited_once()
    session.commit.assert_not_awaited()
    context.__aexit__.assert_awaited_once()


async def test_resources_dispose_engine_even_if_redis_close_fails(resources):
    resources.redis.aclose.side_effect = RuntimeError("close failed")
    with pytest.raises(RuntimeError):
        await resources.close()
    resources.engine.dispose.assert_awaited_once()


async def test_redis_connection_failure_is_bounded():
    client = AsyncMock()
    client.ping.side_effect = RedisConnectionError("private-connection-url")
    assert await redis_available(client, 0.01) is False


async def test_redis_timeout_is_bounded():
    client = AsyncMock()

    async def slow_ping():
        await asyncio.sleep(10)

    client.ping.side_effect = slow_ping
    assert await redis_available(client, 0.01) is False


def test_json_logging_omits_raw_library_messages_and_exception_values():
    record = logging.LogRecord("sqlalchemy.engine", logging.ERROR, __file__, 1, "private-password", (), None)
    record.secret = "private-extra"
    output = JsonFormatter().format(record)
    assert json.loads(output)["event"] == "library_log"
    assert "private-" not in output


def test_empty_metadata_and_single_baseline_revision():
    from shanaya_api.db.models import APP_TABLES
    assert APP_TABLES == {
        "users", "user_preferences", "sessions", "auth_tokens", "account_acknowledgements",
        "email_outbox", "conversations", "messages", "generations", "knowledge_sources",
        "knowledge_source_permission_reviews",
        "knowledge_documents", "knowledge_document_revisions", "knowledge_chunks",
        "knowledge_embedding_model_versions", "knowledge_chunk_embeddings",
        "knowledge_ingestion_jobs", "knowledge_review_events", "catalog_media",
        "media_favorites", "releases", "release_interests", "release_reminders",
        "membership_subscriptions", "membership_events", "media_unlocks",
        "account_deletion_requests", "private_memories", "private_memory_embeddings",
        "admin_users", "admin_sessions", "admin_audit_logs", "seo_page_configs", "app_runtime_settings",
        "credit_wallets", "credit_ledger", "credit_packs", "payment_orders", "payment_provider_events",
        "payment_provider_configs", "subscription_plans", "subscription_period_allowances",
        "content_packs", "content_pack_items", "content_pack_unlocks", "discover_user_interactions",
        "moment_collections", "moment_collection_items",
        "user_security_events", "referrals", "daily_checkins", "promo_campaigns", "promo_redemptions",
        "pending_registrations", "otp_challenges", "password_reset_authorizations",
        "email_delivery_logs", "email_templates", "email_template_versions",
        "llm_provider_events", "image_generation_events",
        "memory_extraction_logs", "memory_retrieval_diagnostics",
        "response_issues", "conversation_exports",
        "promotional_offers", "promotional_popups", "promotion_analytics_events",
        "monetization_campaigns", "monetization_feature_rules", "monetization_usages",
        "monetization_access_grants", "monetization_reservations",
        "launch_configs",
    }
    assert set(Base.metadata.tables) == APP_TABLES
    assert expected_heads() in (
        {"0012_private_memory_semantic"},
        {"0013_expand_knowledge_languages"},
        {"0014_admin_auth_and_audit"},
        {"0015_add_sensual_romance_mode"},
        {"0016_add_adult_intimacy_mode"},
        {"0017_reconcile_schema_drift"},
        {"0018_automatic_private_memory"},
        {"0019_expand_user_languages"},
        {"0020_expand_knowledge_langs"},
        {"0021_reconcile_admin_tables"},
        {"0022_seo_page_configs"},
        {"0023_app_runtime_settings"},
        {"0024_message_reaction"},
        {"0025_credits_and_payments"},
        {"0026_user_appearance_theme"},
        {"0027_discover_user_interactions"},
        {"0028_moment_collections"},
        {"0029_reconcile_v2_indexes"},
        {"0030_anti_abuse_and_growth"},
        {"0031_legal_documents"},
        {"0032_auth_otp_email_system"},
        {"0033_llm_provider_telemetry"},
        {"0034_image_generation_telemetry"},
        {"0035_backfill_image_events"},
        {"0036_intelligent_memory"},
        {"0039_monetization_control_center"},
        {"0040_launch_management"},
        {"0041_private_memory_default_on"},
    )
