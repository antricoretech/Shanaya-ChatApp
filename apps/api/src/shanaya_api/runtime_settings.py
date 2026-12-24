"""Encrypted runtime settings service that overlays Admin-managed DB settings onto Settings."""
from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import AppRuntimeSetting
from shanaya_api.inference.disabled import DisabledInferenceAdapter
from shanaya_api.inference.openai_compatible import OpenAICompatibleAdapter


@dataclass(frozen=True)
class SettingSpec:
    key: str
    category: str
    label: str
    value_type: str  # "str" | "int" | "float" | "bool" | "secret"
    description: str
    options: tuple[str, ...] = ()


SETTING_SPECS: tuple[SettingSpec, ...] = (
    # --- Chat & LLM API ---
    SettingSpec("llm_enabled", "llm", "Enable Chat LLM", "bool", "Master switch for AI chat responses."),
    SettingSpec("llm_base_url", "llm", "LLM Base URL", "str", "OpenAI-compatible endpoint (e.g. https://api.groq.com/openai/v1)."),
    SettingSpec("llm_model", "llm", "Chat Model ID", "str", "Model identifier (e.g. qwen/qwen3.8-27b, llama-3.3-70b-versatile)."),
    SettingSpec("llm_api_key", "llm", "LLM API Key", "secret", "Bearer API key for the configured chat provider."),
    SettingSpec(
        "llm_routing_mode",
        "llm",
        "AI Provider Routing Mode",
        "str",
        "smart_round_robin rotates within the highest healthy provider tier; strict_sequence always tries Default -> Sequence.",
        options=("smart_round_robin", "strict_sequence"),
    ),
    SettingSpec("persona_history_messages", "llm", "History Window (Messages)", "int", "Max recent messages sent as conversation context."),
    SettingSpec("persona_output_tokens", "llm", "Max Output Tokens", "int", "Maximum completion tokens per reply."),
    SettingSpec("llm_total_seconds", "llm", "LLM Request Timeout (s)", "float", "Total timeout for streaming chat responses."),
    SettingSpec("knowledge_rag_enabled", "llm", "Enable Knowledge RAG", "bool", "Retrieve knowledge base context during chat."),
    SettingSpec("qc_knowledge_enabled", "llm", "Enable QC-Chat Knowledge", "bool", "Include QuietChat knowledge alongside Shanaya KB."),
    SettingSpec("knowledge_retrieval_limit", "llm", "RAG Retrieval Limit", "int", "Max knowledge chunks injected per turn."),
    SettingSpec("knowledge_min_similarity", "llm", "RAG Min Similarity", "float", "Minimum vector similarity threshold (0-1)."),
    # --- Image Generation & Face Ref ---
    SettingSpec(
        "image_provider_mode",
        "image",
        "Image Provider Mode",
        "str",
        "Active image generation backend.",
        options=("disabled", "pixverse", "mock", "free_test", "production"),
    ),
    SettingSpec(
        "pixverse_image_model",
        "image",
        "PixVerse Image Model",
        "str",
        "Model used when Image Provider Mode is pixverse.",
        options=("seedream-4.0", "qwen-image", "gemini-3.1-flash-lite"),
    ),
    SettingSpec("pixverse_relax_mode", "image", "PixVerse Relax Mode", "bool", "Use relaxed queue pricing/speed for PixVerse."),
    SettingSpec("image_api_url", "image", "Custom Image API URL", "str", "Optional custom image generation endpoint URL."),
    SettingSpec("image_api_key", "image", "Image API Key", "secret", "API key for image generation provider."),
    SettingSpec("persona_face_ref", "image", "Face Reference Path / URL", "str", "Path or URL to Shanaya's reference portrait for consistency."),
    SettingSpec("generation_rate_limit", "image", "Generations Rate Limit", "int", "Max generation requests per minute (0 = unlimited)."),
    SettingSpec("discover_daily_enabled", "image", "Discover Auto-Post Schedule", "bool", "Automatically generate fresh Discover posts via PixVerse on the configured IST schedule."),
    SettingSpec("discover_daily_auto_publish", "image", "Auto-Publish Daily Discover Post", "bool", "Publish generated daily posts immediately (off = save as draft for review)."),
    SettingSpec("discover_daily_posts_per_day", "image", "Discover Posts Per Day", "int", "Number of scheduled Discover posts generated per day (1-4, default 3)."),
    SettingSpec("discover_daily_interval_hours", "image", "Discover Schedule Interval (Hours)", "int", "Exact hours between each daily Discover generation (default 6)."),
    SettingSpec("discover_daily_start_time_ist", "image", "Discover First Post Time (IST HH:MM)", "str", "First daily slot in IST 24h format (default 00:15 -> 00:15, 06:15, 12:15)."),
    SettingSpec("ai_gen_discover_enabled", "image", "Allow PixVerse AI in Discover", "bool", "Enable PixVerse image generation controls in the Discover admin section."),
    SettingSpec("ai_gen_moments_enabled", "image", "Allow PixVerse AI in Moments", "bool", "Enable PixVerse image generation controls in the Moments admin section."),
    SettingSpec("ai_gen_releases_enabled", "image", "Allow PixVerse AI in Releases", "bool", "Enable PixVerse cover generation controls in Scheduled Releases."),
    SettingSpec(
        "ai_gen_default_aspect_ratio",
        "image",
        "Default Section Aspect Ratio",
        "str",
        "Default aspect ratio for admin-generated Discover, Moments, and Release images.",
        options=("3:4", "1:1", "4:5", "16:9"),
    ),
    SettingSpec("discover_daily_likes_enabled", "image", "Daily Discover Auto-Likes", "bool", "Increase likes by a random daily amount on each published Discover post."),
    SettingSpec("discover_daily_likes_min", "image", "Daily Discover Likes Min", "int", "Minimum random daily likes added per Discover post (default 15)."),
    SettingSpec("discover_daily_likes_max", "image", "Daily Discover Likes Max", "int", "Maximum random daily likes added per Discover post (default 20)."),
    SettingSpec("moment_daily_enabled", "image", "Moments Auto-Post Schedule", "bool", "Automatically generate & publish unique Moment drops via PixVerse on the configured IST schedule."),
    SettingSpec("moment_schedule_time_ist", "image", "Moments Drop Time (IST HH:MM)", "str", "Daily Moments drop time in IST 24h format (default 09:00)."),
    SettingSpec("moment_schedule_interval_days", "image", "Moments Drop Interval (Days)", "int", "Days between scheduled Moment drops (1 = daily, 2 = alternate days)."),
    # --- Private Memory & Safety ---
    SettingSpec("private_memory_enabled", "memory", "Enable Private Memory", "bool", "Allow users to save and manage private memories."),
    SettingSpec("private_memory_semantic_enabled", "memory", "Enable Semantic Memory", "bool", "Enable vector embeddings for private memories."),
    SettingSpec("private_memory_semantic_chat_enabled", "memory", "Semantic Recall in Chat", "bool", "Recall relevant private memories automatically in chat."),
    SettingSpec("auth_rate_limit", "memory", "Auth Rate Limit", "int", "Max auth attempts per rate-limit window."),
    SettingSpec("session_idle_seconds", "memory", "Session Idle Timeout (s)", "int", "Idle session expiration in seconds."),
    SettingSpec("security_metadata_retention_days", "memory", "Security Log Retention (Days)", "int", "Days to retain IP/user-agent metadata."),
    SettingSpec("block_disposable_emails", "memory", "Block Disposable Emails", "bool", "Reject known temporary/disposable email domains at registration."),
    SettingSpec("max_free_bonus_per_device", "memory", "Max Free Bonus Accounts / Device", "int", "Max accounts per browser device allowed to receive free signup bonus credits."),
    SettingSpec("max_free_bonus_per_ip_72h", "memory", "Max Free Bonus Accounts / IP (72h)", "int", "Max accounts per IP within 72h allowed to receive free signup bonus credits."),
    SettingSpec("disposable_email_domains", "memory", "Extra Blocked Email Domains", "str", "Comma-separated extra email domains blocked from registration."),
    # --- Email (SMTP) & Authentication ---
    SettingSpec("smtp_host", "email", "SMTP Host", "str", "Outgoing mail server hostname (e.g. quietchat.in or 127.0.0.1)."),
    SettingSpec("smtp_port", "email", "SMTP Port", "int", "Outgoing mail server port (465 for SSL, 587 for STARTTLS, 1025 local)."),
    SettingSpec("smtp_encryption", "email", "SMTP Encryption", "str", "Encryption mode: ssl, starttls, or none."),
    SettingSpec("smtp_start_tls", "email", "Use STARTTLS", "bool", "Upgrade SMTP connection with STARTTLS (when encryption is starttls)."),
    SettingSpec("smtp_username", "email", "SMTP Username", "str", "SMTP authentication username."),
    SettingSpec("smtp_password", "email", "SMTP Password", "secret", "SMTP authentication password."),
    SettingSpec("smtp_sender", "email", "Sender Address", "str", "From email address for transactional and verification emails."),
    SettingSpec("smtp_from_name", "email", "Sender Display Name", "str", "Display name shown in the recipient inbox (e.g. Shanaya)."),
    SettingSpec("email_daily_quota", "email", "Daily Email Quota (Estimate)", "int", "Configured daily sending allowance for quota monitoring."),
    SettingSpec("email_quota_reserved_reset", "email", "Reserved Reset Capacity", "int", "Daily email capacity reserved exclusively for password recovery."),
    SettingSpec("email_alert_thresholds", "email", "Quota Alert Thresholds (%)", "str", "Comma-separated alert percentages (e.g. 70,90,100)."),
    SettingSpec("otp_expiry_seconds", "auth", "OTP Expiry (Seconds)", "int", "Validity duration for 6-digit OTP codes (60–1800s)."),
    SettingSpec("otp_resend_cooldown_seconds", "auth", "OTP Resend Cooldown (Seconds)", "int", "Minimum seconds between OTP resend requests (15–600s)."),
    SettingSpec("otp_max_attempts", "auth", "Max OTP Verification Attempts", "int", "Maximum wrong OTP attempts per challenge (3–10)."),
    SettingSpec("otp_max_requests_per_hour", "auth", "Max OTP Requests / Hour", "int", "Maximum OTP requests per email per hour (1–20)."),
    SettingSpec("login_max_failures", "auth", "Login Failure Threshold", "int", "Failed login attempts before rate-limit throttle (3–50)."),
    SettingSpec("send_welcome_email", "auth", "Send Welcome Email", "bool", "Send branded welcome email upon registration verification."),
    SettingSpec("existing_user_verify_reminder", "auth", "Existing User Verification Reminder", "bool", "Display email verification reminder to unverified legacy users."),
    # --- Billing, Credits & Pricing ---
    SettingSpec("signup_bonus_credits", "billing", "Signup Bonus Credits", "int", "Initial welcome credits granted once to each newly registered user (default 100)."),
    SettingSpec("free_message_allowance", "billing", "Free Message Allowance (Per Account)", "int", "Number of free completed chat messages per account (default 15)."),
    SettingSpec("chat_message_cost", "billing", "Chat Message Cost (Credits)", "int", "Credits charged per completed user chat message after free allowance (default 1)."),
    SettingSpec("image_request_cost", "billing", "Image Request Cost (Credits)", "int", "Credits charged per Image Request (separate from chat message cost)."),
    SettingSpec("billing_simulator_enabled", "billing", "Enable Billing Simulator", "bool", "Allow local/test plan upgrades without live gateway."),
    SettingSpec("public_origin", "billing", "Public Web Origin", "str", "Canonical public web origin URL."),
)

