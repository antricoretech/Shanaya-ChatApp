"""Admin-configurable Master Persona Visual JSON, channel master prompts, and PixVerse prompt compiler."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.db.models import AppRuntimeSetting, utcnow

IMAGE_PROMPTS_SETTING_KEY = "image_master_prompts"

DEFAULT_PERSONA_VISUAL_JSON: dict[str, Any] = {
    "identity": "Adult Indian woman, soft oval face with gently defined jawline, warm medium complexion with subtle golden undertones",
    "eyes_and_brows": "Dark brown almond-shaped expressive eyes, naturally full softly arched dark eyebrows",
    "lips": "Naturally full lips with matte rosy-nude lip color",
    "skin_texture": "Dry matte natural skin with visible fine pores and subtle tonal variation",
    "hair": "Very dark brown almost black, long thick voluminous loose wavy hair",
    "body_type": "Classic 36-26-36 hourglass figure with a full bust, sculpted narrow waist, and curvy hips",
    "signature_jewelry": "Delicate gold jhumkas or small gold hoop earrings, thin minimal gold pendant chain",
    "anatomy_guardrails": "Anatomically accurate hands and five fingers, natural human proportions, unposed natural realism",
    "avoid": "copying reference expression, copying reference pose, copying reference posture, identical head tilt, copying reference background, specular highlights, shiny cheeks, shiny nose, shiny forehead, oily skin, dewy skin, glowing face, bright face lighting, studio lighting, beauty retouching, airbrushed skin, plastic skin, deformed hands, extra fingers, cartoon, CGI, watermark, text",
}

DEFAULT_IMAGE_MASTER_PROMPTS: dict[str, Any] = {
    "reference_lock_prefix": (
        "Use ONLY the facial bone structure, eyes, skin tone, and hair identity of the woman in the reference photo. "
        "Completely discard and replace the expression, smile, head tilt, gaze, body posture, pose, background, location, props, and clothing from the reference photo; "
        "generate the exact new expression, posture, pose, and scene described here:"
    ),
    "persona_visual_json": deepcopy(DEFAULT_PERSONA_VISUAL_JSON),
    "chat_master_prompt": (
        "Unedited candid 35mm film 3:4 vertical portrait, medium three-quarter framing from head to hips, "
        "50mm f/2.0 shallow depth of field with soft natural bokeh, soft indirect warm bounced ambient light evenly lighting her face with gentle natural shadows, "
        "completely dry matte skin finish, subtle film grain."
    ),
    "discover_master_prompt": (
        "Unedited candid 35mm film 9:16 vertical lifestyle portrait, medium three-quarter framing from head to hips, "
        "overhead foliage or architectural archway framing the upper edge with no bright blown-out sky behind her head, "
        "50mm f/2.0 shallow depth of field, soft warm bounced natural daylight evenly lighting her face with gentle shadows, "
        "completely dry matte skin finish, subtle film grain."
    ),
    "moments_master_prompt": (
        "Unedited candid 35mm film 3:4 vertical editorial lookbook portrait, three-quarter framing, "
        "50mm f/2.0 shallow depth of field, natural bounced daylight or warm indirect evening architectural light with gentle facial shadows, "
        "completely dry matte skin finish, subtle film grain."
    ),
    "quality_guardrails": (
        "Anatomically accurate hands and five fingers, natural human proportions, authentic fabric folds, zero artificial beauty filters."
    ),
}

_CACHED_PROMPTS: dict[str, Any] = deepcopy(DEFAULT_IMAGE_MASTER_PROMPTS)


def _merge_prompts(stored: dict[str, Any] | None) -> dict[str, Any]:
    merged = deepcopy(DEFAULT_IMAGE_MASTER_PROMPTS)
    if not isinstance(stored, dict):
        return merged
    for key in (
        "reference_lock_prefix",
        "chat_master_prompt",
        "discover_master_prompt",
        "moments_master_prompt",
        "quality_guardrails",
    ):
        val = stored.get(key)
        if isinstance(val, str) and val.strip():
            merged[key] = val.strip()
    pj = stored.get("persona_visual_json")
    if isinstance(pj, dict):
        base_pj = deepcopy(DEFAULT_PERSONA_VISUAL_JSON)
        for pk, pv in pj.items():
            if isinstance(pk, str) and isinstance(pv, str) and pv.strip():
                base_pj[pk] = pv.strip()
        merged["persona_visual_json"] = base_pj
    return merged


def get_cached_image_prompts() -> dict[str, Any]:
    return _CACHED_PROMPTS


def set_cached_image_prompts(cfg: dict[str, Any]) -> None:
    global _CACHED_PROMPTS
    _CACHED_PROMPTS = _merge_prompts(cfg)


async def load_image_prompts_from_db(db: AsyncSession) -> dict[str, Any]:
    row = await db.get(AppRuntimeSetting, IMAGE_PROMPTS_SETTING_KEY)
    stored = row.value_json if row and isinstance(row.value_json, dict) else None
    merged = _merge_prompts(stored)
    set_cached_image_prompts(merged)
    return merged


async def save_image_prompts_to_db(db: AsyncSession, updates: dict[str, Any], admin_id: Any) -> dict[str, Any]:
    merged = _merge_prompts(updates)
    row = await db.get(AppRuntimeSetting, IMAGE_PROMPTS_SETTING_KEY)
    if row is None:
        row = AppRuntimeSetting(key=IMAGE_PROMPTS_SETTING_KEY, category="image", is_secret=False)
        db.add(row)
    row.value_json = merged
    row.updated_at = utcnow()
    row.updated_by_admin_id = admin_id
    await db.flush()
    set_cached_image_prompts(merged)
    return merged


def compile_persona_anchor(persona_json: dict[str, Any] | None = None) -> str:
    pj = persona_json if isinstance(persona_json, dict) else _CACHED_PROMPTS["persona_visual_json"]
    parts = [
        pj.get("identity", ""),
        pj.get("skin_texture", ""),
        pj.get("eyes_and_brows", ""),
        pj.get("lips", ""),
        pj.get("hair", ""),
        pj.get("body_type", ""),
        pj.get("signature_jewelry", ""),
    ]
    return ", ".join(p.strip().rstrip(".") for p in parts if isinstance(p, str) and p.strip())


def compile_pixverse_prompt(
    channel: Literal["chat", "discover", "moments"],
    scene_description: str,
    *,
    has_reference_image: bool = True,
    aspect_ratio: str | None = None,
    override_config: dict[str, Any] | None = None,
) -> str:
    """Compile Reference-Lock Prefix + Persona Visual JSON + Channel Master + Scene + Guardrails."""
    cfg = _merge_prompts(override_config) if override_config is not None else _CACHED_PROMPTS
    anchor = compile_persona_anchor(cfg.get("persona_visual_json"))
    channel_key = {
        "chat": "chat_master_prompt",
        "discover": "discover_master_prompt",
        "moments": "moments_master_prompt",
    }[channel]
    channel_master = str(cfg.get(channel_key) or "").strip()
    guardrails = str(cfg.get("quality_guardrails") or "").strip()
    scene = (scene_description or "").strip()

    ratio_note = f"{aspect_ratio} vertical portrait." if aspect_ratio in ("3:4", "9:16") else ""
    body_segments = [s for s in (anchor, channel_master, scene, guardrails, ratio_note) if s]
    compiled_body = " ".join(
        seg if seg.endswith((".", "!", "?")) else f"{seg}."
        for seg in body_segments
    )

    if has_reference_image:
        prefix = str(cfg.get("reference_lock_prefix") or "").strip()
        return f"{prefix} {compiled_body}".strip()
    return compiled_body
