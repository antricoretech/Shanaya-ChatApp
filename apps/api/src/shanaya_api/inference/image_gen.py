"""In-chat photo intent detection and async image generation (PixVerse / REST / Mock)."""

import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx

logger = logging.getLogger("shanaya_api.image_gen")

_PHOTO_PATTERNS = (
    re.compile(r"(?:\b|bikini|bikni|swimsuit|lingerie|linglires|hot|cute|sexy|mirror)(pic|pics|pik|phto|photo|photos|foto|fotu|selfie|selfies|selfi|image|images|snap|snaps)\b", re.I),
    re.compile(r"\b(tasveer|photu|fotu|foto|camera)\b|\bclick\s+(?:a|one)\b", re.I),
    re.compile(r"\b(send|show)\s+(me\s+)?(a\s+|some\s+|your\s+)?(pic|pics|pik|phto|photo|photos|foto|fotu|selfie|selfies|selfi|image|images|snap|snaps|look|nude|nudes)\b", re.I),
    re.compile(r"\b(pic|pics|pik|phto|photo|photos|foto|fotu|selfie|selfies|selfi|tasveer|photu)\s+(bhejo|bhejdo|bhej\s*do|bhej|dikhao|dikha\s*do|dikha)\b", re.I),
    re.compile(r"\b(bhejo|bhejdo|bhej\s*do|dikhao|dikha\s*do)\s+(?:na\s+)?(?:ek\s+)?(?:apni\s+|apna\s+|koi\s+)?(pic|pics|pik|phto|photo|photos|foto|fotu|selfie|selfies|selfi|tasveer|photu)\b", re.I),
    re.compile(r"\b(show|let)\s+me\s+(?:how\s+you\s+look|you\s+(?:in|wearing)|yourself)\b|\bwant\s+to\s+see\s+you\s+in\b", re.I),
    re.compile(r"\b(?:pose|look)\s+(?:karke\s+)?(?:dikhao|dikha\s*do|bhejo)\b|\bdekhna\s+cha(?:hta|hti|hata)\b", re.I),
    re.compile(r"\b(?:bikini|bikni|lingerie|linglires|bra|bralette|panty|panties|saree|dress)\b.*\b(bhejo|bhejdo|bhej|dikhao|dikha|send|dekhna)\b|\b(bhejo|bhejdo|bhej|dikhao|dikha|send)\b.*\b(?:bikini|bikni|lingerie|linglires|bra|bralette|panty|panties)\b", re.I),
)

_PHOTO_FOLLOWUP_RE = re.compile(
    r"^\s*(?:ha+n?\s+)?(?:bhejo(?:\s+na)?|bhej\s*do|send\s+(?:it|again|one\s+more)|try\s+again|dobara\s+bhejo|ek\s+aur|one\s+more|another\s+one|same\s+in\s+\w+)\b",
    re.I,
)

_DIRECT_VISUAL_CUE_RE = re.compile(
    r"\b(pic|pics|photo|photos|selfie|selfies|image|snap|bhejo|bhej|dikhao|dikha|send|show|dekhna|dekhni)\b|want\s+to\s+see",
    re.I,
)
_UNAMBIGUOUS_NUDE_REQUEST_RE = re.compile(
    r"\b(nude|nudes|naked|topless)\b|without\s+cloth(?:es)?|bina\s+kapd[oe]",
    re.I,
)
_EXPLICIT_BODY_RE = re.compile(
    r"\b(boobs|tits|breasts|nipples|pussy|chut|choot|gand|gaand|ass|butt|cleavage|lingerie|bikini|bikni|bra|panty|panties|undress)\b",
    re.I,
)
_REFUSED_SCENE_RE = re.compile(
    r"\b(refus|explicit|inappropriate|cannot|can'?t|unable|sorry|nsfw|policy)\b",
    re.I,
)


