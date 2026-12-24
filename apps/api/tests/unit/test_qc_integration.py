"""Unit tests for Cloud API inference (Groq), QC-Chat knowledge retrieval, and PixVerse/mock image gen."""

from pathlib import Path
from uuid import uuid4
import pytest

from shanaya_api.core.settings import Settings
from shanaya_api.inference.image_gen import detect_image_intent, generate_chat_image, select_aspect_ratio
from shanaya_api.inference.openai_compatible import OpenAICompatibleAdapter
from shanaya_api.knowledge.qc_knowledge import retrieve_qc_context
from shanaya_api.knowledge.taxonomy import KnowledgeLanguage
from types import SimpleNamespace
from shanaya_api.persona.language import Language, Script, resolve_language


def _base_settings(**overrides):
    defaults = {
        "_env_file": None,
        "db_user": "app",
        "db_name": "shanaya",
        "db_password": "secret",
        "redis_password": "secret",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_cloud_api_settings_allows_groq_https_and_requires_key():
    with pytest.raises(ValueError, match="SHANAYA_LLM_API_KEY"):
        _base_settings(
            llm_provider="cloud_api",
            llm_enabled=True,
            llm_base_url="https://api.groq.com/openai/v1",
            llm_model="qwen/qwen3.8-27b",
        )

    s = _base_settings(
        llm_provider="cloud_api",
        llm_enabled=True,
        llm_base_url="https://api.groq.com/openai/v1",
        llm_model="qwen/qwen3.8-27b",
        llm_api_key="gsk_test_key",
        image_provider_mode="pixverse",
    )
    assert s.llm_provider == "cloud_api"
    assert s.llm_base_url == "https://api.groq.com/openai/v1"
    assert s.image_provider_mode == "pixverse"

    adapter = OpenAICompatibleAdapter(s)
    assert adapter.is_cloud is True
    assert adapter.profile is not None
    assert adapter.profile.model_key == "qwen/qwen3.8-27b"
    assert adapter.profile.native_metadata is False


def test_qc_knowledge_retrieval_returns_reference_and_scene():
    ctx = retrieve_qc_context("Tell me about consent and bodily autonomy in an intimate rooftop scene")
    assert "Reference Notes:" in ctx or "Scene Atmosphere:" in ctx


def test_detect_image_intent_english_and_hinglish():
    wants, prompt = detect_image_intent("Hey Shanaya, ek cute selfie pic bhejo na")
    assert wants is True
    assert "Indian woman" in prompt

    wants2, _ = detect_image_intent("How was your day today?")
    assert wants2 is False


def test_select_aspect_ratio_adapts_to_request():
    assert select_aspect_ratio("Send me a full pic in a black saree") == "9:16"
    assert select_aspect_ratio("Full body mirror selfie please") == "9:16"
    assert select_aspect_ratio("Send a wide landscape photo at the beach") == "16:9"
    assert select_aspect_ratio("Give me a square profile pic") == "1:1"
    assert select_aspect_ratio("Make it 4:5 portrait") == "4:5"
    assert select_aspect_ratio("Send me a cute selfie") == "3:4"


def test_resolve_expanded_languages():
    def msg(text):
        return (SimpleNamespace(role="user", content=text),)
    assert resolve_language(msg("मी ठीक आहे, तुम्ही कसे आहात?")).language == Language.MARATHI
    assert resolve_language(msg("ਮੈਂ ਠੀਕ ਹਾਂ, ਤੁਸੀਂ ਕਿਵੇਂ ਹੋ?")).language == Language.PUNJABI
    assert resolve_language(msg("Hola, ¿cómo estás esta noche?")).language == Language.SPANISH
    assert resolve_language(msg("Bonjour, comment ça va ce soir?")).language == Language.FRENCH
    for code in ("mr", "pa", "bn", "ta", "te", "ur", "es", "fr", "de", "pt", "ar"):
        assert KnowledgeLanguage(code).value == code


@pytest.mark.asyncio
async def test_generate_chat_image_mock_persists_file(tmp_path):
    s = _base_settings(
        image_provider_mode="mock",
        media_storage_dir=tmp_path,
    )
    conv_id = uuid4()
    result = await generate_chat_image("candid portrait in warm lighting", s, conv_id)
    assert result is not None
    assert result["model_used"] == "mock"
    assert result["url"].startswith(f"/api/v1/conversations/{conv_id}/generated-images/")
    saved = tmp_path / "generated" / str(conv_id) / result["filename"]
    assert saved.is_file()


def test_follow_up_image_intent_uses_previous_context():
    prev = "tumhe ek red dress me dekhna chahata hu standing in bedroom"
    wants, prompt = detect_image_intent("pic bhejo na", context_text=prev)
    assert wants is True
    assert "red dress" in prompt
    assert "standing in bedroom" in prompt
    assert select_aspect_ratio(f"{prev} pic bhejo na") == "9:16"


def test_canonical_shanaya_mehra_profile_in_prompt():
    from shanaya_api.generations.runner import _build_cloud_system_prompt
    prompt = _build_cloud_system_prompt("playful", "hinglish", False)
    for expected in (
        "Shanaya Mehra",
        "22",
        "12 January 2004",
        "Delhi",
        "luxury bikini and resort wear designer",
        "aquatic fashion",
        "herbal tea",
        "IST",
    ):
        assert expected in prompt


def test_hinglish_detection_and_cloud_prompt_language_lock():
    from types import SimpleNamespace
    from shanaya_api.generations.runner import _build_cloud_system_prompt
    from shanaya_api.persona.language import Language, Script, resolve_language

    pref = resolve_language([SimpleNamespace(role="user", content="kiss karna he tumhe")])
    assert pref.language == Language.HINDI
    assert pref.script == Script.LATIN

    prompt = _build_cloud_system_prompt(
        "romantic",
        "auto",
        False,
        detected_lang=pref.language.value,
        detected_script=pref.script.value,
    )
    assert "ACTIVE LANGUAGE LOCK" in prompt
    assert "Hinglish" in prompt

    en_pref = resolve_language([SimpleNamespace(role="user", content="what is the weather today")])
    assert en_pref.language == Language.ENGLISH


def test_qc_parity_visual_triggers_and_hinglish_quality():
    from shanaya_api.generations.runner import _build_cloud_system_prompt
    from shanaya_api.inference.image_gen import (
        _REFUSED_SCENE_RE,
        _is_explicit_photo_request,
        detect_image_intent,
    )

    assert detect_image_intent("can you share me your bikinipic ?")[0] is True
    assert detect_image_intent("red saree me ek look dikhao")[0] is True
    assert _is_explicit_photo_request("send bikini pic") is True
    assert bool(_REFUSED_SCENE_RE.search("I cannot generate explicit images")) is True

    prompt = _build_cloud_system_prompt("romantic", "hinglish", True)
    assert "HINGLISH QUALITY:" in prompt
    assert "paoge, karoge, rahe ho" in prompt
    assert "wait until later" in prompt


def test_real_hinglish_conversation_turns_stay_hinglish():
    from types import SimpleNamespace
    from shanaya_api.persona.language import Language, Script, resolve_language

    for text in (
        "aaj kesa mood he?",
        "kyu toofani kare aaj?",
        "jitna apko jana he waha tak",
    ):
        pref = resolve_language([SimpleNamespace(role="user", content=text)])
        assert pref.language == Language.HINDI, text
        assert pref.script == Script.LATIN, text

    convo = resolve_language([
        SimpleNamespace(role="user", content="aaj kesa mood he?"),
        SimpleNamespace(role="user", content="yes bilkul"),
    ])
    assert convo.language == Language.HINDI
    assert convo.script == Script.LATIN


def test_hinglish_drift_guard_helpers():
    from shanaya_api.generations.runner import _is_hinglish_active, _needs_hinglish_rewrite

    assert _is_hinglish_active("auto", "hi", "latin") is True
    assert _is_hinglish_active("hinglish", "und", "contextual") is True
    assert _is_hinglish_active("auto", "en", "latin") is False

    assert _needs_hinglish_rewrite("Mmm, trust me completely? I love that. I'll guide you every step of the way.") is True
    assert _needs_hinglish_rewrite("हाँ बिल्कुल, मैं तुम्हारे साथ हूँ।") is True
    assert _needs_hinglish_rewrite("Haan bilkul, aaj thoda playful mood mein hoon tumhare liye.") is False


def test_pixverse_prompt_normalization_and_moderation_detection():
    from shanaya_api.inference.image_gen import (
        _INTIMATE_OR_SWIMWEAR_RE,
        _MODERATION_ERR_RE,
        _normalize_prompt_for_pixverse,
    )

    normalized = _normalize_prompt_for_pixverse("send nude photo in lingerie showing cleavage")
    assert "nude" not in normalized.lower()
    assert "lingerie" not in normalized.lower()
    assert "cleavage" not in normalized.lower()
    assert "resort-wear" in normalized.lower()

    assert bool(_INTIMATE_OR_SWIMWEAR_RE.search("can you share me your bikinipic ?")) is False
    assert bool(_INTIMATE_OR_SWIMWEAR_RE.search("red bikini poolside selfie")) is True
    assert bool(_MODERATION_ERR_RE.search("PixVerse error: content policy violation")) is True


def test_stage_aware_qc_knowledge_and_human_realism_prompt():
    from shanaya_api.generations.runner import _build_cloud_system_prompt
    from shanaya_api.knowledge.qc_knowledge import retrieve_qc_context

    warm_ctx = retrieve_qc_context("aaj kesa mood he?", mode_label="romantic")
    assert "Natural Dialogue Style Examples:" in warm_ctx
    assert "spicy_hinglish_slang_body" not in warm_ctx

    prompt = _build_cloud_system_prompt("romantic", "hinglish", False)
    assert "CONVERSATION FLOW & HUMAN REALISM:" in prompt
    assert "Proactive Romantic Spark:" in prompt
    assert "Zero AI Tells & Varied Openers:" in prompt


@pytest.mark.asyncio
async def test_worker_step_isolation_does_not_abort_subsequent_jobs():
    from shanaya_api.workers import _run_job_step

    ran = []

    async def failing_step():
        raise RuntimeError("SMTPConnectError: 127.0.0.1:587")

    async def discover_step():
        ran.append("discover")

    await _run_job_step("deliver", failing_step(), raise_on_error=False)
    await _run_job_step("maybe_run_daily_discover_job", discover_step(), raise_on_error=False)
    assert ran == ["discover"]


@pytest.mark.asyncio
async def test_discover_daily_scene_variety_and_fallback():
    from shanaya_api.discover_daily import _FALLBACK_SCENES, _plan_daily_scene

    assert len(_FALLBACK_SCENES) >= 15
    assert len({s["title"] for s in _FALLBACK_SCENES}) == len(_FALLBACK_SCENES)
    assert len({s["outfit"] for s in _FALLBACK_SCENES}) == len(_FALLBACK_SCENES)
    assert len({s["location"] for s in _FALLBACK_SCENES}) == len(_FALLBACK_SCENES)

    s = _base_settings(llm_enabled=False, llm_api_key=None)
    picked = await _plan_daily_scene(s, [scene["title"] for scene in _FALLBACK_SCENES[:-1]])
    assert picked["title"] == _FALLBACK_SCENES[-1]["title"]


def test_seo_defaults_within_google_character_limits():
    from shanaya_api.seo_defaults import DEFAULT_SEO_CONFIGS

    for route_key, cfg in DEFAULT_SEO_CONFIGS.items():
        title = cfg["meta_title"]
        desc = cfg["meta_description"]
        assert len(title) <= 60, f"{route_key} title too long: {len(title)}"
        assert 120 <= len(desc) <= 155, f"{route_key} desc out of 120-155 range: {len(desc)}"
        combined = f"{title} {desc} {' '.join(cfg.get('keywords', []))}".lower()
        assert "indiranagar" not in combined
        assert "bengaluru" not in combined


def test_moments_daily_slot_calculation_ist():
    from datetime import datetime, timezone
    from shanaya_api.discover_daily import IST
    from shanaya_api.moments_daily import compute_next_moment_slot_ist

    # 08:30 AM IST -> same day 09:00 AM IST
    before_nine = datetime(2026, 12, 18, 8, 30, tzinfo=IST).astimezone(timezone.utc)
    slot1 = compute_next_moment_slot_ist("09:00", ref_utc=before_nine)
    assert slot1.astimezone(IST).strftime("%Y-%m-%d %H:%M") == "2026-12-18 09:00"

    # 09:15 AM IST -> next day 09:00 AM IST
    after_nine = datetime(2026, 12, 18, 9, 15, tzinfo=IST).astimezone(timezone.utc)
    slot2 = compute_next_moment_slot_ist("09:00", ref_utc=after_nine)
    assert slot2.astimezone(IST).strftime("%Y-%m-%d %H:%M") == "2026-12-19 09:00"


@pytest.mark.asyncio
async def test_moments_daily_uniqueness_and_discover_separation():
    from shanaya_api.discover_daily import _FALLBACK_SCENES
    from shanaya_api.moments_daily import _FALLBACK_MOMENT_CONCEPTS, _plan_unique_moment_concept

    discover_titles = {s["title"].lower() for s in _FALLBACK_SCENES}
    moment_titles = {m["title"].lower() for m in _FALLBACK_MOMENT_CONCEPTS}
    assert discover_titles.isdisjoint(moment_titles)
    assert len({m["outfit"] for m in _FALLBACK_MOMENT_CONCEPTS}) == len(_FALLBACK_MOMENT_CONCEPTS)
    assert len({m["location"] for m in _FALLBACK_MOMENT_CONCEPTS}) == len(_FALLBACK_MOMENT_CONCEPTS)

    s = _base_settings(llm_enabled=False, llm_api_key=None)
    used = {m["title"].lower() for m in _FALLBACK_MOMENT_CONCEPTS[:-1]}
    picked = await _plan_unique_moment_concept(None, s, used_titles=used, used_summaries=[], tier_hint="Premium")
    assert picked["title"] == _FALLBACK_MOMENT_CONCEPTS[-1]["title"]
    assert picked["required_plan"] == "Premium"


def test_chat_welcome_hourly_alternation_and_pool_size():
    from datetime import datetime, timezone
    from shanaya_api.chat_welcome import (
        ENGLISH_WELCOME_MESSAGES,
        HINGLISH_WELCOME_MESSAGES,
        get_hourly_welcome_prompt,
    )

    assert len(ENGLISH_WELCOME_MESSAGES) >= 24
    assert len(HINGLISH_WELCOME_MESSAGES) >= 24
    assert len(set(ENGLISH_WELCOME_MESSAGES)) == len(ENGLISH_WELCOME_MESSAGES)
    assert len(set(HINGLISH_WELCOME_MESSAGES)) == len(HINGLISH_WELCOME_MESSAGES)

    # Even UTC hour -> English, next odd UTC hour -> Hinglish, next even -> different English
    h0 = datetime(2026, 12, 19, 0, 15, tzinfo=timezone.utc)
    h1 = datetime(2026, 12, 19, 1, 15, tzinfo=timezone.utc)
    h2 = datetime(2026, 12, 19, 2, 15, tzinfo=timezone.utc)

    p0 = get_hourly_welcome_prompt(h0)
    p1 = get_hourly_welcome_prompt(h1)
    p2 = get_hourly_welcome_prompt(h2)

    assert p0["language"] == "english"
    assert p1["language"] == "hinglish"
    assert p2["language"] == "english"
    assert p0["message"] != p2["message"]
    assert p0["ttl_seconds"] == 45 * 60


def test_upload_magic_byte_validation_blocks_disguised_xss():
    from shanaya_api.discover_feed import validate_media_magic_bytes

    assert validate_media_magic_bytes(".jpg", b"\xff\xd8\xff\xe0test") is True
    assert validate_media_magic_bytes(".png", b"\x89PNG\r\n\x1a\ntest") is True
    assert validate_media_magic_bytes(".webp", b"RIFF\x00\x00\x00\x00WEBPVP8 ") is True
    assert validate_media_magic_bytes(".mp4", b"\x00\x00\x00\x20ftypisom") is True

    # Disguised XSS / SVG / HTML payloads renamed to .jpg or .png must fail
    assert validate_media_magic_bytes(".jpg", b"<svg onload=alert(1)>") is False
    assert validate_media_magic_bytes(".png", b"<html><script>alert(1)</script></html>") is False
    assert validate_media_magic_bytes(".mp4", b"#!/bin/sh\nrm -rf /") is False


@pytest.mark.asyncio
async def test_admin_mfa_challenge_revokes_after_five_failures():
    from types import SimpleNamespace
    from uuid import uuid4
    from shanaya_api.api.v1.admin.auth import _load_challenge, _record_challenge_failure, _store_challenge
    from shanaya_api.db.models import utcnow

    req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(resources=SimpleNamespace(redis=None))))
    now = utcnow()
    token = "tok-" + uuid4().hex
    admin_id = uuid4()
    await _store_challenge(req, token, admin_id, now)
    assert await _load_challenge(req, token, now) == admin_id

    for _ in range(4):
        await _record_challenge_failure(req, token)
        assert await _load_challenge(req, token, now) == admin_id

    # 5th failure must revoke the challenge
    attempts = await _record_challenge_failure(req, token)
    assert attempts >= 5
    assert await _load_challenge(req, token, now) is None


