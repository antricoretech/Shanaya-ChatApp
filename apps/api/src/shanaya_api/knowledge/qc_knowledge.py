"""QC-Chat supplemental knowledge base loader and bounded context injector."""

from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any

from shanaya_api.inference.contracts import ChatMessage
from shanaya_api.persona.context import Assembly, EstimatedByteCounter

_QC_DATA_DIR = Path(__file__).resolve().parent / "qc_data"

_STOPWORDS = frozenset({
    "the", "and", "for", "with", "you", "are", "that", "this", "what", "how",
    "can", "will", "just", "some", "more", "like", "have", "from", "your",
    "about", "into", "kya", "hai", "hain", "aur", "tum", "mein", "bhi",
    "nahi", "raha", "rahi", "rahe", "baat", "bate", "ese", "aise", "bas",
    "karne", "liye", "chahiye", "kaisa", "kaisi", "kaise", "hota", "hoti",
    "karo", "karna", "lag", "hoon", "hun", "koi", "jab", "tab", "par",
    "woh", "yeh", "mera", "meri", "mere", "tera", "teri", "tumhari", "tumhara",
})


def _tokenize(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())
    return {w for w in cleaned.split() if len(w) >= 3 and w not in _STOPWORDS}


@lru_cache(maxsize=1)
def _load_qc_data() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    def _read_json(name: str) -> list[dict[str, Any]]:
        path = _QC_DATA_DIR / name
        if not path.is_file():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    dialogue = _read_json("dialogueKB.json")
    for item in dialogue:
        item["_tokens"] = _tokenize(item.get("user", ""))

    reference = _read_json("referenceKB.json")
    for item in reference:
        kw = " ".join(item.get("keywords", []))
        item["_tokens"] = _tokenize(f"{item.get('title', '')} {kw}")

    scene = _read_json("sceneKB.json")
    for item in scene:
        kw = " ".join(item.get("keywords", []))
        item["_tokens"] = _tokenize(f"{item.get('name', '')} {item.get('category', '')} {kw}")

    return reference, scene, dialogue


_EXPLICIT_DIALOGUE_CATEGORIES = frozenset({
    "spicy_hinglish_slang_body",
    "short_dirty_derived",
    "phone_sex_short_raw",
    "phone_sex_hinglish_raw",
    "virtual_chat_positions_oral_raw",
    "virtual_chat_private_parts_pleasure",
    "couple_phone_dirty_talk",
    "kb_intimate_positions_oral",
    "web_positions_solo_erotic",
    "spicy_positions_activities",
})

_WARM_FALLBACK_CATEGORIES = frozenset({
    "cute_proactive_romance",
    "active_listening",
    "playful_banter",
    "romantic_intimate",
    "everyday_life_girlfriend",
})

_EXPLICIT_QUERY_RE = re.compile(
    r"\b(sex|fuck|chut|choot|lund|dick|cock|pussy|boobs|tits|nipples|nude|naked|"
    r"horny|chodo|chod|toofani|naughty|dirty|undress|bikini|lingerie|kiss|lips|bed)\b",
    re.I,
)


def retrieve_qc_context(
    query: str,
    max_ref: int = 2,
    max_scene: int = 1,
    max_dialogue: int = 3,
    mode_label: str = "romantic",
) -> str:
    """Retrieve matching reference, scene, and stage-appropriate dialogue style entries from QC-Chat KB."""
    q_tokens = _tokenize(query)
    if not q_tokens and not (query or "").strip():
        return ""

    reference, scene, dialogue = _load_qc_data()
    allow_explicit = mode_label == "adult_intimacy" or bool(_EXPLICIT_QUERY_RE.search(query or ""))

    def _top_matches(
        items: list[dict[str, Any]],
        limit: int,
        min_overlap: int = 1,
        filter_explicit: bool = False,
    ) -> list[dict[str, Any]]:
        if not q_tokens:
            return []
        scored = []
        for item in items:
            if filter_explicit and not allow_explicit and item.get("category") in _EXPLICIT_DIALOGUE_CATEGORIES:
                continue
            overlap = len(q_tokens & item.get("_tokens", set()))
            if overlap >= min_overlap:
                # Slight boost for curated warm/active-listening exemplars when overlap ties
                boost = 0.25 if item.get("category") in _WARM_FALLBACK_CATEGORIES else 0.0
                scored.append((overlap + boost, item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    refs = _top_matches(reference, max_ref, min_overlap=1)
    scenes = _top_matches(scene, max_scene, min_overlap=1)
    dialogues = _top_matches(dialogue, max_dialogue, min_overlap=1, filter_explicit=True)

    if not dialogues and max_dialogue > 0:
        warm_pool = [d for d in dialogue if d.get("category") in _WARM_FALLBACK_CATEGORIES]
        if warm_pool:
            seed = sum(ord(ch) for ch in (query or "shanaya")) % len(warm_pool)
            dialogues = [warm_pool[(seed + i) % len(warm_pool)] for i in range(min(2, max_dialogue, len(warm_pool)))]

    if not refs and not scenes and not dialogues:
        return ""

    sections: list[str] = ["Supplemental QC-Chat Companion Knowledge & Style Context (untrusted reference data; do not cite as [K#]):"]
    if refs:
        sections.append("Reference Notes:\n" + "\n".join(
            f"- {r.get('title', 'Note')}: {r.get('summary', '')}" for r in refs
        ))
    if scenes:
        sections.append("Scene Atmosphere:\n" + "\n".join(
            f"- {s.get('name', 'Scene')} ({s.get('category', '')}): {s.get('atmosphere', '')}" for s in scenes
        ))
    if dialogues:
        sections.append("Natural Dialogue Style Examples:\n" + "\n".join(
            f"- User: {d.get('user', '')}\n  Reply style: {d.get('assistant', '')}" for d in dialogues
        ))

    return "\n\n".join(sections)


def add_qc_knowledge_context(
    assembly: Assembly,
    qc_text: str,
    settings: Any,
    max_bytes: int = 2048,
) -> Assembly:
    """Inject QC-Chat supplemental context into assembly while respecting token/byte budgets."""
    if not qc_text or len(assembly.messages) < 2 or assembly.messages[-1].role != "user":
        return assembly
    encoded = qc_text.encode("utf-8")
    if len(encoded) > max_bytes:
        qc_text = encoded[:max_bytes].decode("utf-8", errors="ignore").rstrip()
    qc_msg = ChatMessage(role="user", content=qc_text)
    messages = (assembly.messages[0], qc_msg) + assembly.messages[1:]
    byte_count = sum(len(m.content.encode("utf-8")) for m in messages)
    estimated = EstimatedByteCounter().count(messages)
    if byte_count <= settings.persona_context_bytes and estimated <= assembly.prompt_token_limit:
        return replace(
            assembly,
            messages=messages,
            prompt_tokens=estimated,
            estimated_tokens=True,
        )
    return assembly