def _is_explicit_photo_request(text: str) -> bool:
    return bool(
        _UNAMBIGUOUS_NUDE_REQUEST_RE.search(text)
        or (_DIRECT_VISUAL_CUE_RE.search(text) and _EXPLICIT_BODY_RE.search(text))
    )

_PIXVERSE_FALLBACK_MODELS = (
    "seedream-4.0",
    "qwen-image",
    "gemini-3.1-flash-lite",
)
_PIXVERSE_GLAMOUR_MODELS = ("seedream-4.0", "qwen-image")


class _PixverseConcurrencyGate:
    """Priority-aware concurrency gate for PixVerse CLI requests.

    - Interactive `chat` (priority 0) > `admin` (priority 1) > background `discover`/`moments` crons (priority 2).
    - Reserves at least 1 slot for interactive `chat` whenever `max_slots >= 2`.
    - Enforces 1 active PixVerse request per `user_id` to prevent slot monopolization.
    - Applies bounded queue wait timeouts so requests fail fast instead of hanging.
    """

    def __init__(self, max_slots: int = 4) -> None:
        self.max_slots = max(1, max_slots)
        self._cond = asyncio.Condition()
        self._in_flight_chat = 0
        self._in_flight_other = 0
        self._waiting: list[tuple[int, int]] = []  # (priority, seq)
        self._seq = 0
        self._active_users: set[str] = set()

    @property
    def in_flight_total(self) -> int:
        return self._in_flight_chat + self._in_flight_other

    def snapshot(self) -> dict[str, Any]:
        return {
            "max_slots": self.max_slots,
            "in_flight_total": self.in_flight_total,
            "in_flight_chat": self._in_flight_chat,
            "in_flight_cron": self._in_flight_other,
            "waiting_chat": sum(1 for p, _ in self._waiting if p == 0),
            "waiting_cron": sum(1 for p, _ in self._waiting if p >= 1),
            "active_users_count": len(self._active_users),
        }

    def _can_acquire(self, priority: int, my_token: tuple[int, int]) -> bool:
        if self.in_flight_total >= self.max_slots:
            return False
        # Reserve 1 slot for live user chat when max_slots >= 2
        if priority >= 2 and self.max_slots >= 2 and self.in_flight_total >= self.max_slots - 1:
            return False
        # Respect priority ordering among waiters
        for p, s in self._waiting:
            if (p, s) < my_token:
                # Only allow lower-priority waiter if higher-priority waiter is blocked by cron reserve (impossible since chat has p=0)
                return False
        return True

    @asynccontextmanager
    async def acquire(
        self,
        *,
        channel: str,
        user_id: UUID | None = None,
        timeout_sec: float = 45.0,
    ):
        priority = 0 if channel == "chat" else (1 if channel == "admin" else 2)
        user_key = str(user_id) if user_id is not None else None
        t0 = time.monotonic()

        async with self._cond:
            if user_key and user_key in self._active_users:
                raise RuntimeError("rate_limited: You already have a photo request in progress. Please wait a moment.")
            self._seq += 1
            token = (priority, self._seq)
            self._waiting.append(token)
            if user_key:
                self._active_users.add(user_key)
            try:
                deadline = t0 + timeout_sec
                while not self._can_acquire(priority, token):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("queue_timeout: PixVerse queue is busy right now. Please try again in a moment.")
                    try:
                        await asyncio.wait_for(self._cond.wait(), timeout=remaining)
                    except TimeoutError:
                        raise TimeoutError("queue_timeout: PixVerse queue is busy right now. Please try again in a moment.")
                self._waiting.remove(token)
                if priority == 0:
                    self._in_flight_chat += 1
                else:
                    self._in_flight_other += 1
            except BaseException:
                if token in self._waiting:
                    self._waiting.remove(token)
                if user_key and user_key in self._active_users:
                    self._active_users.discard(user_key)
                self._cond.notify_all()
                raise

        wait_ms = int((time.monotonic() - t0) * 1000)
        try:
            yield wait_ms
        finally:
            async with self._cond:
                if priority == 0:
                    self._in_flight_chat = max(0, self._in_flight_chat - 1)
                else:
                    self._in_flight_other = max(0, self._in_flight_other - 1)
                if user_key:
                    self._active_users.discard(user_key)
                self._cond.notify_all()


