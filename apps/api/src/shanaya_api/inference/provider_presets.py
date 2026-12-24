from __future__ import annotations

import re
from datetime import timedelta
from typing import Any, Mapping

from shanaya_api.db.models import utcnow

PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "Groq": {
        "id": "Groq",
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "qwen/qwen3.8-27b",
        "suggested_models": [
            "qwen/qwen3.8-27b",
            "llama-3.3-70b-versatile",
            "qwen/qwen3-32b",
            "llama-3.1-8b-instant",
        ],
        "extra_headers": {},
        "supports_stream_options": True,
        "supports_seed": True,
        "notes": "Returns live x-ratelimit-* request & token headers on every call.",
    },
    "OpenRouter": {
        "id": "OpenRouter",
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "qwen/qwen3-next-80b-a3b-instruct:free",
        "suggested_models": [
            "qwen/qwen3-next-80b-a3b-instruct:free",
            "meta-llama/llama-3.3-70b-instruct:free",
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-haiku",
        ],
        "extra_headers": {
            "HTTP-Referer": "https://shanaya.quietchat.in",
            "X-Title": "Shanaya",
        },
        "supports_stream_options": True,
        "supports_seed": False,
        "notes": "Supports paid & :free models; exposes credit balance via /api/v1/auth/key.",
    },
    "OpenAI": {
        "id": "OpenAI",
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "suggested_models": [
            "gpt-4o-mini",
            "gpt-4.1-mini",
            "gpt-4o",
        ],
        "extra_headers": {},
        "supports_stream_options": True,
        "supports_seed": True,
        "notes": "Returns x-ratelimit-* headers on responses.",
    },
    "Google Gemini": {
        "id": "Google Gemini",
        "label": "Google Gemini (OpenAI-Compat)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "default_model": "gemini-2.5-flash",
        "suggested_models": [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
        ],
        "extra_headers": {},
        "supports_stream_options": False,
        "supports_seed": False,
        "notes": "Uses Google AI Studio API key via OpenAI-compatible endpoint.",
    },
    "Together AI": {
        "id": "Together AI",
        "label": "Together AI",
        "base_url": "https://api.together.xyz/v1",
        "default_model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        "suggested_models": [
            "meta-llama/Llama-3.3-70B-Instruct-Turbo",
            "Qwen/Qwen2.5-72B-Instruct-Turbo",
        ],
        "extra_headers": {},
        "supports_stream_options": True,
        "supports_seed": True,
        "notes": "OpenAI-compatible fast inference.",
    },
    "Fireworks AI": {
        "id": "Fireworks AI",
        "label": "Fireworks AI",
        "base_url": "https://api.fireworks.ai/inference/v1",
        "default_model": "accounts/fireworks/models/llama-v3p3-70b-instruct",
        "suggested_models": [
            "accounts/fireworks/models/llama-v3p3-70b-instruct",
        ],
        "extra_headers": {},
        "supports_stream_options": True,
        "supports_seed": False,
        "notes": "OpenAI-compatible fast inference.",
    },
    "FreeModel": {
        "id": "FreeModel",
        "label": "FreeModel (freemodel.in)",
        "base_url": "https://freemodel.in/v1",
        "default_model": "deepseek-v4.1-flash-1017",
        "suggested_models": [
            "deepseek-v4.1-flash-1017",
            "claude-haiku-5.5",
        ],
        "extra_headers": {},
        "supports_stream_options": True,
        "supports_seed": False,
        "notes": "OpenAI-compatible endpoint (https://freemodel.in/v1) using fm_ API keys; 1M free tokens & 6 free models.",
    },
    "Free Model": {
        "id": "Free Model",
        "label": "Free Model Gateway",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "qwen/qwen3-next-80b-a3b-instruct:free",
        "suggested_models": [
            "qwen/qwen3-next-80b-a3b-instruct:free",
            "meta-llama/llama-3.3-70b-instruct:free",
            "google/gemma-3-27b-it:free",
        ],
        "extra_headers": {
            "HTTP-Referer": "https://shanaya.quietchat.in",
            "X-Title": "Shanaya",
        },
        "supports_stream_options": False,
        "supports_seed": False,
        "notes": "Zero-cost fallback tier; use any free-tier OpenAI-compatible URL & model.",
    },
    "Custom": {
        "id": "Custom",
        "label": "Custom OpenAI-Compatible",
        "base_url": "",
        "default_model": "",
        "suggested_models": [],
        "extra_headers": {},
        "supports_stream_options": False,
        "supports_seed": False,
        "notes": "Any custom OpenAI-compatible /v1 endpoint (Ollama, vLLM, etc.).",
    },
}


def get_provider_preset(provider: str) -> dict[str, Any]:
    if provider in PROVIDER_PRESETS:
        return PROVIDER_PRESETS[provider]
    low = (provider or "").strip().lower()
    for key, val in PROVIDER_PRESETS.items():
        if key.lower() == low:
            return val
    return PROVIDER_PRESETS["Custom"]


_DURATION_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h|d)", re.IGNORECASE)


def parse_reset_duration_seconds(raw: str | None) -> int | None:
    if not raw:
        return None
    text = raw.strip()
    if not text:
        return None
    if text.isdigit():
        return max(1, int(text))
    total = 0.0
    matched = False
    for num_str, unit in _DURATION_RE.findall(text):
        matched = True
        num = float(num_str)
        u = unit.lower()
        if u == "ms":
            total += num / 1000.0
        elif u == "s":
            total += num
        elif u == "m":
            total += num * 60.0
        elif u == "h":
            total += num * 3600.0
        elif u == "d":
            total += num * 86400.0
    if not matched:
        return None
    return max(1, int(round(total)))


def _safe_int(val: str | None) -> int | None:
    if val is None:
        return None
    try:
        return int(float(val.strip()))
    except (ValueError, TypeError):
        return None


def extract_rate_limit_headers(headers: Mapping[str, str]) -> dict[str, Any]:
    lower = {k.lower(): v for k, v in headers.items()}
    req_limit = _safe_int(lower.get("x-ratelimit-limit-requests"))
    req_rem = _safe_int(lower.get("x-ratelimit-remaining-requests"))
    req_reset_raw = lower.get("x-ratelimit-reset-requests")
    tok_limit = _safe_int(lower.get("x-ratelimit-limit-tokens"))
    tok_rem = _safe_int(lower.get("x-ratelimit-remaining-tokens"))
    tok_reset_raw = lower.get("x-ratelimit-reset-tokens")
    retry_after = parse_reset_duration_seconds(lower.get("retry-after"))

    req_reset_sec = parse_reset_duration_seconds(req_reset_raw)
    tok_reset_sec = parse_reset_duration_seconds(tok_reset_raw)
    now = utcnow()
    req_reset_at = (now + timedelta(seconds=req_reset_sec)).isoformat() if req_reset_sec else None
    tok_reset_at = (now + timedelta(seconds=tok_reset_sec)).isoformat() if tok_reset_sec else None

    return {
        "requests_limit": req_limit,
        "requests_remaining": req_rem,
        "requests_reset_raw": req_reset_raw,
        "requests_reset_at": req_reset_at,
        "tokens_limit": tok_limit,
        "tokens_remaining": tok_rem,
        "tokens_reset_raw": tok_reset_raw,
        "tokens_reset_at": tok_reset_at,
        "retry_after_seconds": retry_after,
    }
