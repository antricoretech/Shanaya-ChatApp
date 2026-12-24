"""Admin AI Providers, Multi-Key Pool, Quota & Failover Monitor endpoints."""
from __future__ import annotations

import csv
import io
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AppRuntimeSetting, LlmProviderEvent, utcnow
from shanaya_api.inference.key_pool import (
    _resolve_raw_accounts,
    build_new_account_record,
    clear_account_cooldown,
    load_llm_pool_from_db,
    probe_llm_account,
    record_llm_event,
    save_llm_pool_to_db,
    serialize_pool_for_admin,
)
from shanaya_api.inference.provider_presets import PROVIDER_PRESETS, get_provider_preset
from shanaya_api.runtime_settings import apply_runtime_settings_to_app, decrypt_secret, encrypt_secret, mask_secret

router = APIRouter(prefix="/ai-providers")


class AiProviderAccountCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=100)
    account_email: str = Field(default="", max_length=200)
    provider: str = Field(default="Groq", min_length=1, max_length=48)
    base_url: str = Field(default="", max_length=300)
    model: str = Field(default="", max_length=120)
    api_key: str = Field(..., min_length=6, max_length=512)
    sequence: int = Field(default=1, ge=1, le=999)
    is_default: bool = False
    enabled: bool = True


class AiProviderAccountPatch(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=100)
    account_email: str | None = Field(default=None, max_length=200)
    provider: str | None = Field(default=None, min_length=1, max_length=48)
    base_url: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=120)
    api_key: str | None = Field(default=None, min_length=6, max_length=512)
    sequence: int | None = Field(default=None, ge=1, le=999)
    is_default: bool | None = None
    enabled: bool | None = None


class AiProviderFetchModelsInput(BaseModel):
    provider: str = Field(default="Groq", min_length=1, max_length=48)
    base_url: str = Field(default="", max_length=300)
    api_key: str = Field(default="", max_length=512)
    account_id: str | None = None


class AiProviderRoutingModePatch(BaseModel):
    routing_mode: str = Field(..., pattern="^(smart_round_robin|strict_sequence)$")


def _window_start(range_name: str):
    now = utcnow()
    if range_name == "today":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if range_name == "7d":
        return now - timedelta(days=7)
    if range_name == "30d":
        return now - timedelta(days=30)
    return now - timedelta(hours=24)


