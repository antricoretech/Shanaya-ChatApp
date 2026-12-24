"""Encrypted multi-account LLM key pool, cooldown tracking, and Default + Sequence routing."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.settings import Settings
from shanaya_api.db.models import AppRuntimeSetting, LlmProviderEvent, utcnow
from shanaya_api.inference.provider_presets import (
    extract_rate_limit_headers,
    get_provider_preset,
    parse_reset_duration_seconds,
)
from shanaya_api.runtime_settings import decrypt_secret, encrypt_secret, mask_secret

logger = logging.getLogger("shanaya_api.inference.pool")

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
_TELEMETRY: dict[str, dict[str, Any]] = {}
_RR_CURSOR: int = 0


def set_cached_llm_accounts(accounts: list[ResolvedLLMAccount]) -> None:
    global _CACHED_ACCOUNTS
    _CACHED_ACCOUNTS = list(accounts)


def mark_account_cooldown(account_id: str, reason: str, seconds: int = 60) -> None:
    _COOLDOWNS[account_id] = (time.monotonic() + max(5, seconds), reason)


def clear_account_cooldown(account_id: str) -> None:
    _COOLDOWNS.pop(account_id, None)


def update_account_telemetry(account_id: str, **fields: Any) -> None:
    entry = _TELEMETRY.setdefault(account_id, {})
    for k, v in fields.items():
        if v is not None:
            entry[k] = v
    entry["last_used_at"] = utcnow().isoformat()


def get_account_telemetry(account_id: str) -> dict[str, Any]:
    return dict(_TELEMETRY.get(account_id, {}))


def smart_cooldown_seconds(
    status_code: int | None,
    headers_info: dict[str, Any] | None = None,
    error_text: str = "",
) -> int:
    """Choose an intelligent cooldown duration based on HTTP status and provider reset headers."""
    info = headers_info or {}
    if status_code in (401, 402, 403):
        return 1800  # Auth / billing / restriction: 30 min cooldown until fixed or cleared
    if status_code == 429:
        retry_after = info.get("retry_after_seconds")
        if isinstance(retry_after, int) and retry_after > 0:
            return min(3600, max(15, retry_after))
        low = (error_text or "").lower()
        if "rpd" in low or "requests per day" in low or "daily" in low:
            return 900  # 15 min cooldown when daily limit exhausted
        req_reset = parse_reset_duration_seconds(info.get("requests_reset_raw"))
        tok_reset = parse_reset_duration_seconds(info.get("tokens_reset_raw"))
        hint = max([x for x in (req_reset, tok_reset) if x], default=90)
        return min(900, max(30, hint))
    if status_code == 404:
        return 600
    if status_code is not None and status_code >= 500:
        return 45
    return 60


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
        provider_name = str(item.get("provider") or "Groq").strip() or "Groq"
        preset = get_provider_preset(provider_name)
        default_base = (preset.get("base_url") or settings.llm_base_url).rstrip("/")
        default_model = preset.get("default_model") or settings.llm_model
        resolved.append(
            ResolvedLLMAccount(
                id=str(item.get("id") or uuid4()),
                label=str(item.get("label") or "LLM Account"),
                account_email=str(item.get("account_email") or ""),
                provider=provider_name,
                base_url=(str(item.get("base_url") or "").strip().rstrip("/") or default_base),
                model=(str(item.get("model") or "").strip() or default_model),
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
        tel = get_account_telemetry(acc_id)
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
            "low_quota": _is_low_quota(acc_id),
            "last_error": cd["last_error"] or tel.get("last_error"),
            "telemetry": tel,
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


def _is_low_quota(account_id: str) -> bool:
    """Return True when recent provider headers show exhausted quota whose reset time is still ahead."""
    tel = _TELEMETRY.get(account_id)
    if not tel:
        return False
    now = utcnow()
    req_rem = tel.get("requests_remaining")
    req_reset = tel.get("requests_reset_at")
    if req_rem is not None and int(req_rem) <= 1 and req_reset:
        try:
            from datetime import datetime
            if datetime.fromisoformat(str(req_reset)) > now:
                return True
        except Exception:
            pass
    tok_rem = tel.get("tokens_remaining")
    tok_reset = tel.get("tokens_reset_at")
    if tok_rem is not None and int(tok_rem) < 1500 and tok_reset:
        try:
            from datetime import datetime
            if datetime.fromisoformat(str(tok_reset)) > now:
                return True
        except Exception:
            pass
    return False


def get_ordered_llm_candidates(settings: Settings) -> list[ResolvedLLMAccount]:
    """Return enabled accounts ordered by Smart Tiered Round-Robin or Strict Sequence."""
    global _RR_CURSOR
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

    healthy = [a for a in enabled_pool if not get_account_cooldown(a.id)["in_cooldown"] and not _is_low_quota(a.id)]
    low_quota = [a for a in enabled_pool if not get_account_cooldown(a.id)["in_cooldown"] and _is_low_quota(a.id)]
    cooling = [a for a in enabled_pool if get_account_cooldown(a.id)["in_cooldown"]]

    routing_mode = getattr(settings, "llm_routing_mode", "smart_round_robin")
    if routing_mode == "smart_round_robin" and len(healthy) > 1:
        # Group healthy accounts by provider in priority order, rotating keys within each provider group
        provider_groups: list[list[ResolvedLLMAccount]] = []
        by_provider: dict[str, list[ResolvedLLMAccount]] = {}
        for acc in healthy:
            p = acc.provider.lower()
            if p not in by_provider:
                by_provider[p] = []
                provider_groups.append(by_provider[p])
            by_provider[p].append(acc)

        cursor = _RR_CURSOR
        _RR_CURSOR = (_RR_CURSOR + 1) % 1_000_000
        rotated_healthy: list[ResolvedLLMAccount] = []
        for grp in provider_groups:
            if len(grp) > 1:
                offset = cursor % len(grp)
                rotated_healthy.extend(grp[offset:] + grp[:offset])
            else:
                rotated_healthy.extend(grp)
        healthy = rotated_healthy

    # Try healthy -> proactively skipped low_quota -> cooling keys as last resort
    return healthy + low_quota + cooling


def peek_routing_decision(settings: Settings) -> list[dict[str, Any]]:
    """Return read-only preview of the current routing order and skip reasons without advancing _RR_CURSOR."""
    enabled_pool = [a for a in _CACHED_ACCOUNTS if a.enabled and a.api_key]
    enabled_pool.sort(key=lambda a: (0 if a.is_default else 1, a.sequence, a.label.lower()))

    healthy = [a for a in enabled_pool if not get_account_cooldown(a.id)["in_cooldown"] and not _is_low_quota(a.id)]
    low_quota = [a for a in enabled_pool if not get_account_cooldown(a.id)["in_cooldown"] and _is_low_quota(a.id)]
    cooling = [a for a in enabled_pool if get_account_cooldown(a.id)["in_cooldown"]]

    routing_mode = getattr(settings, "llm_routing_mode", "smart_round_robin")
    if routing_mode == "smart_round_robin" and len(healthy) > 1:
        provider_groups: list[list[ResolvedLLMAccount]] = []
        by_provider: dict[str, list[ResolvedLLMAccount]] = {}
        for acc in healthy:
            p = acc.provider.lower()
            if p not in by_provider:
                by_provider[p] = []
                provider_groups.append(by_provider[p])
            by_provider[p].append(acc)
        rotated: list[ResolvedLLMAccount] = []
        for grp in provider_groups:
            if len(grp) > 1:
                offset = _RR_CURSOR % len(grp)
                rotated.extend(grp[offset:] + grp[:offset])
            else:
                rotated.extend(grp)
        healthy = rotated

    out: list[dict[str, Any]] = []
    for a in healthy:
        out.append({"id": a.id, "label": a.label, "provider": a.provider, "model": a.model, "state": "ready"})
    for a in low_quota:
        out.append({"id": a.id, "label": a.label, "provider": a.provider, "model": a.model, "state": "low_quota"})
    for a in cooling:
        cd = get_account_cooldown(a.id)
        out.append({
            "id": a.id,
            "label": a.label,
            "provider": a.provider,
            "model": a.model,
            "state": "cooldown",
            "cooldown_seconds_left": cd["cooldown_seconds_left"],
        })
    return out


async def record_llm_event(
    resources: Any,
    *,
    account_id: str,
    account_label: str,
    provider: str,
    model: str,
    status_code: int | None,
    outcome: str,
    is_failover: bool = False,
    failover_from_id: str | None = None,
    latency_ms: int | None = None,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    headers_info: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> None:
    if resources is None:
        return
    info = headers_info or {}
    try:
        async with resources.sessions() as db, db.begin():
            db.add(
                LlmProviderEvent(
                    account_id=account_id[:64],
                    account_label=account_label[:120],
                    provider=provider[:48],
                    model=model[:120],
                    status_code=status_code,
                    outcome=outcome[:32],
                    is_failover=is_failover,
                    failover_from_id=failover_from_id[:64] if failover_from_id else None,
                    latency_ms=latency_ms,
                    prompt_tokens=max(0, int(prompt_tokens or 0)),
                    completion_tokens=max(0, int(completion_tokens or 0)),
                    total_tokens=max(0, int(total_tokens or 0)),
                    rate_limit_requests_limit=info.get("requests_limit"),
                    rate_limit_requests_remaining=info.get("requests_remaining"),
                    rate_limit_requests_reset=info.get("requests_reset_raw"),
                    rate_limit_tokens_limit=info.get("tokens_limit"),
                    rate_limit_tokens_remaining=info.get("tokens_remaining"),
                    rate_limit_tokens_reset=info.get("tokens_reset_raw"),
                    error_message=error_message[:400] if error_message else None,
                )
            )
    except Exception:
        logger.debug("llm.event_record_failed", exc_info=True)


async def probe_llm_account(cand: ResolvedLLMAccount, settings: Settings) -> dict[str, Any]:
    """Run a lightweight live probe on a provider key + fetch OpenRouter credits if applicable."""
    preset = get_provider_preset(cand.provider)
    headers = {
        "Authorization": f"Bearer {cand.api_key}",
        "Content-Type": "application/json",
        **(preset.get("extra_headers") or {}),
    }
    url = f"{cand.base_url.rstrip('/')}/chat/completions"
    t0 = time.monotonic()
    openrouter_info: dict[str, Any] = {}

    async with httpx.AsyncClient(timeout=12.0) as client:
        if "openrouter.ai" in cand.base_url.lower():
            try:
                kr = await client.get(
                    "https://openrouter.ai/api/v1/auth/key",
                    headers={"Authorization": f"Bearer {cand.api_key}"},
                )
                if kr.status_code == 200:
                    data = kr.json().get("data") or {}
                    rem = data.get("limit_remaining")
                    usage_val = data.get("usage")
                    limit_val = data.get("limit")
                    if rem is None:
                        try:
                            cr = await client.get(
                                "https://openrouter.ai/api/v1/credits",
                                headers={"Authorization": f"Bearer {cand.api_key}"},
                            )
                            if cr.status_code == 200:
                                cdata = cr.json().get("data") or {}
                                tc = cdata.get("total_credits")
                                tu = cdata.get("total_usage")
                                if tc is not None and tu is not None:
                                    rem = max(0.0, float(tc) - float(tu))
                                    limit_val = float(tc)
                                    usage_val = float(tu)
                        except Exception:
                            pass
                    openrouter_info = {
                        "openrouter_usage": usage_val,
                        "openrouter_limit": limit_val,
                        "openrouter_limit_remaining": rem,
                        "openrouter_is_free_tier": data.get("is_free_tier"),
                    }
            except Exception:
                pass

        try:
            resp = await client.post(
                url,
                headers=headers,
                json={
                    "model": cand.model,
                    "messages": [{"role": "user", "content": "hi"}],
                    "max_tokens": 5,
                },
            )
            latency_ms = int((time.monotonic() - t0) * 1000)
            hdr_info = extract_rate_limit_headers(resp.headers)
            if resp.status_code == 200:
                usage_obj = {}
                try:
                    usage_obj = resp.json().get("usage") or {}
                except Exception:
                    usage_obj = {}
                p_tok = int(usage_obj.get("prompt_tokens") or 0)
                c_tok = int(usage_obj.get("completion_tokens") or 0)
                t_tok = int(usage_obj.get("total_tokens") or (p_tok + c_tok))
                clear_account_cooldown(cand.id)
                update_account_telemetry(
                    cand.id,
                    last_status_code=200,
                    last_latency_ms=latency_ms,
                    last_error="",
                    **hdr_info,
                    **openrouter_info,
                )
                return {
                    "ok": True,
                    "status_code": 200,
                    "latency_ms": latency_ms,
                    "model": cand.model,
                    "prompt_tokens": p_tok,
                    "completion_tokens": c_tok,
                    "total_tokens": t_tok,
                    "rate_limits": hdr_info,
                    "openrouter": openrouter_info or None,
                }

            err_msg = resp.text[:250]
            cd_sec = smart_cooldown_seconds(resp.status_code, hdr_info, err_msg)
            mark_account_cooldown(cand.id, f"http_{resp.status_code}: {err_msg[:100]}", seconds=cd_sec)
            update_account_telemetry(
                cand.id,
                last_status_code=resp.status_code,
                last_latency_ms=latency_ms,
                last_error=f"HTTP {resp.status_code}: {err_msg[:120]}",
                **hdr_info,
                **openrouter_info,
            )
            return {
                "ok": False,
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
                "error": err_msg,
                "rate_limits": hdr_info,
                "openrouter": openrouter_info or None,
            }
        except Exception as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            err_msg = str(exc)[:250]
            mark_account_cooldown(cand.id, f"network_error: {err_msg[:100]}", seconds=45)
            update_account_telemetry(
                cand.id,
                last_status_code=0,
                last_latency_ms=latency_ms,
                last_error=err_msg[:120],
            )
            return {"ok": False, "status_code": None, "latency_ms": latency_ms, "error": err_msg}