def test_anti_abuse_canonical_email_disposable_and_signal_hashing():
    from shanaya_api.auth.anti_abuse import (
        canonicalize_email,
        hash_client_signal,
        is_disposable_email,
    )

    assert canonicalize_email("User.Name+promo1@gmail.com") == "username@gmail.com"
    assert canonicalize_email("user.name+test@googlemail.com") == "username@gmail.com"
    assert canonicalize_email("User.Name+tag@outlook.com") == "user.name@outlook.com"
    assert canonicalize_email("alice@customdomain.in") == "alice@customdomain.in"

    assert is_disposable_email("farmer@mailinator.com") is True
    assert is_disposable_email("real.user@gmail.com") is False
    assert is_disposable_email("user@custom-temp.xyz", extra_domains_csv="custom-temp.xyz") is True

    from types import SimpleNamespace
    dummy_settings = SimpleNamespace(outbox_key=None, session_secret=None)
    h1 = hash_client_signal("192.168.1.10", dummy_settings)
    h2 = hash_client_signal("192.168.1.10", dummy_settings)
    h3 = hash_client_signal("192.168.1.11", dummy_settings)
    assert h1 is not None
    assert h1 == h2
    assert h1 != h3
    assert hash_client_signal(None, dummy_settings) is None
    assert hash_client_signal("   ", dummy_settings) is None