_PIXVERSE_GATE = _PixverseConcurrencyGate(max_slots=4)


def get_pixverse_queue_snapshot() -> dict[str, Any]:
    return _PIXVERSE_GATE.snapshot()


async def _record_image_event(
    resources: Any,
    *,
    user_id: UUID | None,
    conversation_id: UUID | None,
    source: str,
    provider: str,
    model_requested: str,
    model_used: str | None,
    aspect_ratio: str,
    relax_mode: bool,
    status: str,
    credits_charged: int = 0,
    latency_ms: int | None = None,
    queue_wait_ms: int = 0,
    error_message: str | None = None,
) -> None:
    if resources is None:
        return
    try:
        from shanaya_api.db.models import ImageGenerationEvent

        async with resources.sessions() as db, db.begin():
            db.add(
                ImageGenerationEvent(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    source=source[:24],
                    provider=provider[:32],
                    model_requested=model_requested[:64],
                    model_used=model_used[:64] if model_used else None,
                    aspect_ratio=aspect_ratio[:16],
                    relax_mode=relax_mode,
                    status=status[:32],
                    credits_charged=max(0, int(credits_charged)),
                    latency_ms=latency_ms,
                    queue_wait_ms=max(0, int(queue_wait_ms)),
                    error_message=error_message[:400] if error_message else None,
                )
            )
    except Exception as err:
        logger.debug("image_event_persist_skipped", extra={"error": str(err)})
_INTIMATE_OR_SWIMWEAR_RE = re.compile(
    r"\b(bikini|bikni|swimsuit|swimwear|lingerie|bra|panty|panties|nude|nudes|naked|topless|"
    r"boobs|tits|breasts|cleavage|pussy|chut|choot|gand|gaand|ass|butt|undress|boudoir)\b|"
    r"without\s+cloth(?:es)?|bina\s+kapd[oe]",
    re.I,
)
_MODERATION_ERR_RE = re.compile(
    r"\b(policy|nsfw|sensitive|safety|moderated|prohibited|inappropriate|blocked|violation|content\s+filter)\b",
    re.I,
)

_SAFE_REWRITE_REPLACEMENTS = (
    (re.compile(r"\b(nude|nudes|naked|topless|undress)\b|without\s+cloth(?:es)?|bina\s+kapd[oe]", re.I), "elegant silk resort-wear and delicate gold jewelry"),
    (re.compile(r"\b(boobs|tits|breasts|nipples|cleavage)\b", re.I), "stylish off-shoulder resort silhouette"),
    (re.compile(r"\b(pussy|chut|choot|gand|gaand|ass|butt)\b", re.I), "glamorous full-figure poolside pose"),
    (re.compile(r"\b(bra|bralette|panty|panties|undies|lingerie|linglires)\b", re.I), "luxury satin evening loungewear"),
    (re.compile(r"\bbikni\b", re.I), "designer resort bikini"),
)


def _normalize_prompt_for_pixverse(prompt: str) -> str:
    """Reframe explicit/slang terms into PixVerse-safe editorial glamour phrasing."""
    normalized = prompt or ""
    for pattern, replacement in _SAFE_REWRITE_REPLACEMENTS:
        normalized = pattern.sub(replacement, normalized)
    return re.sub(r"\s{2,}", " ", normalized).strip()

_SHANAYA_VISUAL_DNA = (
    "22-year-old Indian woman, warm expressive dark eyes, long wavy dark hair, "
    "delicate gold jhumkas, soft warm ambient lighting, photorealistic candid portrait"
)


