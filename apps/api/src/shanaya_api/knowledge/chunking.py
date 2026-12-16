"""Deterministic plain-text chunking for approved local source material."""

import hashlib
import re
import unicodedata

CHUNKER_VERSION = "paragraph-window-v1"
MAX_CHARS = 1800
OVERLAP_CHARS = 240


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalize_source_text(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("empty_source")
    if "\x00" in value:
        raise ValueError("invalid_encoding")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise ValueError("invalid_encoding") from None
    normalized = unicodedata.normalize("NFC", value)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[\t\u00a0 ]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    if not normalized:
        raise ValueError("empty_source")
    return normalized


def _split_paragraph(paragraph: str, limit: int) -> list[str]:
    if len(paragraph) <= limit:
        return [paragraph]
    chunks = []
    rest = paragraph
    while len(rest) > limit:
        boundary = max(rest.rfind(" ", 0, limit + 1), rest.rfind(".", 0, limit + 1), rest.rfind("।", 0, limit + 1))
        if boundary < limit // 2:
            boundary = limit
        else:
            boundary += 1
        chunks.append(rest[:boundary].strip())
        rest = rest[max(0, boundary - OVERLAP_CHARS):].strip()
    if rest:
        chunks.append(rest)
    return chunks


def chunk_text(value: str, *, max_chars: int = MAX_CHARS) -> tuple[str, ...]:
    if max_chars < 256:
        raise ValueError("chunk_limit_too_small")
    text = normalize_source_text(value)
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        for part in _split_paragraph(paragraph, max_chars):
            candidate = f"{current}\n\n{part}" if current else part
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = part
    if current:
        chunks.append(current)
    return tuple(chunks)
