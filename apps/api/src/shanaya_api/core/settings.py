from enum import StrEnum
from typing import Literal
import os
from pathlib import Path
from ipaddress import ip_address
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL
from shanaya_api.membership.plans import default_plan_config_path


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SHANAYA_", env_file=".env", extra="ignore",
        hide_input_in_errors=True,
    )

    environment: Environment = Environment.DEVELOPMENT
    db_user: str = Field(min_length=1)
    db_name: str = Field(min_length=1)
    db_password: SecretStr = Field(min_length=1)
    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    redis_password: SecretStr = Field(min_length=1)
    redis_host: str = "127.0.0.1"
    redis_port: int = Field(default=6379, ge=1, le=65535)
    redis_required: bool = False
    billing_simulator_enabled: bool = False
    membership_plan_config_path: Path = Field(default_factory=default_plan_config_path)
    private_memory_enabled: bool = False
    private_memory_privacy_gate_approved: bool = False
    private_memory_semantic_enabled: bool = False
    private_memory_semantic_chat_enabled: bool = False
    private_memory_embedding_version: str = "qwen3-embedding-0.6b-97b0c614-cpu"
    memory_encryption_key: SecretStr | None = None
    memory_policy_version: str = "private-memory-local-v2"
    memory_semantic_policy_version: str = "private-memory-semantic-local-v1"
    cors_origins: list[str] = Field(default_factory=list)
    dependency_timeout: float = Field(default=2.0, gt=0, le=30)
    pool_size: int = Field(default=5, ge=1, le=50)
    max_overflow: int = Field(default=5, ge=0, le=50)
    outbox_key: SecretStr | None = None
    public_origin: str = "http://localhost:3000"
    cookie_secure: bool = False
    session_idle_seconds: int = Field(default=1800, ge=1, le=86400)
    session_absolute_seconds: int = Field(default=86400, ge=1, le=2592000)
    preauth_seconds: int = Field(default=1200, ge=1, le=3600)
    recent_auth_seconds: int = Field(default=300, ge=1, le=1800)
    verification_seconds: int = Field(default=86400, ge=60, le=172800)
    recovery_seconds: int = Field(default=1800, ge=1, le=3600)
    security_metadata_retention_days: int = Field(default=30, ge=1, le=365)
    trusted_proxy_addresses: list[str] = Field(default_factory=list)
    rate_limit_prefix: str = "shanaya:auth"
    auth_rate_limit: int = Field(default=10, ge=1)
    auth_rate_window: int = Field(default=900, ge=1)
    email_rate_limit: int = Field(default=5, ge=1)
    email_rate_window: int = Field(default=3600, ge=1)
    email_provider: Literal["smtp"] = Field(default="smtp", validation_alias=AliasChoices("SHANAYA_EMAIL_PROVIDER", "EMAIL_PROVIDER", "email_provider"))
    email_verification_required: bool = Field(default=True, validation_alias=AliasChoices("SHANAYA_EMAIL_VERIFICATION_REQUIRED", "EMAIL_VERIFICATION_REQUIRED", "email_verification_required"))
    otp_length: int = Field(default=6, ge=6, le=8, validation_alias=AliasChoices("SHANAYA_OTP_LENGTH", "OTP_LENGTH", "otp_length"))
    otp_expiry_seconds: int = Field(default=300, ge=60, le=1800, validation_alias=AliasChoices("SHANAYA_OTP_EXPIRY_SECONDS", "OTP_EXPIRY_SECONDS", "otp_expiry_seconds"))
    otp_resend_cooldown_seconds: int = Field(default=60, ge=15, le=600, validation_alias=AliasChoices("SHANAYA_OTP_RESEND_COOLDOWN_SECONDS", "OTP_RESEND_COOLDOWN_SECONDS", "otp_resend_cooldown_seconds"))
    otp_max_attempts: int = Field(default=5, ge=3, le=10, validation_alias=AliasChoices("SHANAYA_OTP_MAX_ATTEMPTS", "OTP_MAX_ATTEMPTS", "otp_max_attempts"))
    otp_max_requests_per_hour: int = Field(default=5, ge=1, le=20, validation_alias=AliasChoices("SHANAYA_OTP_MAX_REQUESTS_PER_HOUR", "OTP_MAX_REQUESTS_PER_HOUR", "otp_max_requests_per_hour"))
    email_daily_quota: int = Field(default=0, ge=0, le=1000000, validation_alias=AliasChoices("SHANAYA_EMAIL_DAILY_QUOTA", "EMAIL_DAILY_QUOTA", "email_daily_quota"))
    email_quota_reserved_reset: int = Field(default=0, ge=0, le=10000, validation_alias=AliasChoices("SHANAYA_EMAIL_QUOTA_RESERVED_RESET", "EMAIL_QUOTA_RESERVED_RESET", "email_quota_reserved_reset"))
    email_alert_thresholds: str = Field(default="70,90,100", validation_alias=AliasChoices("SHANAYA_EMAIL_ALERT_THRESHOLDS", "EMAIL_ALERT_THRESHOLDS", "email_alert_thresholds"))
    login_max_failures: int = Field(default=10, ge=3, le=50, validation_alias=AliasChoices("SHANAYA_LOGIN_MAX_FAILURES", "LOGIN_MAX_FAILURES", "login_max_failures"))
    remember_me_seconds: int = Field(default=2592000, ge=86400, le=7776000, validation_alias=AliasChoices("SHANAYA_REMEMBER_ME_SECONDS", "REMEMBER_ME_SECONDS", "remember_me_seconds"))
    send_welcome_email: bool = Field(default=True, validation_alias=AliasChoices("SHANAYA_SEND_WELCOME_EMAIL", "SEND_WELCOME_EMAIL", "send_welcome_email"))
    existing_user_verify_reminder: bool = Field(default=True, validation_alias=AliasChoices("SHANAYA_EXISTING_USER_VERIFY_REMINDER", "EXISTING_USER_VERIFY_REMINDER", "existing_user_verify_reminder"))
    cors_credentials: bool = True
    cors_methods: list[str] = Field(default_factory=lambda: ["GET", "POST", "PUT", "PATCH", "DELETE"])
    smtp_host: str = Field(default="127.0.0.1", validation_alias=AliasChoices("SHANAYA_SMTP_HOST", "SMTP_HOST", "smtp_host"))
    smtp_port: int = Field(default=1025, ge=1, le=65535, validation_alias=AliasChoices("SHANAYA_SMTP_PORT", "SMTP_PORT", "smtp_port"))
    smtp_encryption: Literal["ssl", "starttls", "none"] = Field(default="none", validation_alias=AliasChoices("SHANAYA_SMTP_ENCRYPTION", "SMTP_ENCRYPTION", "smtp_encryption"))
    smtp_start_tls: bool = Field(default=False, validation_alias=AliasChoices("SHANAYA_SMTP_START_TLS", "SMTP_START_TLS", "smtp_start_tls"))
    smtp_username: str | None = Field(default=None, validation_alias=AliasChoices("SHANAYA_SMTP_USERNAME", "SMTP_USERNAME", "smtp_username"))
    smtp_password: SecretStr | None = Field(default=None, validation_alias=AliasChoices("SHANAYA_SMTP_PASSWORD", "SMTP_PASSWORD", "smtp_password"))
    smtp_sender: str = Field(default="no-reply@shanaya.local", validation_alias=AliasChoices("SHANAYA_SMTP_SENDER", "SMTP_FROM_EMAIL", "SMTP_SENDER", "smtp_sender"))
    smtp_from_name: str = Field(default="Shanaya", validation_alias=AliasChoices("SHANAYA_SMTP_FROM_NAME", "SMTP_FROM_NAME", "smtp_from_name"))
    media_storage_dir: Path = Field(default_factory=lambda: Path.home() / "Library" / "Application Support" / "Shanaya" / "media")
    launch_default_date: str = Field(default="2026-12-25", validation_alias=AliasChoices("SHANAYA_LAUNCH_DEFAULT_DATE", "LAUNCH_DEFAULT_DATE", "launch_default_date"))
    launch_default_time: str = Field(default="18:00", validation_alias=AliasChoices("SHANAYA_LAUNCH_DEFAULT_TIME", "LAUNCH_DEFAULT_TIME", "launch_default_time"))
    launch_default_timezone: str = Field(default="Asia/Kolkata", validation_alias=AliasChoices("SHANAYA_LAUNCH_DEFAULT_TIMEZONE", "LAUNCH_DEFAULT_TIMEZONE", "launch_default_timezone"))
    launch_default_timestamp: str = Field(default="2026-12-25T18:00:00+05:30", validation_alias=AliasChoices("SHANAYA_LAUNCH_DEFAULT_TIMESTAMP", "LAUNCH_DEFAULT_TIMESTAMP", "launch_default_timestamp"))
    smtp_timeout: float = Field(default=10, gt=0, le=30, validation_alias=AliasChoices("SHANAYA_SMTP_TIMEOUT", "SMTP_TIMEOUT", "smtp_timeout"))
    policy_version: str = "development-v1"
    persona_release: Literal['baseline','instructions','compact','stabilization','grounded','romantic-noir','sensual-romance','all-modes'] = 'baseline'
    persona_history_messages: int = Field(default=40, ge=1, le=100)
    persona_context_tokens: int = Field(default=8192, ge=512, le=131072)
    persona_output_tokens: int = Field(default=512, ge=1, le=32768)
    persona_safety_tokens: int = Field(default=256, ge=32, le=4096)
    persona_context_bytes: int = Field(default=65536, ge=1024, le=262144)
    knowledge_rag_enabled: bool = False
    knowledge_embedding_version: str = "mock-test-only"
    knowledge_embedding_worker_url: str | None = Field(default=None, validation_alias=AliasChoices("SHANAYA_KNOWLEDGE_EMBEDDING_WORKER_URL", "SHANAYA_EMBEDDING_WORKER_URL", "knowledge_embedding_worker_url"))
    knowledge_embedding_timeout_seconds: float = Field(default=4, gt=0, le=60)
    knowledge_retrieval_limit: int = Field(default=4, ge=1, le=8)
    knowledge_candidate_limit: int = Field(default=24, ge=4, le=100)
    knowledge_min_similarity: float = Field(default=0.45, ge=0, le=1)
    knowledge_min_hybrid_score: float = Field(default=0.015, gt=0, le=1)
    knowledge_context_max_bytes: int = Field(default=9000, ge=512, le=20000)
    qc_knowledge_enabled: bool = True
    llm_provider: Literal["cloud_api"] = "cloud_api"
    llm_enabled: bool = False
    llm_base_url: str = Field(default="https://api.groq.com/openai/v1", validation_alias=AliasChoices("SHANAYA_LLM_BASE_URL", "LLM_BASE_URL", "llm_base_url"))
    llm_model: str = Field(default="", validation_alias=AliasChoices("SHANAYA_LLM_MODEL", "LLM_MODEL", "llm_model"))
    llm_api_key: SecretStr | None = None
    llm_routing_mode: Literal["smart_round_robin", "strict_sequence"] = "smart_round_robin"
    image_provider_mode: Literal["disabled", "pixverse", "mock", "free_test", "production"] = "disabled"
    pixverse_image_model: str = "seedream-4.0"
    pixverse_relax_mode: bool = True
    image_fallback_enabled: bool = Field(default=False, validation_alias=AliasChoices("SHANAYA_IMAGE_FALLBACK_ENABLED", "IMAGE_FALLBACK_ENABLED", "image_fallback_enabled"))
    pixverse_cli_bin: str | None = None
    persona_face_ref: str | None = None
    image_api_url: str | None = None
    image_api_key: SecretStr | None = None
    discover_daily_enabled: bool = True
    discover_daily_auto_publish: bool = True
    discover_daily_posts_per_day: int = Field(default=3, ge=1, le=4)
    discover_daily_interval_hours: int = Field(default=6, ge=1, le=12)
    discover_daily_start_time_ist: str = "00:15"
    ai_gen_discover_enabled: bool = True
    ai_gen_moments_enabled: bool = True
    ai_gen_releases_enabled: bool = True
    ai_gen_default_aspect_ratio: Literal["3:4", "1:1", "4:5", "16:9"] = "3:4"
    discover_daily_likes_enabled: bool = True
    discover_daily_likes_min: int = Field(default=15, ge=0, le=500)
    discover_daily_likes_max: int = Field(default=20, ge=0, le=500)
    moment_daily_enabled: bool = True
    moment_schedule_time_ist: str = "09:00"
    moment_schedule_interval_days: int = Field(default=1, ge=1, le=14)
    llm_connect_seconds: float = Field(default=3, gt=0, le=30)
    llm_first_token_seconds: float = Field(default=30, gt=0, le=120)
    llm_read_seconds: float = Field(default=20, gt=0, le=120)
    llm_total_seconds: float = Field(default=90, gt=0, le=300)
    generation_total_seconds: float = Field(default=120, gt=0, le=360)
    generation_lease_seconds: float = Field(default=20, ge=3, le=60)
    generation_pending_seconds: int = Field(default=60, ge=3, le=300)
    generation_rate_limit: int = Field(default=0, ge=0, le=10000)
    generation_output_chars: int = Field(default=8000, ge=1, le=8000)
    generation_output_bytes: int = Field(default=32768, ge=1, le=32768)
    block_disposable_emails: bool = True
    max_free_bonus_per_device: int = Field(default=2, ge=1, le=50)
    max_free_bonus_per_ip_72h: int = Field(default=3, ge=1, le=100)
    disposable_email_domains: str = ""
    promotions_offerwall_enabled: bool = True
    promotions_popups_enabled: bool = True


    @field_validator("llm_base_url")
    @classmethod
    def local_inference_only(cls, value):
        parsed = urlsplit(value)
        try:
            local = parsed.hostname == "localhost" or ip_address(parsed.hostname or "").is_loopback
        except ValueError:
            local = False
        valid_scheme = parsed.scheme == "https" or (parsed.scheme == "http" and local)
        valid_path = parsed.path.rstrip("/").endswith("/v1")
        if (not valid_scheme or not parsed.hostname or parsed.username or parsed.password
                or not valid_path or parsed.query or parsed.fragment):
            raise ValueError("Inference requires an explicit HTTPS /v1 URL (or loopback HTTP /v1 URL in tests)")
        return value.rstrip("/")

    @field_validator("knowledge_embedding_worker_url")
    @classmethod
    def local_embedding_worker_only(cls, value):
        if value is None:
            return value
        parsed = urlsplit(value)
        try:
            local = parsed.hostname == "localhost" or ip_address(parsed.hostname or "").is_loopback
        except ValueError:
            local = False
        if (parsed.scheme != "http" or not local or parsed.username or parsed.password
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
            raise ValueError("Embedding worker must use an explicit loopback HTTP URL")
        return value.rstrip("/")

    @property
    def secure_cookies(self) -> bool:
        return self.environment == Environment.PRODUCTION or self.cookie_secure

    @property
    def cookie_name(self) -> str:
        return "__Host-shanaya_session" if self.secure_cookies else "shanaya_session_dev"

    @field_validator("outbox_key")
    @classmethod
    def valid_outbox_key(cls, value):
        if value is not None:
            from cryptography.fernet import Fernet
            try:
                Fernet(value.get_secret_value().encode())
            except (ValueError, TypeError):
                raise ValueError("Outbox encryption key must be a Fernet key") from None
        return value

    @field_validator("memory_encryption_key")
    @classmethod
    def valid_memory_key(cls, value):
        if value is not None:
            from cryptography.fernet import Fernet
            try:
                Fernet(value.get_secret_value().encode())
            except (ValueError, TypeError):
                raise ValueError("Private memory encryption key must be a Fernet key") from None
        return value

    @field_validator("trusted_proxy_addresses")
    @classmethod
    def explicit_proxies(cls, values):
        from ipaddress import ip_network
        for value in values:
            network = ip_network(value, strict=False)
            if network.prefixlen == 0:
                raise ValueError("Trust explicit proxy networks, not all addresses")
        return values

    @field_validator("public_origin")
    @classmethod
    def valid_public_origin(cls, value):
        cls.explicit_origins([value])
        return value

    @field_validator("smtp_sender")
    @classmethod
    def safe_sender(cls, value):
        if "@" not in value or "\n" in value or "\r" in value:
            raise ValueError("An explicit sender address is required")
        return value

    @field_validator("db_password", "redis_password")
    @classmethod
    def require_local_credentials(cls, value: SecretStr) -> SecretStr:
        if value.get_secret_value() == "REPLACE_ME":
            raise ValueError("Replace the example credential before startup")
        return value

    @field_validator("cors_origins")
    @classmethod
    def explicit_origins(cls, values: list[str]) -> list[str]:
        for value in values:
            parsed = urlsplit(value)
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                    or parsed.username or parsed.password or parsed.path
                    or parsed.query or parsed.fragment or "*" in value):
                raise ValueError("CORS requires explicit HTTP(S) origins without paths")
        return list(dict.fromkeys(values))

    @model_validator(mode="after")
    def local_database_only(self) -> "Settings":
        if self.llm_enabled and self.llm_provider == "cloud_api":
            if not self.llm_model:
                raise ValueError("Cloud API inference requires SHANAYA_LLM_MODEL")
            if self.llm_api_key is None:
                raise ValueError("Cloud API inference requires SHANAYA_LLM_API_KEY")
        if max(self.llm_connect_seconds, self.llm_first_token_seconds, self.llm_read_seconds) > self.llm_total_seconds or self.llm_total_seconds >= self.generation_total_seconds:
            raise ValueError("Inference deadlines must fit within the generation deadline")
        if self.persona_output_tokens + self.persona_safety_tokens >= self.persona_context_tokens:
            raise ValueError("Persona context must reserve output and safety space")
        if self.private_memory_enabled and not self.private_memory_privacy_gate_approved:
            raise ValueError("Private memory requires the explicit privacy/security owner gate")
        if self.private_memory_enabled and self.memory_encryption_key is None:
            raise ValueError("Enabled private memory requires its separate encryption key")
        if self.private_memory_semantic_enabled:
            if self.environment == Environment.PRODUCTION:
                raise ValueError("Semantic private memory is restricted to local development")
            if not (self.private_memory_enabled and self.private_memory_privacy_gate_approved
                    and self.memory_encryption_key is not None):
                raise ValueError("Semantic private memory requires the owner privacy gate and memory key")
            if self.knowledge_embedding_worker_url is None:
                raise ValueError("Semantic private memory requires the approved loopback embedding worker")
        if self.private_memory_semantic_chat_enabled:
            if not self.private_memory_semantic_enabled:
                raise ValueError("Semantic private memory in chat requires private_memory_semantic_enabled")
        # This milestone only supports local infrastructure. TLS configuration
        # and production deployment are intentionally a separately reviewed task.
        for host in (self.db_host, self.redis_host):
            if host != "localhost":
                try:
                    if not ip_address(host).is_loopback:
                        raise ValueError("Task 002 requires loopback service hosts")
                except ValueError:
                    raise ValueError("Task 002 requires loopback service hosts") from None
        if self.environment == Environment.PRODUCTION:
            if self.billing_simulator_enabled or self.private_memory_enabled or self.private_memory_privacy_gate_approved:
                raise ValueError("Local billing and private memory gates must never be enabled in production")
            if not self.public_origin.startswith("https://") or any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Production requires HTTPS origins")
            if (not self.smtp_start_tls and self.smtp_encryption not in {"ssl", "starttls"}) or self.smtp_sender.endswith(".local"):
                raise ValueError("Production requires configured TLS SMTP and sender domain")
        return self

    @property
    def database_url(self) -> URL:
        return URL.create("postgresql+asyncpg", username=self.db_user,
                          password=self.db_password.get_secret_value(), host=self.db_host,
                          port=self.db_port, database=self.db_name)

    @property
    def redis_url(self) -> str:
        from urllib.parse import quote
        password = quote(self.redis_password.get_secret_value(), safe="")
        host = f"[{self.redis_host}]" if ":" in self.redis_host else self.redis_host
        return f"redis://:{password}@{host}:{self.redis_port}/0"


def load_settings() -> Settings:
    return Settings(_env_file=os.environ.get("SHANAYA_ENV_FILE", ".env"))