SPECS_BY_KEY: dict[str, SettingSpec] = {spec.key: spec for spec in SETTING_SPECS}


def _fernet_for_settings(settings: Settings) -> Fernet:
    if settings.memory_encryption_key is not None:
        raw = settings.memory_encryption_key.get_secret_value().encode("utf-8")
        try:
            return Fernet(raw)
        except Exception:
            pass
    seed = f"{settings.db_password.get_secret_value()}:shanaya-runtime-settings".encode("utf-8")
    derived = base64.urlsafe_b64encode(hashlib.sha256(seed).digest())
    return Fernet(derived)


def encrypt_secret(settings: Settings, plaintext: str) -> str:
    return _fernet_for_settings(settings).encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(settings: Settings, ciphertext: str) -> str | None:
    try:
        return _fernet_for_settings(settings).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, ValueError):
        return None


def mask_secret(value: str | None) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "•" * len(value)
    return f"{value[:4]}{'•' * 8}{value[-3:]}"


def _coerce_value(spec: SettingSpec, raw: Any) -> Any:
    if raw is None:
        return None
    if spec.value_type == "bool":
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in {"1", "true", "yes", "on"}
    if spec.value_type == "int":
        return int(raw)
    if spec.value_type == "float":
        return float(raw)
    if spec.value_type == "secret":
        text = str(raw).strip()
        return SecretStr(text) if text else None
    return str(raw).strip()