_EXPLICIT_RATIO_RE = re.compile(r"\b(16:9|9:16|3:4|4:3|1:1|4:5|5:4|3:2|2:3|21:9)\b")
_FULL_BODY_RE = re.compile(
    r"\b(full\s*(?:pic|photo|body|length|shot|view|image)|head\s*to\s*toe|poor[ai]\s*(?:pic|photo|look)|"
    r"standing|mirror\s*selfie|outfit\s*check|wallpaper|vertical|tall|story)\b",
    re.I,
)
_LANDSCAPE_RE = re.compile(
    r"\b(landscape|wide\s*(?:shot|angle|view)?|widescreen|horizontal|panoram(?:a|ic)|desktop|banner|cinematic\s*wide)\b",
    re.I,
)
_SQUARE_RE = re.compile(r"\b(square|avatar|dp|profile\s*pic(?:ture)?)\b", re.I)


def select_aspect_ratio(user_message: str) -> str:
    """Choose the best-fitting PixVerse aspect ratio based on the user's request."""
    text = (user_message or "").strip()
    explicit = _EXPLICIT_RATIO_RE.search(text)
    if explicit:
        return explicit.group(1)
    if _FULL_BODY_RE.search(text):
        return "9:16"
    if _LANDSCAPE_RE.search(text):
        return "16:9"
    if _SQUARE_RE.search(text):
        return "1:1"
    return "3:4"


def detect_image_intent(user_message: str, context_text: str | None = None) -> tuple[bool, str]:
    """Detect whether the user message is requesting a photo/selfie and compile a prompt.

    When the current message is a brief follow-up (e.g. "pic bhejo na"), `context_text`
    (such as the preceding user turn) supplies the outfit/setting details.
    """
    text = (user_message or "").strip()
    if not text:
        return False, ""
    matched_direct = any(pattern.search(text) for pattern in _PHOTO_PATTERNS)
    matched_followup = bool(
        not matched_direct
        and context_text
        and _PHOTO_FOLLOWUP_RE.search(text)
        and any(pattern.search(context_text) for pattern in _PHOTO_PATTERNS)
    )
    if not matched_direct and not matched_followup:
        return False, ""
    if context_text and len(text.split()) <= 8:
        scene = f"{context_text.strip()[:140]}, {text[:60]}"
    else:
        scene = text[:180]
    compiled = f"{_SHANAYA_VISUAL_DNA}, {scene}"
    return True, compiled