def test_admin_feature_flags_merge_defaults_and_overrides():
    from shanaya_api.api.v1.admin.settings import _merge_feature_flags

    merged = _merge_feature_flags({
        "referrals": {"enabled": True, "audience": "paid_members"},
        "voice_notes": {"enabled": True, "audience": "invalid_audience"},
    })
    assert merged["referrals"]["enabled"] is True
    assert merged["referrals"]["audience"] == "paid_members"
    assert merged["voice_notes"]["enabled"] is True
    assert merged["voice_notes"]["audience"] == "admin_only"
    assert merged["daily_streaks"]["enabled"] is False


def test_growth_mask_name_tiers_and_ist_windows():
    from shanaya_api.growth.service import (
        get_ambassador_tier,
        get_ist_window,
        mask_display_name,
    )

    assert mask_display_name("Niraj Sharma") == "Niraj S."
    assert mask_display_name("Aarav") == "Aarav"
    assert mask_display_name("") == "Friend"

    assert get_ambassador_tier(0)["code"] == "explorer"
    assert get_ambassador_tier(1)["code"] == "inner_circle"
    assert get_ambassador_tier(5)["code"] == "confidant"
    assert get_ambassador_tier(15)["code"] == "muse"

    w_start, w_end, w_label = get_ist_window("week")
    m_start, m_end, _ = get_ist_window("month")
    assert w_end > w_start
    assert m_end > m_start
    assert w_label == "This Week"


