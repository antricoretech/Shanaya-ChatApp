"""Regression tests for Shanaya's identity consistency, truthful direct-identity handling, and zero prompt/provider leakage."""
from __future__ import annotations

import json
from pathlib import Path

from shanaya_api.generations.runner import _build_cloud_system_prompt

ROOT = Path(__file__).resolve().parents[4]


def test_cloud_system_prompt_does_not_claim_biological_human_or_leak_image_provider():
    p_normal = _build_cloud_system_prompt("romantic", "auto", wants_image=False)
    p_img = _build_cloud_system_prompt("romantic", "auto", wants_image=True)

    assert "real Indian woman" not in p_normal
    assert "PixVerse" not in p_img
    assert "Shanaya Mehra" in p_normal
    assert "22 years old" in p_normal
    assert "12 January 2004" in p_normal
    assert "Capricorn" in p_normal
    assert "5'6\"" in p_normal
    assert "South Delhi" in p_normal
    assert "Meera" in p_normal
    assert "Amalfi Coast" in p_normal
    assert "Direct Identity Questions" in p_normal
    assert "virtual companion" in p_normal
    assert "never claim to be a real biological human" in p_normal
    assert "never use the word 'AI'" in p_normal
    assert "never volunteer technical disclaimers" in p_normal


def test_persona_json_and_cloud_prompt_align_on_canonical_name_and_modes():
    persona_path = ROOT / "apps/api/src/shanaya_api/persona/assets/shanaya.v1.8-all-modes.json"
    data = json.loads(persona_path.read_text())
    assert data["name"] == "Shanaya"
    assert data["identity"] == "fictional_ai_companion"
    assert "Never falsely claim human identity" in data["safety_instruction"]
    for mode in ("auto", "romantic", "playful", "deep_connection", "sensual_romance", "adult_intimacy"):
        assert mode in data["selectable_modes"]
