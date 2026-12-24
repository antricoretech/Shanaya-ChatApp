from __future__ import annotations

from cryptography.fernet import Fernet
from pydantic import SecretStr

from shanaya_api.core.settings import Settings
from shanaya_api.inference.key_pool import (
    _resolve_raw_accounts,
    build_new_account_record,
    clear_account_cooldown,
    get_ordered_llm_candidates,
    mark_account_cooldown,
    set_cached_llm_accounts,
    smart_cooldown_seconds,
)
from shanaya_api.inference.provider_presets import (
    PROVIDER_PRESETS,
    extract_rate_limit_headers,
    parse_reset_duration_seconds,
)


def _settings() -> Settings:
    return Settings(
        db_user="shanaya",
        db_name="shanaya",
        db_password=SecretStr("db"),
        redis_password=SecretStr("redis"),
        session_secret=SecretStr("test-session-secret-32-chars-minimum-value"),
        outbox_key=SecretStr(Fernet.generate_key().decode()),
        private_memory_key=SecretStr(Fernet.generate_key().decode()),
    )


def test_provider_presets_and_header_parsing():
    for key in ("Groq", "OpenRouter", "OpenAI", "Google Gemini", "Together AI", "Fireworks AI", "Free Model"):
        assert key in PROVIDER_PRESETS

    assert parse_reset_duration_seconds("1m30s") == 90
    assert parse_reset_duration_seconds("14m24.2s") == 864
    assert parse_reset_duration_seconds("45") == 45

    info = extract_rate_limit_headers({
        "x-ratelimit-limit-requests": "100",
        "x-ratelimit-remaining-requests": "12",
        "x-ratelimit-reset-requests": "2m",
        "x-ratelimit-limit-tokens": "60000",
        "x-ratelimit-remaining-tokens": "4500",
        "x-ratelimit-reset-tokens": "30s",
    })
    assert info["requests_limit"] == 100
    assert info["requests_remaining"] == 12
    assert info["tokens_limit"] == 60000
    assert info["tokens_remaining"] == 4500
    assert info["requests_reset_at"] is not None


def test_multi_provider_multi_key_ordering_and_cooldown():
    s = _settings()
    r1 = build_new_account_record(
        s, account_id="g1", label="Groq 1", account_email="", provider="Groq",
        base_url="", model="", raw_api_key="gsk_1111111", sequence=1, is_default=True, enabled=True,
    )
    r2 = build_new_account_record(
        s, account_id="g2", label="Groq 2", account_email="", provider="Groq",
        base_url="", model="", raw_api_key="gsk_2222222", sequence=2, is_default=False, enabled=True,
    )
    r3 = build_new_account_record(
        s, account_id="or1", label="OpenRouter Free", account_email="", provider="OpenRouter",
        base_url="", model="", raw_api_key="sk-or-333333", sequence=3, is_default=False, enabled=True,
    )
    resolved = _resolve_raw_accounts([r1, r2, r3], s)
    assert resolved[2].base_url == "https://openrouter.ai/api/v1"
    assert ":free" in resolved[2].model

    set_cached_llm_accounts(resolved)
    cands = get_ordered_llm_candidates(s)
    assert [c.id for c in cands[:3]] == ["g1", "g2", "or1"]

    # Put Groq 1 into cooldown -> Groq 2 becomes first candidate, then OpenRouter
    mark_account_cooldown("g1", "http_429", seconds=120)
    cands_after = get_ordered_llm_candidates(s)
    assert [c.id for c in cands_after[:3]] == ["g2", "or1", "g1"]
    clear_account_cooldown("g1")


def test_smart_cooldown_durations():
    assert smart_cooldown_seconds(401) == 1800
    assert smart_cooldown_seconds(402) == 1800
    assert smart_cooldown_seconds(429, {}, "Rate limit reached on requests per day (RPD)") == 900
    assert smart_cooldown_seconds(429, {"retry_after_seconds": 75}) == 75
    assert smart_cooldown_seconds(503) == 45