@router.get("/presets")
async def list_ai_provider_presets(
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    return list(PROVIDER_PRESETS.values())


@router.post("/fetch-models")
async def fetch_ai_provider_models(
    request: Request,
    body: AiProviderFetchModelsInput,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    import httpx

    s = request.app.state.settings
    preset = get_provider_preset(body.provider)
    resolved_base = (body.base_url or preset.get("base_url") or "").strip().rstrip("/")
    if not resolved_base:
        raise ApiError(422, "base_url_required", "Enter Base URL before fetching models.")

    api_key = body.api_key.strip()
    if not api_key and body.account_id:
        async with request.app.state.resources.sessions() as db:
            raw = await load_llm_pool_from_db(db, s)
        target = next((a for a in raw if str(a.get("id")) == body.account_id), None)
        if target and target.get("encrypted_key"):
            api_key = decrypt_secret(s, str(target["encrypted_key"]))
    if not api_key:
        raise ApiError(422, "api_key_required", "Enter an API key first to fetch available models.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        **(preset.get("extra_headers") or {}),
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(f"{resolved_base}/models", headers=headers)
        if resp.status_code != 200:
            raise ApiError(400, "provider_models_error", f"HTTP {resp.status_code}: {resp.text[:200]}")
        payload = resp.json()
        rows = payload.get("data") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            rows = []
        models = sorted(
            {str(r.get("id")).strip() for r in rows if isinstance(r, dict) and r.get("id")}
        )
        return {"ok": True, "count": len(models), "models": models}
    except ApiError:
        raise
    except Exception as exc:
        raise ApiError(400, "provider_models_error", f"Failed to fetch models: {str(exc)[:200]}") from exc


@router.get("/dashboard")
async def ai_providers_dashboard(
    request: Request,
    range_name: str = Query(default="24h", alias="range", pattern="^(today|24h|7d|30d)$"),
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    since = _window_start(range_name)
    s = request.app.state.settings
    async with request.app.state.resources.sessions() as db:
        raw_accounts = await load_llm_pool_from_db(db, s)
        accounts = serialize_pool_for_admin(raw_accounts)

        agg_rows = (
            await db.execute(
                select(
                    LlmProviderEvent.account_id,
                    func.count(LlmProviderEvent.id).label("calls"),
                    func.sum(case((LlmProviderEvent.outcome == "success", 1), else_=0)).label("successes"),
                    func.sum(case((LlmProviderEvent.is_failover == True, 1), else_=0)).label("failovers"),  # noqa: E712
                    func.coalesce(func.sum(LlmProviderEvent.prompt_tokens), 0).label("prompt_tokens"),
                    func.coalesce(func.sum(LlmProviderEvent.completion_tokens), 0).label("completion_tokens"),
                    func.coalesce(func.sum(LlmProviderEvent.total_tokens), 0).label("tokens"),
                    func.avg(LlmProviderEvent.latency_ms).label("avg_latency"),
                )
                .where(LlmProviderEvent.created_at >= since)
                .group_by(LlmProviderEvent.account_id)
            )
        ).all()

        stats_by_acc = {
            row.account_id: {
                "calls": int(row.calls or 0),
                "successes": int(row.successes or 0),
                "failed": max(0, int(row.calls or 0) - int(row.successes or 0)),
                "failovers": int(row.failovers or 0),
                "prompt_tokens": int(row.prompt_tokens or 0),
                "completion_tokens": int(row.completion_tokens or 0),
                "tokens": int(row.tokens or 0),
                "avg_latency_ms": int(round(float(row.avg_latency))) if row.avg_latency is not None else None,
            }
            for row in agg_rows
        }

        # Latest DB rate-limit snapshot per account (used if in-memory cache is cold after restart)
        latest_rl_by_acc: dict[str, dict[str, Any]] = {}
        for acc in accounts:
            acc_id = acc["id"]
            latest_ev = await db.scalar(
                select(LlmProviderEvent)
                .where(LlmProviderEvent.account_id == acc_id)
                .order_by(LlmProviderEvent.created_at.desc())
                .limit(1)
            )
            if latest_ev:
                latest_rl_by_acc[acc_id] = {
                    "last_status_code": latest_ev.status_code,
                    "last_latency_ms": latest_ev.latency_ms,
                    "last_used_at": latest_ev.created_at.isoformat(),
                    "requests_limit": latest_ev.rate_limit_requests_limit,
                    "requests_remaining": latest_ev.rate_limit_requests_remaining,
                    "requests_reset_raw": latest_ev.rate_limit_requests_reset,
                    "tokens_limit": latest_ev.rate_limit_tokens_limit,
                    "tokens_remaining": latest_ev.rate_limit_tokens_remaining,
                    "tokens_reset_raw": latest_ev.rate_limit_tokens_reset,
                    "last_error": latest_ev.error_message,
                }

        total_calls = 0
        total_success = 0
        total_tokens = 0
        total_failovers = 0
        latencies: list[int] = []
        providers_map: dict[str, dict[str, Any]] = {}

        for acc in accounts:
            acc_id = acc["id"]
            st = stats_by_acc.get(
                acc_id,
                {
                    "calls": 0,
                    "successes": 0,
                    "failed": 0,
                    "failovers": 0,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "tokens": 0,
                    "avg_latency_ms": None,
                },
            )
            acc["stats"] = st
            db_tel = latest_rl_by_acc.get(acc_id, {})
            mem_tel = acc.get("telemetry") or {}
            merged_tel = {**db_tel, **mem_tel}
            acc["telemetry"] = merged_tel

            total_calls += st["calls"]
            total_success += st["successes"]
            total_tokens += st["tokens"]
            total_failovers += st["failovers"]
            if st["avg_latency_ms"] is not None:
                latencies.append(st["avg_latency_ms"])

            p_name = acc["provider"]
            grp = providers_map.setdefault(
                p_name,
                {
                    "provider": p_name,
                    "total_keys": 0,
                    "enabled_keys": 0,
                    "healthy_keys": 0,
                    "cooldown_keys": 0,
                    "disabled_keys": 0,
                    "calls": 0,
                    "successes": 0,
                    "failed": 0,
                    "failovers": 0,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "tokens": 0,
                    "requests_remaining_total": 0,
                    "requests_limit_total": 0,
                    "has_requests_quota": False,
                    "tokens_remaining_total": 0,
                    "tokens_limit_total": 0,
                    "has_tokens_quota": False,
                    "openrouter_credits_remaining": 0.0,
                    "has_openrouter_credits": False,
                    "avg_latency_ms": None,
                    "_latencies": [],
                    "accounts": [],
                },
            )
            grp["total_keys"] += 1
            if acc["enabled"]:
                grp["enabled_keys"] += 1
                if acc["in_cooldown"]:
                    grp["cooldown_keys"] += 1
                else:
                    grp["healthy_keys"] += 1
                if merged_tel.get("requests_remaining") is not None:
                    grp["requests_remaining_total"] += int(merged_tel["requests_remaining"])
                    grp["has_requests_quota"] = True
                if merged_tel.get("requests_limit") is not None:
                    grp["requests_limit_total"] += int(merged_tel["requests_limit"])
                if merged_tel.get("tokens_remaining") is not None:
                    grp["tokens_remaining_total"] += int(merged_tel["tokens_remaining"])
                    grp["has_tokens_quota"] = True
                if merged_tel.get("tokens_limit") is not None:
                    grp["tokens_limit_total"] += int(merged_tel["tokens_limit"])
                if merged_tel.get("openrouter_limit_remaining") is not None:
                    grp["openrouter_credits_remaining"] += float(merged_tel["openrouter_limit_remaining"])
                    grp["has_openrouter_credits"] = True
            else:
                grp["disabled_keys"] += 1

            grp["calls"] += st["calls"]
            grp["successes"] += st["successes"]
            grp["failed"] += st["failed"]
            grp["failovers"] += st["failovers"]
            grp["prompt_tokens"] += st["prompt_tokens"]
            grp["completion_tokens"] += st["completion_tokens"]
            grp["tokens"] += st["tokens"]
            if st["avg_latency_ms"] is not None:
                grp["_latencies"].append(st["avg_latency_ms"])
            grp["accounts"].append(acc)

        for grp in providers_map.values():
            lats = grp.pop("_latencies", [])
            grp["avg_latency_ms"] = int(round(sum(lats) / len(lats))) if lats else None
            grp["success_rate"] = round((grp["successes"] / grp["calls"]) * 100.0, 1) if grp["calls"] else 100.0
            grp["openrouter_credits_remaining"] = round(grp["openrouter_credits_remaining"], 4)

        overall_req_rem = sum(g["requests_remaining_total"] for g in providers_map.values() if g["has_requests_quota"])
        overall_req_lim = sum(g["requests_limit_total"] for g in providers_map.values() if g["has_requests_quota"])
        overall_tok_rem = sum(g["tokens_remaining_total"] for g in providers_map.values() if g["has_tokens_quota"])
        overall_tok_lim = sum(g["tokens_limit_total"] for g in providers_map.values() if g["has_tokens_quota"])

        enabled_accounts = [a for a in accounts if a["enabled"]]
        healthy_keys = sum(1 for a in enabled_accounts if not a["in_cooldown"])
        cooldown_keys = sum(1 for a in enabled_accounts if a["in_cooldown"])
        default_acc = next((a for a in enabled_accounts if a["is_default"]), enabled_accounts[0] if enabled_accounts else None)

        return {
            "range": range_name,
            "summary": {
                "total_providers": len(providers_map),
                "total_keys": len(accounts),
                "enabled_keys": len(enabled_accounts),
                "healthy_keys": healthy_keys,
                "cooldown_keys": cooldown_keys,
                "calls_window": total_calls,
                "tokens_window": total_tokens,
                "failovers_window": total_failovers,
                "requests_remaining_total": overall_req_rem,
                "requests_limit_total": overall_req_lim,
                "tokens_remaining_total": overall_tok_rem,
                "tokens_limit_total": overall_tok_lim,
                "success_rate": round((total_success / total_calls) * 100.0, 1) if total_calls else 100.0,
                "avg_latency_ms": int(round(sum(latencies) / len(latencies))) if latencies else None,
                "active_default": f"{default_acc['provider']} · {default_acc['label']}" if default_acc else "None (.env fallback)",
                "routing_mode": getattr(s, "llm_routing_mode", "smart_round_robin"),
            },
            "providers": list(providers_map.values()),
            "accounts": accounts,
        }


@router.patch("/routing-mode")
async def update_routing_mode(
    request: Request,
    body: AiProviderRoutingModePatch,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        row = await db.get(AppRuntimeSetting, "llm_routing_mode")
        if row:
            row.value_json = {"value": body.routing_mode}
            row.updated_at = now
            row.updated_by_admin_id = admin.admin_id
        else:
            db.add(
                AppRuntimeSetting(
                    key="llm_routing_mode",
                    category="llm",
                    value_json={"value": body.routing_mode},
                    is_secret=False,
                    updated_at=now,
                    updated_by_admin_id=admin.admin_id,
                )
            )
        await log_admin_action(
            db, admin, "ai_routing_mode_update", "settings", "llm_routing_mode",
            {"routing_mode": body.routing_mode}, request,
        )
        await apply_runtime_settings_to_app(request.app, db)
    return {"routing_mode": body.routing_mode}


@router.post("/accounts", status_code=201)
async def create_ai_provider_account(
    request: Request,
    body: AiProviderAccountCreate,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    s = request.app.state.settings
    preset = get_provider_preset(body.provider)
    resolved_base = (body.base_url or preset.get("base_url") or s.llm_base_url).strip().rstrip("/")
    resolved_model = (body.model or preset.get("default_model") or s.llm_model).strip()
    if not resolved_base:
        raise ApiError(422, "base_url_required", "Base URL is required for custom providers.")
    if not resolved_model:
        raise ApiError(422, "model_required", "Model ID is required.")

    async with request.app.state.resources.sessions() as db, db.begin():
        raw = list(await load_llm_pool_from_db(db, s))
        if body.is_default or len(raw) == 0:
            for item in raw:
                item["is_default"] = False
            is_def = True
        else:
            is_def = False

        rec = build_new_account_record(
            s,
            label=body.label,
            account_email=body.account_email,
            provider=preset.get("id", body.provider),
            base_url=resolved_base,
            model=resolved_model,
            raw_api_key=body.api_key,
            sequence=body.sequence,
            is_default=is_def,
            enabled=body.enabled,
        )
        raw.append(rec)
        await save_llm_pool_to_db(db, s, raw, admin.admin_id)
        await log_admin_action(
            db, admin, "ai_provider_account_create", "llm_account", rec["id"],
            {"provider": rec["provider"], "label": rec["label"], "model": rec["model"]}, request,
        )
        return serialize_pool_for_admin(raw)


@router.patch("/accounts/{account_id}")
async def update_ai_provider_account(
    request: Request,
    account_id: str,
    body: AiProviderAccountPatch,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    s = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        raw = list(await load_llm_pool_from_db(db, s))
        target = next((a for a in raw if str(a.get("id")) == account_id), None)
        if target is None:
            raise ApiError(404, "not_found", "Provider account not found.")

        if body.is_default is True:
            for item in raw:
                item["is_default"] = False
            target["is_default"] = True
        elif body.is_default is False:
            target["is_default"] = False

        if body.label is not None:
            target["label"] = body.label.strip()
        if body.account_email is not None:
            target["account_email"] = body.account_email.strip()
        if body.provider is not None:
            target["provider"] = body.provider.strip()
        if body.base_url is not None:
            target["base_url"] = body.base_url.strip().rstrip("/")
        if body.model is not None:
            target["model"] = body.model.strip()
        if body.sequence is not None:
            target["sequence"] = max(1, int(body.sequence))
        if body.enabled is not None:
            target["enabled"] = bool(body.enabled)
        if body.api_key is not None and body.api_key.strip():
            target["encrypted_key"] = encrypt_secret(s, body.api_key.strip())
            target["masked_key"] = mask_secret(body.api_key.strip())
            clear_account_cooldown(account_id)

        await save_llm_pool_to_db(db, s, raw, admin.admin_id)
        await log_admin_action(
            db, admin, "ai_provider_account_update", "llm_account", account_id,
            {"label": target.get("label"), "provider": target.get("provider"), "enabled": target.get("enabled")}, request,
        )
        return serialize_pool_for_admin(raw)


@router.delete("/accounts/{account_id}")
async def delete_ai_provider_account(
    request: Request,
    account_id: str,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    s = request.app.state.settings
    async with request.app.state.resources.sessions() as db, db.begin():
        raw = list(await load_llm_pool_from_db(db, s))
        remaining = [a for a in raw if str(a.get("id")) != account_id]
        if len(remaining) == len(raw):
            raise ApiError(404, "not_found", "Provider account not found.")
        if remaining and not any(a.get("is_default") for a in remaining):
            remaining[0]["is_default"] = True
        clear_account_cooldown(account_id)
        await save_llm_pool_to_db(db, s, remaining, admin.admin_id)
        await log_admin_action(db, admin, "ai_provider_account_delete", "llm_account", account_id, {}, request)
        return serialize_pool_for_admin(remaining)


@router.post("/accounts/{account_id}/clear-cooldown")
async def clear_ai_provider_cooldown(
    request: Request,
    account_id: str,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    clear_account_cooldown(account_id)
    return {"status": "cleared", "account_id": account_id}


@router.post("/accounts/{account_id}/test")
async def test_ai_provider_account(
    request: Request,
    account_id: str,
    admin: AdminIdentity = Depends(require_admin("settings:write")),
):
    s = request.app.state.settings
    async with request.app.state.resources.sessions() as db:
        raw = await load_llm_pool_from_db(db, s)
        resolved = _resolve_raw_accounts(raw, s)
    cand = next((a for a in resolved if a.id == account_id), None)
    if cand is None:
        raise ApiError(404, "not_found", "Provider account not found.")

    res = await probe_llm_account(cand, s)
    await record_llm_event(
        request.app.state.resources,
        account_id=cand.id,
        account_label=cand.label,
        provider=cand.provider,
        model=cand.model,
        status_code=res.get("status_code"),
        outcome="success" if res["ok"] else ("rate_limited" if res.get("status_code") == 429 else "auth_error" if res.get("status_code") in (401, 402, 403) else "server_error"),
        latency_ms=res.get("latency_ms"),
        prompt_tokens=res.get("prompt_tokens", 0),
        completion_tokens=res.get("completion_tokens", 0),
        total_tokens=res.get("total_tokens", 0),
        headers_info=res.get("rate_limits"),
        error_message=res.get("error"),
    )
    return res


@router.get("/events")
async def list_ai_provider_events(
    request: Request,
    provider: str | None = None,
    account_id: str | None = None,
    outcome: str | None = None,
    failover_only: bool = False,
    limit: int = Query(default=100, ge=1, le=300),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    async with request.app.state.resources.sessions() as db:
        q = select(LlmProviderEvent).order_by(LlmProviderEvent.created_at.desc())
        if provider:
            q = q.where(LlmProviderEvent.provider == provider)
        if account_id:
            q = q.where(LlmProviderEvent.account_id == account_id)
        if outcome:
            q = q.where(LlmProviderEvent.outcome == outcome)
        if failover_only:
            q = q.where(LlmProviderEvent.is_failover == True)  # noqa: E712
        rows = (await db.scalars(q.limit(limit).offset(offset))).all()
        return [
            {
                "id": str(r.id),
                "account_id": r.account_id,
                "account_label": r.account_label,
                "provider": r.provider,
                "model": r.model,
                "status_code": r.status_code,
                "outcome": r.outcome,
                "is_failover": r.is_failover,
                "failover_from_id": r.failover_from_id,
                "latency_ms": r.latency_ms,
                "prompt_tokens": r.prompt_tokens,
                "completion_tokens": r.completion_tokens,
                "total_tokens": r.total_tokens,
                "requests_remaining": r.rate_limit_requests_remaining,
                "requests_limit": r.rate_limit_requests_limit,
                "requests_reset": r.rate_limit_requests_reset,
                "tokens_remaining": r.rate_limit_tokens_remaining,
                "tokens_limit": r.rate_limit_tokens_limit,
                "tokens_reset": r.rate_limit_tokens_reset,
                "error_message": r.error_message,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]


@router.get("/events/export")
async def export_ai_provider_events_csv(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("settings:read")),
):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(select(LlmProviderEvent).order_by(LlmProviderEvent.created_at.desc()).limit(2000))).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "created_at", "provider", "account_label", "model", "status_code", "outcome",
        "is_failover", "latency_ms", "prompt_tokens", "completion_tokens", "total_tokens",
        "requests_remaining", "requests_limit", "tokens_remaining", "tokens_limit", "error_message",
    ])
    for r in rows:
        writer.writerow([
            r.created_at.isoformat(), r.provider, r.account_label, r.model, r.status_code or "",
            r.outcome, r.is_failover, r.latency_ms or "", r.prompt_tokens, r.completion_tokens,
            r.total_tokens, r.rate_limit_requests_remaining or "", r.rate_limit_requests_limit or "",
            r.rate_limit_tokens_remaining or "", r.rate_limit_tokens_limit or "", r.error_message or "",
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=shanaya-ai-provider-events.csv"},
    )
