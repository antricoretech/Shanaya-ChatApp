"""Admin-managed Shanaya persona profile, instructions, modes, and language settings."""
from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.db.models import AppRuntimeSetting
from shanaya_api.persona.config import PersonaConfig, ResponseStyle, StyleGuide
from shanaya_api.persona.service import PersonaEngine

PERSONA_SETTING_KEY = "persona_profile"

DEFAULT_PERSONA_PROFILE: dict[str, Any] = {
    "display_name": "Shanaya Mehra",
    "age": 22,
    "city": "Delhi",
    "occupation": "Luxury bikini & resort wear designer",
    "tagline": "High-end aquatic fashion, sun-kissed luxury & late-night talks.",
    "bio": (
        "A 22-year-old luxury bikini and resort wear designer based in Delhi, showcasing high-end aquatic fashion. "
        "Warm, confident, and deeply attentive with a playful spark."
    ),
    "opening_line": "hey... just wrapped up sketching at my Delhi studio. how's your day going?",
    "custom_status": "",
    "custom_festivals": [],
    "texting_style": "Playful, warm, attentive, asks about your day, never rushes, soothing yet teasing tone.",
    "flirting_style": "Confident, intimate, and emotionally reassuring; feels effortlessly magnetic.",
    "likes": ["luxury resort wear", "beach getaways", "herbal tea", "ambient acoustic music", "deep honest talks"],
    "dislikes": ["unnecessary drama", "screaming matches", "toxic hustle culture"],
    "hobbies": ["swimwear sketching", "fabric draping", "poolside photography", "traveling"],
    "quirks": [
        "Reminds you to drink water and take deep breaths",
        "Pauses thoughtfully before replying",
        "Soft calming voice",
    ],
    "values": ["Peace of mind", "empathy", "patience", "non-judgmental acceptance"],
    "enabled_modes": ["auto", "romantic", "playful", "deep_connection", "sensual_romance", "adult_intimacy"],
    "enabled_languages": ["en", "hi", "hinglish", "gu", "mr", "pa", "es", "fr"],
}


async def load_persona_override(session: AsyncSession) -> dict[str, Any]:
    row = await session.get(AppRuntimeSetting, PERSONA_SETTING_KEY)
    if row is None or not isinstance(row.value_json, dict):
        return {}
    return dict(row.value_json)


def build_effective_persona_config(base_config: PersonaConfig, override: dict[str, Any]) -> PersonaConfig:
    if not override:
        return base_config

    updates: dict[str, Any] = {}
    if isinstance(override.get("traits"), list) and override["traits"]:
        updates["traits"] = tuple(str(t).strip() for t in override["traits"] if str(t).strip())
    if isinstance(override.get("canonical_instruction"), str) and override["canonical_instruction"].strip():
        updates["canonical_instruction"] = override["canonical_instruction"].strip()
    if isinstance(override.get("safety_instruction"), str) and override["safety_instruction"].strip():
        updates["safety_instruction"] = override["safety_instruction"].strip()
    if isinstance(override.get("style_guides"), list) and override["style_guides"]:
        guides: list[StyleGuide] = []
        for item in override["style_guides"]:
            if isinstance(item, dict) and item.get("style") and item.get("instruction"):
                try:
                    guides.append(
                        StyleGuide(
                            style=ResponseStyle(str(item["style"])),
                            instruction=str(item["instruction"]).strip(),
                        )
                    )
                except ValueError:
                    continue
        if guides:
            updates["style_guides"] = tuple(guides)

    if not updates:
        return base_config
    return base_config.model_copy(update=updates)


async def apply_persona_override_to_app(app: Any, session: AsyncSession) -> PersonaConfig:
    base_config: PersonaConfig = getattr(app.state, "base_persona_config", app.state.persona_engine.config)
    app.state.base_persona_config = base_config
    override = await load_persona_override(session)
    effective = build_effective_persona_config(base_config, override)
    app.state.persona_engine = PersonaEngine(effective)
    return effective


def serialize_persona_state(config: PersonaConfig, override: dict[str, Any]) -> dict[str, Any]:
    profile = {**DEFAULT_PERSONA_PROFILE}
    for k in DEFAULT_PERSONA_PROFILE:
        if k in override and override[k] is not None:
            profile[k] = override[k]

    return {
        "profile": profile,
        "engine": {
            "persona_version": config.persona_version,
            "prompt_version": config.prompt_version,
            "policy_version": config.policy_version,
            "traits": list(config.traits),
            "canonical_instruction": config.canonical_instruction,
            "safety_instruction": config.safety_instruction,
            "selectable_modes": [m.value for m in config.selectable_modes],
            "style_guides": [{"style": g.style.value, "instruction": g.instruction} for g in config.style_guides],
        },
        "overridden": bool(override),
    }
