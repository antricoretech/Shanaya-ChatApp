"""Conversation export and sanitized ZIP diagnostic bundle generator."""
from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from typing import Any

_REDACT_PATTERNS = (
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){10,12}\b"), "[REDACTED_PHONE]"),
    (re.compile(r"\b(?:sk|gsk|pk|rk|xoxb|ghp)_[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.I), "Bearer [REDACTED_TOKEN]"),
)


def redact_text(value: str | None, enabled: bool = True) -> str:
    if not value:
        return ""
    if not enabled:
        return value
    out = value
    for pat, repl in _REDACT_PATTERNS:
        out = pat.sub(repl, out)
    return out


def _sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection while preserving JSON/Markdown outputs."""
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    # Strip leading whitespace and ASCII control chars (0x00-0x1f, 0x7f) when checking formula triggers
    stripped = text.lstrip(" \t\r\n\v\f\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f\x10\x11\x12\x13\x14\x15\x16\x17\x18\x19\x1a\x1b\x1c\x1d\x1e\x1f\x7f")
    if text[0] in ("=", "+", "-", "@", "\t", "\r", "\n") or (stripped and stripped[0] in ("=", "+", "-", "@")):
        return "'" + text
    return text


def build_conversation_export(
    *,
    conversation: dict[str, Any],
    messages: list[dict[str, Any]],
    generations: list[dict[str, Any]],
    retrieval_diagnostics: list[dict[str, Any]],
    export_format: str,
    redact: bool = True,
    flagged_message_id: str | None = None,
    investigation_note: str | None = None,
    app_revision: str | None = None,
) -> tuple[bytes, str, str]:
    """Build export payload (bytes, media_type, filename) in json/txt/csv/md/zip."""
    conv_id = str(conversation["id"])
    exported_at = datetime.now(timezone.utc).isoformat()
    safe_conv = {
        **conversation,
        "user_email": "[REDACTED_EMAIL]" if redact else conversation.get("user_email"),
        "user_display_name": "Redacted User" if redact else conversation.get("user_display_name"),
    }
    safe_msgs = [
        {
            **m,
            "content": redact_text(m.get("content"), enabled=redact),
            "flagged_problematic": bool(flagged_message_id and str(m.get("id")) == str(flagged_message_id)),
        }
        for m in messages
    ]

    if export_format == "json":
        payload = json.dumps(
            {
                "exported_at": exported_at,
                "redacted": redact,
                "app_revision": app_revision or "not_recorded",
                "flagged_message_id": flagged_message_id,
                "investigation_note": redact_text(investigation_note, enabled=redact) or None,
                "conversation": safe_conv,
                "messages": safe_msgs,
                "generations": generations,
                "memory_retrieval_diagnostics": retrieval_diagnostics,
            },
            indent=2,
        ).encode("utf-8")
        return payload, "application/json", f"shanaya-conv-{conv_id[:8]}.json"

    if export_format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["sequence", "message_id", "role", "created_at", "generation_id", "flagged", "content"])
        for m in safe_msgs:
            writer.writerow([
                _sanitize_csv_cell(m.get("sequence")),
                _sanitize_csv_cell(m.get("id")),
                _sanitize_csv_cell(m.get("role")),
                _sanitize_csv_cell(m.get("created_at")),
                _sanitize_csv_cell(m.get("generation_id") or ""),
                "YES" if m.get("flagged_problematic") else "NO",
                _sanitize_csv_cell(m.get("content")),
            ])
        return buf.getvalue().encode("utf-8"), "text/csv", f"shanaya-conv-{conv_id[:8]}.csv"

    md_lines = [
        f"# Shanaya Conversation Export ({conv_id})",
        f"- **Exported At:** {exported_at}",
        f"- **Mode:** {safe_conv.get('mode') or 'not_recorded'}",
        f"- **Redacted:** {redact}",
        f"- **Flagged Message ID:** {flagged_message_id or 'none'}",
        f"- **Investigation Note:** {redact_text(investigation_note, enabled=redact) or 'none'}",
        "",
        "## Transcript",
        "",
    ]
    for m in safe_msgs:
        flag = " **[FLAGGED]**" if m.get("flagged_problematic") else ""
        md_lines.append(f"### #{m.get('sequence')} `{m.get('role')}` ({m.get('created_at')}){flag}")
        md_lines.append(m.get("content") or "")
        md_lines.append("")
    md_text = "\n".join(md_lines)

    if export_format == "md":
        return md_text.encode("utf-8"), "text/markdown", f"shanaya-conv-{conv_id[:8]}.md"

    if export_format == "txt":
        txt_lines = [
            f"Conversation: {conv_id} | Mode: {safe_conv.get('mode')} | Exported: {exported_at}",
            f"Note: {redact_text(investigation_note, enabled=redact) or 'none'}",
            "-" * 72,
        ]
        for m in safe_msgs:
            flag = " [FLAGGED]" if m.get("flagged_problematic") else ""
            txt_lines.append(f"[{m.get('sequence')}] {m.get('role').upper()} ({m.get('created_at')}){flag}:")
            txt_lines.append(m.get("content") or "")
            txt_lines.append("")
        return "\n".join(txt_lines).encode("utf-8"), "text/plain", f"shanaya-conv-{conv_id[:8]}.txt"

    # ZIP Diagnostic Bundle (7 required files)
    manifest = {
        "bundle_version": "1.0",
        "exported_at": exported_at,
        "conversation_id": conv_id,
        "app_revision": app_revision or "not_recorded",
        "redacted": redact,
        "flagged_message_id": flagged_message_id,
        "files": [
            "manifest.json",
            "conversation.redacted.json",
            "conversation.redacted.md",
            "issue_report.md",
            "generation_diagnostics.json",
            "memory_retrieval_diagnostics.json",
            "reproduction_steps.md",
        ],
    }
    issue_report = "\n".join([
        "# Issue Investigation Report",
        f"- **Conversation ID:** `{conv_id}`",
        f"- **Mode:** `{safe_conv.get('mode') or 'not_recorded'}`",
        f"- **Flagged Message ID:** `{flagged_message_id or 'not_specified'}`",
        f"- **Investigation Note:** {redact_text(investigation_note, enabled=redact) or 'No note provided.'}",
        "",
        "## Missing / Unrecorded Fields Notice",
        "Fields not captured at runtime are explicitly marked `null` or `not_recorded`.",
    ])
    repro_steps = "\n".join([
        "# VS Code + Antigravity Reproduction Steps",
        "1. Open the workspace in VS Code.",
        f"2. Inspect `conversation.redacted.json` around message `{flagged_message_id or 'latest'}`.",
        "3. Check `generation_diagnostics.json` for `status`, `error_code`, and `timings`.",
        "4. Check `memory_retrieval_diagnostics.json` for recall `strategy` and `degraded_reason`.",
        "5. Replay the prompt locally via `apps/api/tests/unit/` without using production credentials.",
    ])

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr(
            "conversation.redacted.json",
            json.dumps({"conversation": safe_conv, "messages": safe_msgs}, indent=2),
        )
        zf.writestr("conversation.redacted.md", md_text)
        zf.writestr("issue_report.md", issue_report)
        zf.writestr("generation_diagnostics.json", json.dumps(generations, indent=2))
        zf.writestr("memory_retrieval_diagnostics.json", json.dumps(retrieval_diagnostics, indent=2))
        zf.writestr("reproduction_steps.md", repro_steps)

    return zip_buf.getvalue(), "application/zip", f"shanaya-bundle-{conv_id[:8]}.zip"