async def extract_image_intent(
    user_message: str,
    recent_messages: list[dict[str, str]],
    settings: Any,
    context_text: str | None = None,
) -> tuple[bool, str, str]:
    """Detect photo intent and compile a clean English scenePrompt + aspect ratio.

    Mirrors QC-Chat's LLM scene extractor when cloud_api is configured so Hinglish/multilingual
    or follow-up requests ("pic bhejo na") become clear English visual prompts for PixVerse,
    falling back to heuristic detection if LLM extraction is unavailable.
    """
    wants, heuristic_prompt = detect_image_intent(user_message, context_text=context_text)
    if not wants:
        return False, "", "3:4"

    ratio_source = f"{context_text} {user_message}" if context_text and len(user_message.split()) <= 8 else user_message
    fallback_ratio = select_aspect_ratio(ratio_source)

    # Bypass censored JSON LLM for explicit/nude/body-part photo requests so it never injects refusal text into scenePrompt.
    if _is_explicit_photo_request(user_message):
        return True, heuristic_prompt, fallback_ratio

    base_url = getattr(settings, "llm_base_url", None)
    from shanaya_api.inference.key_pool import get_ordered_llm_candidates

    cands = get_ordered_llm_candidates(settings)
    if cands:
        base_url = cands[0].base_url
        model = cands[0].model
        secret = cands[0].api_key
    else:
        api_key = getattr(settings, "llm_api_key", None)
        if not (getattr(settings, "llm_enabled", False) and base_url and api_key and model):
            return True, heuristic_prompt, fallback_ratio
        secret = api_key.get_secret_value() if hasattr(api_key, "get_secret_value") else str(api_key)

    recent_ctx = "\n".join(f"{m['role']}: {m['content']}" for m in recent_messages[-4:])
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {secret}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "temperature": 0.35,
                    "max_tokens": 200,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You detect whether the user is asking for a photo/selfie/image of Shanaya "
                                "(in English, Hinglish, or any language, including follow-ups like 'pic bhejo na' or 'show me how you look') "
                                "and extract a clean ENGLISH visual description from the conversation context.\n"
                                "Set wantsImage to FALSE if the user is ONLY asking in text what you are wearing or to describe something ('kya pehna hai', 'detail mein batao', 'describe') without asking to send/show/see a photo.\n"
                                "Always specify a concrete outfit, distinct pose/expression, and a fresh South Delhi, Indian heritage, studio, or luxury resort setting. "
                                "If the user did not specify an outfit or location (e.g. 'candid photo right now'), invent a fresh stylish look (such as an olive linen resort shirt, silk slip dress, embroidered kurti, or poolside swimwear) and a new setting—NEVER describe a New York rooftop cafe, cream knit cardigan, or black tank top unless the user explicitly asked for it.\n"
                                "Respond ONLY with valid JSON:\n"
                                '{"wantsImage": boolean, "scenePrompt": "concise English visual description of outfit, pose, expression, setting, lighting", '
                                '"aspectRatio": "3:4" | "9:16" | "16:9" | "1:1"}'
                            ),
                        },
                        {
                            "role": "user",
                            "content": f"Recent context:\n{recent_ctx}\n\nLatest user message: {user_message}",
                        },
                    ],
                },
            )
            resp.raise_for_status()
            raw_text = (resp.json().get("choices") or [{}])[0].get("message", {}).get("content", "") or "{}"
        match = re.search(r"\{[\s\S]*\}", raw_text)
        parsed = json.loads(match.group(0) if match else raw_text)
        if not parsed.get("wantsImage", True):
            return False, "", fallback_ratio
        scene_prompt = str(parsed.get("scenePrompt") or "").strip()
        if _REFUSED_SCENE_RE.search(scene_prompt):
            scene_prompt = ""
        ratio = str(parsed.get("aspectRatio") or fallback_ratio).strip()
        if ratio not in {"3:4", "9:16", "16:9", "1:1", "4:5", "5:4", "4:3", "3:2", "2:3"}:
            ratio = fallback_ratio
        compiled = f"{_SHANAYA_VISUAL_DNA}, {scene_prompt}" if scene_prompt else heuristic_prompt
        return True, compiled, ratio
    except Exception as exc:
        logger.warning("llm_image_intent_fallback", extra={"error": str(exc)})
        return True, heuristic_prompt, fallback_ratio


def _resolve_pixverse_bin(settings: Any) -> str:
    configured = getattr(settings, "pixverse_cli_bin", None)
    if configured:
        return configured
    managed = Path.home() / ".pixverse-agent-plugin/runtime/pixverse-cli/current/node_modules/.bin/pixverse"
    if managed.exists():
        return str(managed)
    return shutil.which("pixverse") or "pixverse"


