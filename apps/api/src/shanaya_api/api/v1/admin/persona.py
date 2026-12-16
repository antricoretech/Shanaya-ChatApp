"""Admin Persona, Modes & Languages endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.db.models import AppRuntimeSetting, utcnow
from shanaya_api.persona_admin import (
    PERSONA_SETTING_KEY,
    apply_persona_override_to_app,
    load_persona_override,
    serialize_persona_state,
)

router = APIRouter()


class StyleGuideInput(BaseModel):
    style: str = Field(min_length=2, max_length=40)
    instruction: str = Field(min_length=5, max_length=2000)


class FestivalEntryInput(BaseModel):
    date: str = Field(min_length=4, max_length=20)
    badge: str = Field(min_length=2, max_length=120)
    icebreaker: str = Field(default="", max_length=240)


class AdminPersonaUpdateInput(BaseModel):
    display_name: str = Field(min_length=2, max_length=80)
    age: int = Field(ge=18, le=99)
    city: str = Field(min_length=2, max_length=120)
    occupation: str = Field(min_length=2, max_length=160)
    tagline: str = Field(min_length=2, max_length=240)
    bio: str = Field(min_length=10, max_length=2000)
    opening_line: str = Field(min_length=2, max_length=400)
    custom_status: str = Field(default="", max_length=120)
    custom_festivals: list[FestivalEntryInput] = Field(default_factory=list, max_length=50)
    texting_style: str = Field(min_length=2, max_length=400)
    flirting_style: str = Field(min_length=2, max_length=400)
    likes: list[str] = Field(default_factory=list, max_length=30)
    dislikes: list[str] = Field(default_factory=list, max_length=30)
    hobbies: list[str] = Field(default_factory=list, max_length=30)
    quirks: list[str] = Field(default_factory=list, max_length=30)
    values: list[str] = Field(default_factory=list, max_length=30)
    enabled_modes: list[str] = Field(default_factory=list, max_length=10)
    enabled_languages: list[str] = Field(default_factory=list, max_length=20)
    traits: list[str] = Field(min_length=1, max_length=20)
    canonical_instruction: str = Field(min_length=20, max_length=8000)
    safety_instruction: str = Field(min_length=20, max_length=8000)
    style_guides: list[StyleGuideInput] = Field(default_factory=list, max_length=10)


@router.get("/persona")
async def admin_get_persona(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    async with request.app.state.resources.sessions() as session:
        override = await load_persona_override(session)
    return serialize_persona_state(request.app.state.persona_engine.config, override)


@router.put("/persona")
async def admin_update_persona(
    request: Request,
    payload: AdminPersonaUpdateInput,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    data = payload.model_dump()
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            row = await session.get(AppRuntimeSetting, PERSONA_SETTING_KEY)
            if row is None:
                row = AppRuntimeSetting(key=PERSONA_SETTING_KEY, category="persona", is_secret=False)
                session.add(row)
            row.category = "persona"
            row.is_secret = False
            row.value_json = data
            row.updated_at = utcnow()
            row.updated_by_admin_id = admin.admin_id
            await log_admin_action(
                session,
                admin=admin,
                action="persona.config.updated",
                resource_type="app_runtime_settings",
                resource_id=PERSONA_SETTING_KEY,
                details={
                    "display_name": payload.display_name,
                    "enabled_modes": payload.enabled_modes,
                    "enabled_languages": payload.enabled_languages,
                },
                request=request,
            )
        effective = await apply_persona_override_to_app(request.app, session)
    return serialize_persona_state(effective, data)


@router.post("/persona/reset")
async def admin_reset_persona(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as session:
        async with session.begin():
            await session.execute(delete(AppRuntimeSetting).where(AppRuntimeSetting.key == PERSONA_SETTING_KEY))
            await log_admin_action(
                session,
                admin=admin,
                action="persona.config.reset",
                resource_type="app_runtime_settings",
                resource_id=PERSONA_SETTING_KEY,
                details={},
                request=request,
            )
        effective = await apply_persona_override_to_app(request.app, session)
    return serialize_persona_state(effective, {})
