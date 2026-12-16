"""Admin runtime settings, encrypted API keys, face reference upload, and live connection tests."""
from __future__ import annotations

import socket
import time
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Depends, File, Request, UploadFile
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


@router.post("/settings/test-llm")
async def test_llm_connection(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    settings: Settings = request.app.state.settings
    base_url = settings.llm_base_url.rstrip("/")
    api_key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else ""
    if not api_key:
        return {"ok": False, "detail": "No LLM API key is currently configured."}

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
                "detail": f"Connected to {base_url} (HTTP 200 in {latency_ms} ms).",
            }
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "detail": f"Provider returned HTTP {resp.status_code}.",
        }
    except Exception as exc:
        return {"ok": False, "detail": f"Connection failed: {type(exc).__name__}"}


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