async def _run_pixverse_cli(
    cli_bin: str,
    model: str,
    prompt: str,
    relax_mode: bool,
    ref_image: str | None,
    aspect_ratio: str = "3:4",
) -> str:
    args = ["create", "image", "--model", model, "--aspect-ratio", aspect_ratio]
    if relax_mode:
        args.append("--relax-mode")
    if ref_image:
        args.extend(["--images", ref_image])
    args.extend(["--prompt", prompt, "--timeout", "180", "--json"])

    proc = await asyncio.create_subprocess_exec(
        cli_bin,
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=195)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise RuntimeError(f"PixVerse ({model}) timed out")

    output = stdout_b.decode("utf-8", errors="replace").strip()
    stderr = stderr_b.decode("utf-8", errors="replace").strip()
    idx = output.find("{")
    if idx == -1:
        raise RuntimeError(f"PixVerse ({model}) returned non-JSON: {(stderr or output)[:200]}")
    parsed = json.loads(output[idx:])
    image_url = parsed.get("image_url") or parsed.get("imageUrl") or parsed.get("url")
    if not image_url:
        raise RuntimeError(f"PixVerse ({model}) missing image_url: {output[:200]}")
    return str(image_url)


async def _save_remote_or_mock_image(
    source_url: str | None,
    media_root: Path,
    conversation_id: UUID,
) -> str:
    target_dir = media_root / "generated" / str(conversation_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    if source_url is None:
        filename = f"{uuid4().hex}.svg"
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="680" viewBox="0 0 512 680">'
            '<rect width="512" height="680" fill="#17131E"/>'
            '<circle cx="256" cy="240" r="88" fill="#35253F" stroke="#C77D96" stroke-width="3"/>'
            '<text x="256" y="420" text-anchor="middle" fill="#F2EDE9" font-size="22" font-family="serif">Shanaya</text>'
            '<text x="256" y="455" text-anchor="middle" fill="#D5AE78" font-size="14" font-family="sans-serif">Generated Moment</text>'
            "</svg>"
        )
        (target_dir / filename).write_text(svg, encoding="utf-8")
        return filename

    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        resp = await client.get(source_url)
        resp.raise_for_status()
        ctype = resp.headers.get("content-type", "").lower()
        ext = ".png" if "png" in ctype else ".webp" if "webp" in ctype else ".jpg"
        filename = f"{uuid4().hex}{ext}"
        (target_dir / filename).write_bytes(resp.content)
        return filename


