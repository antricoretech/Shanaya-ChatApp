"""Admin runtime settings, encrypted API keys, face reference upload, and live connection tests."""
from __future__ import annotations

import socket
import time
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.core.settings import Settings
from shanaya_api.db.models import AppRuntimeSetting, utcnow
from shanaya_api.runtime_settings import (
    SPECS_BY_KEY,
    apply_runtime_settings_to_app,
    build_effective_settings,
    encrypt_secret,
    serialize_runtime_settings,
)

router = APIRouter()


class AdminSettingsUpdateInput(BaseModel):
    updates: dict[str, Any] = Field(default_factory=dict)
    clear_keys: list[str] = Field(default_factory=list)


@router.get("/settings")
async def get_runtime_settings(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    base_settings: Settings = getattr(request.app.state, "base_settings", request.app.state.settings)
    async with request.app.state.resources.sessions() as session:
        effective, overridden_keys = await build_effective_settings(base_settings, session)
    return {
        "items": serialize_runtime_settings(effective, overridden_keys),
        "categories": [
            {"id": "llm", "label": "Chat LLM & RAG"},
            {"id": "image", "label": "Image Generation & Face Ref"},
            {"id": "memory", "label": "Memory, Auth & Safety"},
            {"id": "email", "label": "Email (SMTP)"},
            {"id": "billing", "label": "Billing & Public Origin"},
        ],
    }


@router.put("/settings")
async def update_runtime_settings(
    request: Request,
    payload: AdminSettingsUpdateInput,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    base_settings: Settings = getattr(request.app.state, "base_settings", request.app.state.settings)
    changed_keys: list[str] = []

    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            for key in payload.clear_keys:
                if key in SPECS_BY_KEY:
                    await session.execute(delete(AppRuntimeSetting).where(AppRuntimeSetting.key == key))
                    changed_keys.append(f"{key}:reset")

            for key, raw_val in payload.updates.items():
                spec = SPECS_BY_KEY.get(key)
                if spec is None:
                    raise ApiError(400, "unknown_setting", f"Unknown setting key '{key}'.")

                if spec.value_type == "secret":
                    text_val = str(raw_val or "").strip()
                    if not text_val:
                        # Empty string keeps existing secret unchanged unless explicitly cleared
                        continue
                    row = await session.get(AppRuntimeSetting, key)
                    if row is None:
                        row = AppRuntimeSetting(key=key, category=spec.category, is_secret=True)
                        session.add(row)
                    row.category = spec.category
                    row.is_secret = True
                    row.encrypted_value = encrypt_secret(base_settings, text_val)
                    row.value_json = {}
                    row.updated_at = utcnow()
                    row.updated_by_admin_id = admin.admin_id
                    changed_keys.append(key)
                else:
                    try:
                        if spec.value_type == "bool":
                            typed: Any = raw_val if isinstance(raw_val, bool) else str(raw_val).lower() in {"1", "true", "yes", "on"}
                        elif spec.value_type == "int":
                            typed = int(raw_val)
                        elif spec.value_type == "float":
                            typed = float(raw_val)
                        else:
                            typed = str(raw_val or "").strip()
                    except (TypeError, ValueError):
                        raise ApiError(422, "invalid_setting_value", f"Invalid value for '{key}'.")

                    if spec.options and typed not in spec.options:
                        raise ApiError(422, "invalid_setting_option", f"'{key}' must be one of {list(spec.options)}.")

                    row = await session.get(AppRuntimeSetting, key)
                    if row is None:
                        row = AppRuntimeSetting(key=key, category=spec.category, is_secret=False)
                        session.add(row)
                    row.category = spec.category
                    row.is_secret = False
                    row.value_json = {"value": typed}
                    row.encrypted_value = None
                    row.updated_at = utcnow()
                    row.updated_by_admin_id = admin.admin_id
                    changed_keys.append(key)

            await log_admin_action(
                session,
                admin=admin,
                action="runtime_settings.updated",
                resource_type="app_runtime_settings",
                resource_id="global",
                details={"changed_keys": changed_keys},
                request=request,
            )

        effective = await apply_runtime_settings_to_app(request.app, session)
        _, overridden_keys = await build_effective_settings(base_settings, session)

    return {
        "changed_keys": changed_keys,
        "items": serialize_runtime_settings(effective, overridden_keys),
    }


@router.post("/settings/{key}/clear")
async def clear_secret_setting(
    request: Request,
    key: str,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    spec = SPECS_BY_KEY.get(key)
    if spec is None or spec.value_type != "secret":
        raise ApiError(404, "unknown_secret_setting", f"Unknown secret key '{key}'.")
    base_settings: Settings = getattr(request.app.state, "base_settings", request.app.state.settings)
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            row = await session.get(AppRuntimeSetting, key)
            if row is None:
                row = AppRuntimeSetting(key=key, category=spec.category, is_secret=True)
                session.add(row)
            row.category = spec.category
            row.is_secret = True
            row.encrypted_value = None
            row.value_json = {"cleared": True}
            row.updated_at = utcnow()
            row.updated_by_admin_id = admin.admin_id
            await log_admin_action(
                session,
                admin=admin,
                action="runtime_settings.secret_cleared",
                resource_type="app_runtime_settings",
                resource_id=key,
                details={},
                request=request,
            )
        effective = await apply_runtime_settings_to_app(request.app, session)
        _, overridden_keys = await build_effective_settings(base_settings, session)
    return {"items": serialize_runtime_settings(effective, overridden_keys)}


@router.delete("/settings/{key}")
async def reset_runtime_setting(
    request: Request,
    key: str,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    if key not in SPECS_BY_KEY:
        raise ApiError(404, "unknown_setting", f"Unknown setting key '{key}'.")
    base_settings: Settings = getattr(request.app.state, "base_settings", request.app.state.settings)
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            await session.execute(delete(AppRuntimeSetting).where(AppRuntimeSetting.key == key))
            await log_admin_action(
                session,
                admin=admin,
                action="runtime_settings.reset",
                resource_type="app_runtime_settings",
                resource_id=key,
                details={},
                request=request,
            )
        effective = await apply_runtime_settings_to_app(request.app, session)
        _, overridden_keys = await build_effective_settings(base_settings, session)
    return {"items": serialize_runtime_settings(effective, overridden_keys)}


@router.post("/settings/face-ref")
async def upload_face_reference(
    request: Request,
    file: UploadFile = File(...),
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ApiError(422, "invalid_image_type", "Face reference must be PNG, JPG, or WebP.")
    data = await file.read()
    if not data or len(data) > 15 * 1024 * 1024:
        raise ApiError(422, "invalid_image_size", "Image must be under 15 MB.")

    settings: Settings = request.app.state.settings
    dest_dir = settings.media_storage_dir / "persona_refs"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = (dest_dir / f"shanaya_face_ref{ext}").resolve()
    dest_path.write_bytes(data)

    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            row = await session.get(AppRuntimeSetting, "persona_face_ref")
            if row is None:
                row = AppRuntimeSetting(key="persona_face_ref", category="image", is_secret=False)
                session.add(row)
            row.value_json = {"value": str(dest_path)}
            row.updated_at = utcnow()
            row.updated_by_admin_id = admin.admin_id
            await log_admin_action(
                session,
                admin=admin,
                action="runtime_settings.face_ref_uploaded",
                resource_type="app_runtime_settings",
                resource_id="persona_face_ref",
                details={"bytes": len(data), "ext": ext},
                request=request,
            )
        await apply_runtime_settings_to_app(request.app, session)

    return {"persona_face_ref": str(dest_path), "bytes": len(data)}


@router.get("/settings/face-ref/preview")
async def preview_face_reference(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    settings: Settings = request.app.state.settings
    default_asset = Path(__file__).resolve().parents[3] / "persona" / "assets" / "shanaya_face_ref.png"
    configured = getattr(settings, "persona_face_ref", None)
    path = Path(configured) if configured else default_asset
    if not path.is_file():
        path = default_asset
    if not path.is_file():
        raise ApiError(404, "face_ref_not_found", "No face reference image found.")
    ext = path.suffix.lower()
    media_type = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
    return Response(
        content=path.read_bytes(),
        media_type=media_type,
        headers={"Cache-Control": "no-store"},
    )


@router.delete("/settings/face-ref")
async def reset_face_reference(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            await session.execute(delete(AppRuntimeSetting).where(AppRuntimeSetting.key == "persona_face_ref"))
            await log_admin_action(
                session,
                admin=admin,
                action="runtime_settings.face_ref_reset",
                resource_type="app_runtime_settings",
                resource_id="persona_face_ref",
                details={},
                request=request,
            )
        await apply_runtime_settings_to_app(request.app, session)
    return {"reset": True}


@router.post("/settings/test-llm")
async def test_llm_connection(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.key_pool import get_ordered_llm_candidates, load_llm_pool_from_db

    settings: Settings = request.app.state.settings
    async with request.app.state.resources.sessions() as session:
        await load_llm_pool_from_db(session, settings)

    candidates = get_ordered_llm_candidates(settings)
    if not candidates:
        return {"ok": False, "detail": "No LLM API key is currently configured. Add an account in LLM Accounts & Failover."}

    primary = candidates[0]
    base_url = primary.base_url.rstrip("/")
    api_key = primary.api_key

    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                f"{base_url}/models",
                headers={"Authorization": f"Bearer {api_key}"},
            )
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        if resp.status_code == 200:
            return {
                "ok": True,
                "latency_ms": latency_ms,
                "model": settings.llm_model,
                "detail": f"Connected via '{primary.label}' to {base_url} (HTTP 200 in {latency_ms} ms).",
            }
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "detail": f"'{primary.label}' returned HTTP {resp.status_code}.",
        }
    except Exception as exc:
        return {"ok": False, "detail": f"Connection failed via '{primary.label}': {type(exc).__name__}"}


@router.post("/settings/test-smtp")
async def test_smtp_connection(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    settings: Settings = request.app.state.settings
    started = time.perf_counter()
    try:
        with socket.create_connection((settings.smtp_host, settings.smtp_port), timeout=4.0):
            pass
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return {
            "ok": True,
            "latency_ms": latency_ms,
            "detail": f"TCP connection to {settings.smtp_host}:{settings.smtp_port} succeeded in {latency_ms} ms.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "detail": f"Could not reach {settings.smtp_host}:{settings.smtp_port} ({type(exc).__name__}).",
        }


FEATURE_FLAGS_KEY = "feature_flags"
DEFAULT_FEATURE_FLAGS: dict[str, dict[str, Any]] = {
    "referrals": {
        "label": "Referrals & Invite Rewards",
        "description": "Shareable referral codes, verified+chat reward payouts, and weekly/monthly leaderboards.",
        "enabled": False,
        "audience": "admin_only",
    },
    "festival_campaigns": {
        "label": "Festival Offer Codes & Campaigns",
        "description": "Admin-configurable festival promo codes and time-boxed bonus credit campaigns.",
        "enabled": False,
        "audience": "admin_only",
    },
    "voice_notes": {
        "label": "Shanaya Voice Notes",
        "description": "Warm Hinglish & English audio replies inside private chat.",
        "enabled": False,
        "audience": "admin_only",
    },
    "story_arcs": {
        "label": "Multi-Episode Story Arcs",
        "description": "Episodic narrative journeys with scheduled chapter drops.",
        "enabled": False,
        "audience": "admin_only",
    },
    "flash_drops": {
        "label": "Limited-Time Flash Drops",
        "description": "Countdown-driven exclusive photo/video drops.",
        "enabled": False,
        "audience": "admin_only",
    },
    "community_polls": {
        "label": "Shanaya Mood & Outfit Polls",
        "description": "Interactive voting on Shanaya's upcoming Discover & Moment themes.",
        "enabled": False,
        "audience": "admin_only",
    },
    "daily_streaks": {
        "label": "Daily Check-in Streaks",
        "description": "Consecutive daily visit streaks and milestone bonus rewards.",
        "enabled": False,
        "audience": "admin_only",
    },
}


class FeatureFlagItemInput(BaseModel):
    enabled: bool = False
    audience: str = Field(default="admin_only")


class FeatureFlagsUpdateInput(BaseModel):
    flags: dict[str, FeatureFlagItemInput] = Field(default_factory=dict)


def _merge_feature_flags(stored: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    stored = stored if isinstance(stored, dict) else {}
    for key, default_cfg in DEFAULT_FEATURE_FLAGS.items():
        override = stored.get(key) if isinstance(stored.get(key), dict) else {}
        audience = override.get("audience", default_cfg["audience"])
        if audience not in ("admin_only", "paid_members", "all_users"):
            audience = default_cfg["audience"]
        merged[key] = {
            "label": default_cfg["label"],
            "description": default_cfg["description"],
            "enabled": bool(override.get("enabled", default_cfg["enabled"])),
            "audience": audience,
        }
    return merged


@router.get("/settings/feature-flags")
async def get_feature_flags(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    async with request.app.state.resources.sessions() as session:
        row = await session.get(AppRuntimeSetting, FEATURE_FLAGS_KEY)
        stored = row.value_json if row and isinstance(row.value_json, dict) else {}
    return {"flags": _merge_feature_flags(stored)}


@router.put("/settings/feature-flags")
async def update_feature_flags(
    body: FeatureFlagsUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            row = await session.get(AppRuntimeSetting, FEATURE_FLAGS_KEY)
            current = row.value_json if row and isinstance(row.value_json, dict) else {}
            updated = dict(current)
            for key, item in body.flags.items():
                if key not in DEFAULT_FEATURE_FLAGS:
                    continue
                aud = item.audience if item.audience in ("admin_only", "paid_members", "all_users") else "admin_only"
                updated[key] = {"enabled": bool(item.enabled), "audience": aud}
            if row is None:
                row = AppRuntimeSetting(key=FEATURE_FLAGS_KEY, category="features", is_secret=False)
                session.add(row)
            row.value_json = updated
            row.updated_at = utcnow()
            row.updated_by_admin_id = admin.admin_id
            await log_admin_action(
                session,
                admin=admin,
                action="feature_flags.updated",
                resource_type="app_runtime_settings",
                resource_id=FEATURE_FLAGS_KEY,
                details={"flags": updated},
                request=request,
            )
    return {"flags": _merge_feature_flags(updated)}


class LLMAccountCreateInput(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    account_email: str = Field(default="", max_length=160)
    provider: str = Field(default="Groq", max_length=40)
    base_url: str = Field(default="", max_length=255)
    model: str = Field(default="", max_length=120)
    api_key: str = Field(..., min_length=8, max_length=300)
    sequence: int = Field(default=1, ge=1, le=999)
    is_default: bool = False
    enabled: bool = True


class LLMAccountUpdateInput(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    account_email: str = Field(default="", max_length=160)
    provider: str = Field(default="Groq", max_length=40)
    base_url: str = Field(default="", max_length=255)
    model: str = Field(default="", max_length=120)
    api_key: str | None = Field(default=None, max_length=300)
    sequence: int = Field(default=1, ge=1, le=999)
    is_default: bool = False
    enabled: bool = True


@router.get("/settings/llm-accounts")
async def list_llm_accounts(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    from shanaya_api.inference.key_pool import load_llm_pool_from_db, serialize_pool_for_admin

    settings: Settings = request.app.state.settings
    async with request.app.state.resources.sessions() as session:
        raw = await load_llm_pool_from_db(session, settings)
    return {"accounts": serialize_pool_for_admin(raw)}


@router.post("/settings/llm-accounts", status_code=201)
async def create_llm_account(
    body: LLMAccountCreateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.key_pool import (
        build_new_account_record,
        load_llm_pool_from_db,
        save_llm_pool_to_db,
        serialize_pool_for_admin,
    )

    settings: Settings = request.app.state.settings
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            raw = list(await load_llm_pool_from_db(session, settings))
            if body.is_default or len(raw) == 0:
                for item in raw:
                    item["is_default"] = False
                make_default = True
            else:
                make_default = False
            new_acc = build_new_account_record(
                settings,
                label=body.label,
                account_email=body.account_email,
                provider=body.provider,
                base_url=body.base_url,
                model=body.model,
                raw_api_key=body.api_key,
                sequence=body.sequence,
                is_default=make_default,
                enabled=body.enabled,
            )
            raw.append(new_acc)
            await save_llm_pool_to_db(session, settings, raw, admin.admin_id)
            await log_admin_action(
                session,
                admin=admin,
                action="llm_account.created",
                resource_type="app_runtime_settings",
                resource_id=new_acc["id"],
                details={"label": new_acc["label"], "sequence": new_acc["sequence"], "is_default": new_acc["is_default"]},
                request=request,
            )
    return {"accounts": serialize_pool_for_admin(raw)}


@router.patch("/settings/llm-accounts/{account_id}")
async def update_llm_account(
    account_id: str,
    body: LLMAccountUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.key_pool import (
        clear_account_cooldown,
        load_llm_pool_from_db,
        save_llm_pool_to_db,
        serialize_pool_for_admin,
    )
    from shanaya_api.runtime_settings import mask_secret

    settings: Settings = request.app.state.settings
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            raw = list(await load_llm_pool_from_db(session, settings))
            target = next((a for a in raw if str(a.get("id")) == account_id), None)
            if target is None:
                raise ApiError(404, "llm_account_not_found", "LLM account not found.")
            if body.is_default:
                for a in raw:
                    a["is_default"] = False
            target["label"] = body.label.strip()
            target["account_email"] = body.account_email.strip()
            target["provider"] = body.provider.strip() or "Groq"
            target["base_url"] = body.base_url.strip().rstrip("/")
            target["model"] = body.model.strip()
            target["sequence"] = max(1, int(body.sequence))
            target["is_default"] = bool(body.is_default)
            target["enabled"] = bool(body.enabled)
            if body.api_key and body.api_key.strip():
                target["encrypted_key"] = encrypt_secret(settings, body.api_key.strip())
                target["masked_key"] = mask_secret(body.api_key.strip())
                clear_account_cooldown(account_id)
            await save_llm_pool_to_db(session, settings, raw, admin.admin_id)
            await log_admin_action(
                session,
                admin=admin,
                action="llm_account.updated",
                resource_type="app_runtime_settings",
                resource_id=account_id,
                details={"label": target["label"], "sequence": target["sequence"], "is_default": target["is_default"], "enabled": target["enabled"]},
                request=request,
            )
    return {"accounts": serialize_pool_for_admin(raw)}


@router.post("/settings/llm-accounts/{account_id}/set-default")
async def set_default_llm_account(
    account_id: str,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.key_pool import (
        load_llm_pool_from_db,
        save_llm_pool_to_db,
        serialize_pool_for_admin,
    )

    settings: Settings = request.app.state.settings
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            raw = list(await load_llm_pool_from_db(session, settings))
            target = next((a for a in raw if str(a.get("id")) == account_id), None)
            if target is None:
                raise ApiError(404, "llm_account_not_found", "LLM account not found.")
            for a in raw:
                a["is_default"] = str(a.get("id")) == account_id
            target["enabled"] = True
            await save_llm_pool_to_db(session, settings, raw, admin.admin_id)
            await log_admin_action(
                session,
                admin=admin,
                action="llm_account.set_default",
                resource_type="app_runtime_settings",
                resource_id=account_id,
                details={"label": target.get("label")},
                request=request,
            )
    return {"accounts": serialize_pool_for_admin(raw)}


@router.post("/settings/llm-accounts/{account_id}/test")
async def test_llm_account(
    account_id: str,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.key_pool import (
        clear_account_cooldown,
        load_llm_pool_from_db,
        mark_account_cooldown,
    )
    from shanaya_api.runtime_settings import decrypt_secret

    settings: Settings = request.app.state.settings
    async with request.app.state.resources.sessions() as session:
        raw = await load_llm_pool_from_db(session, settings)
    target = next((a for a in raw if str(a.get("id")) == account_id), None)
    if target is None:
        raise ApiError(404, "llm_account_not_found", "LLM account not found.")

    api_key = decrypt_secret(settings, str(target.get("encrypted_key") or ""))
    if not api_key:
        return {"ok": False, "detail": "Could not decrypt stored API key."}

    base_url = (str(target.get("base_url") or "").strip().rstrip("/") or settings.llm_base_url.rstrip("/"))
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(f"{base_url}/models", headers={"Authorization": f"Bearer {api_key}"})
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        if resp.status_code == 200:
            clear_account_cooldown(account_id)
            return {"ok": True, "latency_ms": latency_ms, "detail": f"Connected ({latency_ms} ms) — Ready"}
        mark_account_cooldown(account_id, f"http_{resp.status_code}", 900 if resp.status_code in (401, 403) else 60)
        return {"ok": False, "latency_ms": latency_ms, "detail": f"Provider returned HTTP {resp.status_code}"}
    except Exception as exc:
        mark_account_cooldown(account_id, type(exc).__name__, 60)
        return {"ok": False, "detail": f"Connection failed: {type(exc).__name__}"}


@router.delete("/settings/llm-accounts/{account_id}")
async def delete_llm_account(
    account_id: str,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.key_pool import (
        clear_account_cooldown,
        load_llm_pool_from_db,
        save_llm_pool_to_db,
        serialize_pool_for_admin,
    )

    settings: Settings = request.app.state.settings
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            raw = [a for a in await load_llm_pool_from_db(session, settings) if str(a.get("id")) != account_id]
            if raw and not any(a.get("is_default") for a in raw):
                raw[0]["is_default"] = True
            await save_llm_pool_to_db(session, settings, raw, admin.admin_id)
            clear_account_cooldown(account_id)
            await log_admin_action(
                session,
                admin=admin,
                action="llm_account.deleted",
                resource_type="app_runtime_settings",
                resource_id=account_id,
                details={},
                request=request,
            )
    return {"accounts": serialize_pool_for_admin(raw)}


class ImageMasterPromptsUpdateInput(BaseModel):
    reference_lock_prefix: str = Field(..., min_length=10, max_length=1200)
    persona_visual_json: dict[str, Any] = Field(default_factory=dict)
    chat_master_prompt: str = Field(..., min_length=10, max_length=1500)
    discover_master_prompt: str = Field(..., min_length=10, max_length=1500)
    moments_master_prompt: str = Field(..., min_length=10, max_length=1500)
    quality_guardrails: str = Field(default="", max_length=1000)


def _build_prompt_previews(cfg: dict[str, Any]) -> dict[str, str]:
    from shanaya_api.inference.image_prompts import compile_pixverse_prompt

    return {
        "chat": compile_pixverse_prompt(
            "chat",
            "wearing a deep crimson silk saree on an evening heritage veranda, calm closed-lip smile",
            has_reference_image=True,
            aspect_ratio="3:4",
            override_config=cfg,
        ),
        "discover": compile_pixverse_prompt(
            "discover",
            "wearing a muted olive-green linen shirt seated under a bougainvillea pergola overlooking the beach",
            has_reference_image=True,
            aspect_ratio="9:16",
            override_config=cfg,
        ),
        "moments": compile_pixverse_prompt(
            "moments",
            "wearing an ivory embroidered kurta dress seated on sandstone steps in a Jaipur courtyard",
            has_reference_image=True,
            aspect_ratio="3:4",
            override_config=cfg,
        ),
    }


@router.get("/settings/image-prompts")
async def get_image_master_prompts(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    from shanaya_api.inference.image_prompts import load_image_prompts_from_db

    async with request.app.state.resources.sessions() as session:
        cfg = await load_image_prompts_from_db(session)
    return {"config": cfg, "compiled_preview": _build_prompt_previews(cfg)}


@router.put("/settings/image-prompts")
async def update_image_master_prompts(
    body: ImageMasterPromptsUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.image_prompts import save_image_prompts_to_db

    updates = body.model_dump()
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            cfg = await save_image_prompts_to_db(session, updates, admin.admin_id)
            await log_admin_action(
                session,
                admin=admin,
                action="image_master_prompts.updated",
                resource_type="app_runtime_settings",
                resource_id="image_master_prompts",
                details={"updated_keys": list(updates.keys())},
                request=request,
            )
    return {"config": cfg, "compiled_preview": _build_prompt_previews(cfg)}


@router.post("/settings/image-prompts/reset")
async def reset_image_master_prompts(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    from shanaya_api.inference.image_prompts import (
        DEFAULT_IMAGE_MASTER_PROMPTS,
        save_image_prompts_to_db,
    )

    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            cfg = await save_image_prompts_to_db(session, DEFAULT_IMAGE_MASTER_PROMPTS, admin.admin_id)
            await log_admin_action(
                session,
                admin=admin,
                action="image_master_prompts.reset",
                resource_type="app_runtime_settings",
                resource_id="image_master_prompts",
                details={},
                request=request,
            )
    return {"config": cfg, "compiled_preview": _build_prompt_previews(cfg)}