async def build_effective_settings(base_settings: Settings, session: AsyncSession) -> tuple[Settings, set[str]]:
    rows = (await session.scalars(select(AppRuntimeSetting))).all()
    updates: dict[str, Any] = {}
    overridden_keys: set[str] = set()
    for row in rows:
        spec = SPECS_BY_KEY.get(row.key)
        if spec is None:
            continue
        if spec.value_type == "secret":
            if (row.value_json or {}).get("cleared") is True:
                updates[spec.key] = None
                overridden_keys.add(spec.key)
            elif row.encrypted_value:
                decrypted = decrypt_secret(base_settings, row.encrypted_value)
                if decrypted is not None:
                    updates[spec.key] = SecretStr(decrypted)
                    overridden_keys.add(spec.key)
        else:
            val = (row.value_json or {}).get("value")
            if val is not None:
                try:
                    updates[spec.key] = _coerce_value(spec, val)
                    overridden_keys.add(spec.key)
                except (TypeError, ValueError):
                    continue
    if not updates:
        return base_settings, overridden_keys
    return base_settings.model_copy(update=updates), overridden_keys


async def apply_runtime_settings_to_app(app: Any, session: AsyncSession) -> Settings:
    base_settings: Settings = getattr(app.state, "base_settings", app.state.settings)
    app.state.base_settings = base_settings
    effective, _ = await build_effective_settings(base_settings, session)
    old_settings: Settings = app.state.settings
    app.state.settings = effective

    from shanaya_api.inference.key_pool import load_llm_pool_from_db
    await load_llm_pool_from_db(session, effective)
    from shanaya_api.inference.image_prompts import load_image_prompts_from_db
    await load_image_prompts_from_db(session)

    # Refresh inference adapter if LLM settings changed
    llm_changed = (
        old_settings.llm_enabled != effective.llm_enabled
        or old_settings.llm_base_url != effective.llm_base_url
        or old_settings.llm_model != effective.llm_model
        or (old_settings.llm_api_key.get_secret_value() if old_settings.llm_api_key else "")
        != (effective.llm_api_key.get_secret_value() if effective.llm_api_key else "")
    )
    if llm_changed and not getattr(app.state, "custom_inference_factory", False):
        old_adapter = getattr(app.state, "inference_adapter", None)
        close_fn = getattr(old_adapter, "close", None)
        if close_fn:
            try:
                await close_fn()
            except Exception:
                pass
        app.state.inference_adapter = (
            OpenAICompatibleAdapter(effective, resources=getattr(app.state, "resources", None)) if effective.llm_enabled else DisabledInferenceAdapter()
        )
    return effective