async def generate_chat_image(
    prompt: str,
    settings: Any,
    conversation_id: UUID,
    aspect_ratio: str = "3:4",
    channel: str = "chat",
    user_id: UUID | None = None,
    resources: Any = None,
    credits_charged: int = 0,
) -> dict[str, str] | None:
    """Generate an image according to SHANAYA_IMAGE_PROVIDER_MODE and persist it locally."""
    mode = getattr(settings, "image_provider_mode", "disabled")
    if mode == "disabled":
        return None

    media_root = Path(getattr(settings, "media_storage_dir", Path.cwd() / "var/media"))
    started_at = time.monotonic()
    primary = getattr(settings, "pixverse_image_model", "seedream-4.0")
    relax = bool(getattr(settings, "pixverse_relax_mode", True))
    queue_wait_ms = 0

    try:
        if mode == "mock":
            filename = await _save_remote_or_mock_image(None, media_root, conversation_id)
            await _record_image_event(
                resources,
                user_id=user_id,
                conversation_id=conversation_id,
                source=channel,
                provider="mock",
                model_requested="mock",
                model_used="mock",
                aspect_ratio=aspect_ratio,
                relax_mode=relax,
                status="completed",
                credits_charged=credits_charged,
                latency_ms=int((time.monotonic() - started_at) * 1000),
            )
            return {
                "filename": filename,
                "url": f"/api/v1/conversations/{conversation_id}/generated-images/{filename}",
                "model_used": "mock",
            }

        if mode == "pixverse":
            cli_bin = _resolve_pixverse_bin(settings)
            default_asset = Path(__file__).resolve().parents[1] / "persona" / "assets" / "shanaya_face_ref.png"
            ref_image = (
                getattr(settings, "persona_face_ref", None)
                or os.environ.get("SHANAYA_PERSONA_FACE_REF")
                or (str(default_asset) if default_asset.is_file() else None)
            )
            if ref_image and not ref_image.startswith(("http://", "https://")) and not Path(ref_image).is_file():
                ref_image = None
            safe_prompt = _normalize_prompt_for_pixverse(prompt)
            from shanaya_api.inference.image_prompts import compile_pixverse_prompt
            safe_channel = channel if channel in ("chat", "discover", "moments") else "chat"
            final_prompt = compile_pixverse_prompt(
                safe_channel,  # type: ignore[arg-type]
                safe_prompt,
                has_reference_image=bool(ref_image),
                aspect_ratio=aspect_ratio,
            )
            is_glamour = bool(_INTIMATE_OR_SWIMWEAR_RE.search(prompt))
            candidate_pool = _PIXVERSE_GLAMOUR_MODELS if is_glamour else _PIXVERSE_FALLBACK_MODELS
            order = [primary] + [m for m in candidate_pool if m != primary]
            last_err: Exception | None = None
            wait_budget = 45.0 if channel in ("chat", "admin") else 120.0
            async with _PIXVERSE_GATE.acquire(channel=channel, user_id=user_id, timeout_sec=wait_budget) as waited:
                queue_wait_ms = waited
                for model in order:
                    try:
                        remote_url = await _run_pixverse_cli(cli_bin, model, final_prompt, relax, ref_image, aspect_ratio=aspect_ratio)
                        filename = await _save_remote_or_mock_image(remote_url, media_root, conversation_id)
                        await _record_image_event(
                            resources,
                            user_id=user_id,
                            conversation_id=conversation_id,
                            source=channel,
                            provider="pixverse",
                            model_requested=primary,
                            model_used=model,
                            aspect_ratio=aspect_ratio,
                            relax_mode=relax,
                            status="completed",
                            credits_charged=credits_charged,
                            latency_ms=int((time.monotonic() - started_at) * 1000),
                            queue_wait_ms=queue_wait_ms,
                        )
                        return {
                            "filename": filename,
                            "url": f"/api/v1/conversations/{conversation_id}/generated-images/{filename}",
                            "model_used": model,
                            "aspect_ratio": aspect_ratio,
                        }
                    except Exception as exc:
                        last_err = exc
                        logger.warning("pixverse_model_failed", extra={"model": model, "error": str(exc)})
                        if _MODERATION_ERR_RE.search(str(exc)):
                            soft_prompt = compile_pixverse_prompt(
                                safe_channel,  # type: ignore[arg-type]
                                "luxury resort-wear editorial portrait on an upscale evening veranda, calm confident closed-lip smile",
                                has_reference_image=bool(ref_image),
                                aspect_ratio=aspect_ratio,
                            )
                            try:
                                remote_url = await _run_pixverse_cli(
                                    cli_bin,
                                    model,
                                    soft_prompt,
                                    relax,
                                    ref_image,
                                    aspect_ratio=aspect_ratio,
                                )
                                filename = await _save_remote_or_mock_image(remote_url, media_root, conversation_id)
                                await _record_image_event(
                                    resources,
                                    user_id=user_id,
                                    conversation_id=conversation_id,
                                    source=channel,
                                    provider="pixverse",
                                    model_requested=primary,
                                    model_used=f"{model}:editorial_soft",
                                    aspect_ratio=aspect_ratio,
                                    relax_mode=relax,
                                    status="completed",
                                    credits_charged=credits_charged,
                                    latency_ms=int((time.monotonic() - started_at) * 1000),
                                    queue_wait_ms=queue_wait_ms,
                                )
                                return {
                                    "filename": filename,
                                    "url": f"/api/v1/conversations/{conversation_id}/generated-images/{filename}",
                                    "model_used": f"{model}:editorial_soft",
                                    "aspect_ratio": aspect_ratio,
                                }
                            except Exception as soft_exc:
                                last_err = soft_exc
                                logger.warning("pixverse_soft_retry_failed", extra={"model": model, "error": str(soft_exc)})
            if last_err:
                if bool(getattr(settings, "image_fallback_enabled", False)):
                    logger.warning("pixverse_all_models_failed_trying_fallback", extra={"error": str(last_err)})
                    try:
                        pollinations_url = (
                            f"https://image.pollinations.ai/prompt/{quote(prompt)}"
                            f"?width=768&height=1024&nologo=true&seed={uuid4().int % 1000000}"
                        )
                        filename = await _save_remote_or_mock_image(pollinations_url, media_root, conversation_id)
                        await _record_image_event(
                            resources,
                            user_id=user_id,
                            conversation_id=conversation_id,
                            source=channel,
                            provider="pollinations_fallback",
                            model_requested=primary,
                            model_used="pollinations_fallback",
                            aspect_ratio=aspect_ratio,
                            relax_mode=relax,
                            status="completed",
                            credits_charged=credits_charged,
                            latency_ms=int((time.monotonic() - started_at) * 1000),
                            queue_wait_ms=queue_wait_ms,
                        )
                        return {
                            "filename": filename,
                            "url": f"/api/v1/conversations/{conversation_id}/generated-images/{filename}",
                            "model_used": "pollinations_fallback",
                            "aspect_ratio": aspect_ratio,
                        }
                    except Exception as fb_err:
                        logger.warning("pollinations_fallback_failed", extra={"error": str(fb_err)})
                raise last_err

        if mode == "free_test":
            pollinations_url = (
                f"https://image.pollinations.ai/prompt/{quote(prompt)}"
                f"?width=768&height=1024&nologo=true&seed={uuid4().int % 1000000}"
            )
            filename = await _save_remote_or_mock_image(pollinations_url, media_root, conversation_id)
            return {
                "filename": filename,
                "url": f"/api/v1/conversations/{conversation_id}/generated-images/{filename}",
                "model_used": "pollinations",
            }

        if mode == "production":
            api_url = getattr(settings, "image_api_url", None)
            if not api_url:
                raise RuntimeError("SHANAYA_IMAGE_API_URL is required for production image mode")
            api_key = getattr(settings, "image_api_key", None)
            headers = {"Content-Type": "application/json"}
            if api_key is not None:
                headers["Authorization"] = f"Bearer {api_key.get_secret_value()}"
            async with httpx.AsyncClient(timeout=45) as client:
                resp = await client.post(api_url, headers=headers, json={"prompt": prompt})
                resp.raise_for_status()
                data = resp.json()
            remote_url = (
                data.get("imageUrl")
                or data.get("image_url")
                or data.get("url")
                or (data.get("data") or [{}])[0].get("url")
            )
            if not remote_url:
                raise RuntimeError("Production image API returned no image URL")
            filename = await _save_remote_or_mock_image(str(remote_url), media_root, conversation_id)
            return {
                "filename": filename,
                "url": f"/api/v1/conversations/{conversation_id}/generated-images/{filename}",
                "model_used": "production",
            }
    except Exception as exc:
        err_msg = str(exc)
        low_err = err_msg.lower()
        status = "failed"
        if "rate_limited:" in low_err:
            status = "rate_limited"
        elif "queue_timeout:" in low_err:
            status = "queue_timeout"
        elif _MODERATION_ERR_RE.search(err_msg):
            status = "moderated"
        elif "timed out" in low_err or "timeout" in low_err:
            status = "timeout"
        await _record_image_event(
            resources,
            user_id=user_id,
            conversation_id=conversation_id,
            source=channel,
            provider=mode,
            model_requested=primary,
            model_used=None,
            aspect_ratio=aspect_ratio,
            relax_mode=relax,
            status=status,
            credits_charged=credits_charged,
            latency_ms=int((time.monotonic() - started_at) * 1000),
            queue_wait_ms=queue_wait_ms,
            error_message=err_msg,
        )
        logger.warning("chat_image_generation_failed", extra={"mode": mode, "status": status, "error": err_msg})
        return None

    return None
