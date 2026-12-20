"""Encrypted multi-account LLM key pool, cooldown tracking, and Default + Sequence routing."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import AppRuntimeSetting, utcnow
from shanaya_api.runtime_settings import decrypt_secret, encrypt_secret, mask_secret

LLM_POOL_SETTING_KEY = "llm_accounts_pool"


@dataclass(slots=True)
class ResolvedLLMAccount:
    id: str
    label: str
    account_email: str
    provider: str
    base_url: str
    model: str
    api_key: str
    sequence: int
    is_default: bool
    enabled: bool


# In-memory process cache so inference hot paths avoid DB round-trips per token/request.
_CACHED_ACCOUNTS: list[ResolvedLLMAccount] = []
_COOLDOWNS: dict[str, tuple[float, str]] = {}


def set_cached_llm_accounts(accounts: list[ResolvedLLMAccount]) -> None:
    global _CACHED_ACCOUNTS
    _CACHED_ACCOUNTS = list(accounts)


def mark_account_cooldown(account_id: str, reason: str, seconds: int = 60) -> None:
    _COOLDOWNS[account_id] = (time.monotonic() + max(5, seconds), reason)


def clear_account_cooldown(account_id: str) -> None:
    _COOLDOWNS.pop(account_id, None)


def get_account_cooldown(account_id: str) -> dict[str, Any]:
    entry = _COOLDOWNS.get(account_id)
    if not entry:
        return {"in_cooldown": False, "cooldown_seconds_left": 0, "last_error": None}
    until, reason = entry
    remaining = int(round(until - time.monotonic()))
    if remaining <= 0:
        _COOLDOWNS.pop(account_id, None)
        return {"in_cooldown": False, "cooldown_seconds_left": 0, "last_error": None}
    return {"in_cooldown": True, "cooldown_seconds_left": remaining, "last_error": reason}


def _resolve_raw_accounts(raw_list: list[dict[str, Any]], settings: Settings) -> list[ResolvedLLMAccount]:
    resolved: list[ResolvedLLMAccount] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        enc = item.get("encrypted_key")
        api_key = decrypt_secret(settings, enc) if isinstance(enc, str) and enc else ""
        if not api_key:
            continue
        resolved.append(
            ResolvedLLMAccount(
                id=str(item.get("id") or uuid4()),
                label=str(item.get("label") or "LLM Account"),
                account_email=str(item.get("account_email") or ""),
                provider=str(item.get("provider") or "Groq"),
                base_url=(str(item.get("base_url") or "").strip().rstrip("/") or settings.llm_base_url.rstrip("/")),
                model=(str(item.get("model") or "").strip() or settings.llm_model),
                api_key=api_key,
                sequence=int(item.get("sequence") or 1),
                is_default=bool(item.get("is_default", False)),
                enabled=bool(item.get("enabled", True)),
            )
        )
    return resolved


async def load_llm_pool_from_db(db: AsyncSession, settings: Settings) -> list[dict[str, Any]]:
    row = await db.get(AppRuntimeSetting, LLM_POOL_SETTING_KEY)
    raw = row.value_json.get("accounts", []) if row and isinstance(row.value_json, dict) else []
    if not isinstance(raw, list):
        raw = []
    set_cached_llm_accounts(_resolve_raw_accounts(raw, settings))
    return raw


async def save_llm_pool_to_db(
    db: AsyncSession,
    settings: Settings,
    raw_accounts: list[dict[str, Any]],
    admin_id: Any,
) -> list[dict[str, Any]]:
    row = await db.get(AppRuntimeSetting, LLM_POOL_SETTING_KEY)
    if row is None:
        row = AppRuntimeSetting(key=LLM_POOL_SETTING_KEY, category="llm", is_secret=True)
        db.add(row)
    row.value_json = {"accounts": raw_accounts}
    row.updated_at = utcnow()
    row.updated_by_admin_id = admin_id
    await db.flush()
    set_cached_llm_accounts(_resolve_raw_accounts(raw_accounts, settings))
    return raw_accounts


def serialize_pool_for_admin(raw_accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sorted_items = sorted(
        [a for a in raw_accounts if isinstance(a, dict)],
        key=lambda a: (0 if a.get("is_default") else 1, int(a.get("sequence") or 999), str(a.get("label") or "")),
    )
    result: list[dict[str, Any]] = []
    for a in sorted_items:
        acc_id = str(a.get("id") or "")
        cd = get_account_cooldown(acc_id)
        result.append({
            "id": acc_id,
            "label": str(a.get("label") or "LLM Account"),
            "account_email": str(a.get("account_email") or ""),
            "provider": str(a.get("provider") or "Groq"),
            "base_url": str(a.get("base_url") or ""),
            "model": str(a.get("model") or ""),
            "masked_key": str(a.get("masked_key") or "••••••••"),
            "sequence": int(a.get("sequence") or 1),
            "is_default": bool(a.get("is_default", False)),
            "enabled": bool(a.get("enabled", True)),
            "in_cooldown": cd["in_cooldown"],
            "cooldown_seconds_left": cd["cooldown_seconds_left"],
            "last_error": cd["last_error"],
        })
    return result


def build_new_account_record(
    settings: Settings,
    *,
    account_id: str | None = None,
    label: str,
    account_email: str,
    provider: str,
    base_url: str,
    model: str,
    raw_api_key: str,
    sequence: int,
    is_default: bool,
    enabled: bool,
) -> dict[str, Any]:
    return {
        "id": account_id or str(uuid4()),
        "label": label.strip(),
        "account_email": account_email.strip(),
        "provider": provider.strip() or "Groq",
        "base_url": base_url.strip().rstrip("/"),
        "model": model.strip(),
        "encrypted_key": encrypt_secret(settings, raw_api_key.strip()),
        "masked_key": mask_secret(raw_api_key.strip()),
        "sequence": max(1, int(sequence)),
        "is_default": bool(is_default),
        "enabled": bool(enabled),
    }


def get_ordered_llm_candidates(settings: Settings) -> list[ResolvedLLMAccount]:
    """Return enabled accounts ordered by Default first, then ascending Sequence number."""
    enabled_pool = [a for a in _CACHED_ACCOUNTS if a.enabled and a.api_key]
    enabled_pool.sort(key=lambda a: (0 if a.is_default else 1, a.sequence, a.label.lower()))

    # Include legacy single key as final fallback if not already in the pool
    legacy_key = settings.llm_api_key.get_secret_value().strip() if settings.llm_api_key else ""
    if legacy_key and not any(a.api_key == legacy_key for a in enabled_pool):
        enabled_pool.append(
            ResolvedLLMAccount(
                id="__legacy__",
                label="Primary Runtime Key",
                account_email="",
                provider="Default",
                base_url=settings.llm_base_url.rstrip("/"),
                model=settings.llm_model,
                api_key=legacy_key,
                sequence=9999,
                is_default=(len(enabled_pool) == 0),
                enabled=True,
            )
        )

    healthy = [a for a in enabled_pool if not get_account_cooldown(a.id)["in_cooldown"]]
    cooling = [a for a in enabled_pool if get_account_cooldown(a.id)["in_cooldown"]]
    # Always try healthy keys first, then cooling keys as last resort
    return healthy + cooling