def serialize_runtime_settings(
    effective: Settings,
    overridden_keys: set[str],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for spec in SETTING_SPECS:
        raw_val = getattr(effective, spec.key, None)
        if spec.value_type == "secret":
            plain = raw_val.get_secret_value() if isinstance(raw_val, SecretStr) else (str(raw_val) if raw_val else "")
            env_val = getattr(effective, spec.key, None)
            items.append(
                {
                    "key": spec.key,
                    "category": spec.category,
                    "label": spec.label,
                    "value_type": spec.value_type,
                    "description": spec.description,
                    "options": list(spec.options),
                    "value": "",
                    "has_secret": bool(plain),
                    "masked_value": mask_secret(plain),
                    "overridden": spec.key in overridden_keys,
                    "source": "cleared" if (spec.key in overridden_keys and not plain) else ("admin" if spec.key in overridden_keys else ("env" if env_val else "unset")),
                }
            )
        else:
            items.append(
                {
                    "key": spec.key,
                    "category": spec.category,
                    "label": spec.label,
                    "value_type": spec.value_type,
                    "description": spec.description,
                    "options": list(spec.options),
                    "value": raw_val,
                    "has_secret": False,
                    "masked_value": None,
                    "overridden": spec.key in overridden_keys,
                    "source": "admin" if spec.key in overridden_keys else "env",
                }
            )
    return items
