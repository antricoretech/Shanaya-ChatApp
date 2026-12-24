# Shanaya — Intelligent Memory Manager & AI Inspector

## 1. Architecture Overview
The Intelligent Memory Manager extends Shanaya's existing encrypted `private_memory` subsystem without replacing the chat pipeline, persona assembly, or provider routing:

- **Encrypted Storage (`private_memories`):** Extended via additive migration `0036_intelligent_memory` with `memory_type` (`long_term` | `short_term`), `source_conversation_id`, `importance` (`0.0–1.0`), `event_at`, `expires_at`, `last_recalled_at`, and `recall_count`. All titles and contents remain Fernet-encrypted at rest (`memory_encryption_key`).
- **Async Durable Extraction (`private_memory/durable_queue.py` & `automatic.py`):**
  - Enqueued to Redis (`shanaya:queue:automatic_memory`) asynchronously *after* message persistence (`runner.py`).
  - Supports English, Hinglish, Hindi, and Gujarati facts, preferences, boundaries, and date-anchored short-term events (`tomorrow/kal`, `today/aaj`, `this weekend`, `next week/agle hafte`) with automatic `expires_at`.
  - Blocks sensitive sexual/medical/financial/location data, fictional roleplay, jokes, and quoted text.
  - Deduplicates identical memories and updates contradicting facts in place.
- **Context-Aware Ranked Recall (`private_memory/recall.py`):**
  - Excludes expired short-term memories (`expires_at <= now`).
  - Scores candidates by `0.45 * relevance + 0.30 * importance + 0.25 * recency + event_timing_boost` (up to `+0.35` within ±48h of `event_at`).
  - Bounded by `add_memory_context` (`2048` bytes / prompt token budget), with graceful fallback when embedding workers are unavailable.
- **Telemetry & Auditability (`memory_extraction_logs`, `memory_retrieval_diagnostics`):**
  - Zero plaintext sensitive content in logs; records strategy, candidate/selected counts, latency, and degraded reasons.

## 2. Admin AI Inspector APIs (`/api/v1/admin/ai-inspector`)
All endpoints enforce admin RBAC (`users:read`, `audit:read`, `users:write`) and record `AdminAuditLog` entries on transcript reads and memory mutations:
- `GET /admin/ai-inspector/conversations`: Filterable directory by user email, name, title, or mode.
- `GET /admin/ai-inspector/conversations/{conversation_id}`: Searchable paginated transcript, consent state, long-term & short-term memories, and per-response retrieval diagnostics.
- `POST /admin/ai-inspector/users/{user_id}/memories`: Add encrypted long-term or short-term memory.
- `PATCH /admin/ai-inspector/memories/{memory_id}` & `DELETE /admin/ai-inspector/memories/{memory_id}`: Edit, expire, or delete a memory.
- `GET /admin/ai-inspector/operations` & `POST /admin/ai-inspector/operations/process-queue`: Monitor Redis queue depth, extraction history, retrieval diagnostics, and trigger queue processing + expired memory cleanup.

## 3. Baseline vs. Upgraded Performance Comparison
- **Chat First-Token Latency Impact:** `0 ms` added to async extraction (dispatched post-commit via Redis + `asyncio.create_task`). Ranked recall runs a single indexed `SELECT` (`limit 25`) + fast in-memory scoring (`< 5 ms` typical locally).
- **Graceful Degradation:** Disabling `private_memory_enabled` or Redis/embedding outages never block chat delivery.

## 4. Deployment & Rollback Runbook (Local Verified; Do Not Run on Prod Without Approval)
1. **Upgrade:** `SHANAYA_ENV_FILE=... .venv/bin/alembic upgrade head` (applies `0036_intelligent_memory` and `0037_response_issues_exports` additively).
2. **Feature Rollback (Zero-Downtime):** Toggle `private_memory_enabled = false` or `private_memory_semantic_chat_enabled = false` in Admin Settings.
3. **Schema Rollback:** `SHANAYA_ENV_FILE=... .venv/bin/alembic downgrade 0035_backfill_image_events` cleanly drops the telemetry, issue-register, and export tables plus additive memory columns.

## 5. Conversation Export, ZIP Bundles & Response Issue Monitoring
- **Post-Generation Issue Detector (`ai_inspector/detector.py`):** Runs via `asyncio.create_task` post-commit (`0 ms` chat latency impact). Classifies unexpected/provider refusals, unsupported capabilities, repeated fallbacks, language drift, memory inconsistencies, and empty/failed replies while distinguishing legitimate safety boundaries and deduplicating by SHA-256 `signature` into `response_issues`.
- **Conversation Export & ZIP Diagnostic Bundles (`ai_inspector/exporter.py`):** Supports `json`, `txt`, `csv`, `md`, and `zip` (`manifest.json`, `conversation.redacted.json`, `conversation.redacted.md`, `issue_report.md`, `generation_diagnostics.json`, `memory_retrieval_diagnostics.json`, `reproduction_steps.md`) with default PII/key redaction, expiring `conversation_exports` records, and `AdminAuditLog` tracking.
- **Main Admin Dashboard (`AI Conversation Health`):** Displays real DB aggregations for total/failed generations, unexpected & provider refusal rates, open high-severity issues, repeated fallbacks, memory failures, and resolved issues with direct deep links to `/admin/ai-inspector?tab=issues`.