def test_llm_account_pool_default_sequence_and_cooldown_ordering():
    from types import SimpleNamespace
    from shanaya_api.inference.key_pool import (
        ResolvedLLMAccount,
        clear_account_cooldown,
        get_ordered_llm_candidates,
        mark_account_cooldown,
        set_cached_llm_accounts,
    )

    dummy_settings = SimpleNamespace(
        llm_api_key=None,
        llm_base_url="https://api.groq.com/openai/v1",
        llm_model="qwen/qwen3.8-27b",
        llm_routing_mode="strict_sequence",
    )
    set_cached_llm_accounts([
        ResolvedLLMAccount("a3", "Backup 2", "b2@test.com", "Groq", "https://api.groq.com/openai/v1", "m", "k3", 2, False, True),
        ResolvedLLMAccount("a1", "Default Acc", "d@test.com", "Groq", "https://api.groq.com/openai/v1", "m", "k1", 3, True, True),
        ResolvedLLMAccount("a2", "Backup 1", "b1@test.com", "Groq", "https://api.groq.com/openai/v1", "m", "k2", 1, False, True),
        ResolvedLLMAccount("a4", "Disabled Acc", "x@test.com", "Groq", "https://api.groq.com/openai/v1", "m", "k4", 1, False, False),
    ])
    clear_account_cooldown("a1")
    clear_account_cooldown("a2")
    clear_account_cooldown("a3")

    ordered = get_ordered_llm_candidates(dummy_settings)
    assert [a.id for a in ordered] == ["a1", "a2", "a3"]

    mark_account_cooldown("a1", "http_429", 60)
    ordered_after_429 = get_ordered_llm_candidates(dummy_settings)
    assert [a.id for a in ordered_after_429] == ["a2", "a3", "a1"]

    # Also verify smart_round_robin rotates healthy keys while keeping cooled keys last
    dummy_settings.llm_routing_mode = "smart_round_robin"
    rr_first = get_ordered_llm_candidates(dummy_settings)
    rr_second = get_ordered_llm_candidates(dummy_settings)
    assert rr_first[-1].id == "a1"
    assert rr_second[-1].id == "a1"
    assert rr_first[0].id != rr_second[0].id

    clear_account_cooldown("a1")
    set_cached_llm_accounts([])


def test_image_master_prompts_compile_and_runner_figure():
    from shanaya_api.generations.runner import _build_cloud_system_prompt
    from shanaya_api.inference.image_prompts import compile_pixverse_prompt

    chat_prompt = compile_pixverse_prompt("chat", "crimson saree on veranda", has_reference_image=True, aspect_ratio="3:4")
    discover_prompt = compile_pixverse_prompt("discover", "olive linen under pergola", has_reference_image=True, aspect_ratio="9:16")
    moments_prompt = compile_pixverse_prompt("moments", "ivory kurta in courtyard", has_reference_image=True, aspect_ratio="3:4")

    for p in (chat_prompt, discover_prompt, moments_prompt):
        assert "36-26-36" in p
        assert "dry matte" in p.lower()
        assert "discard and replace the expression, smile, head tilt, gaze, body posture" in p
        assert "Anatomically accurate hands" in p

    assert "9:16 vertical portrait" in discover_prompt
    assert "3:4 vertical portrait" in moments_prompt

    sys_prompt = _build_cloud_system_prompt("romantic", "hinglish", False)
    assert "36-26-36" in sys_prompt
