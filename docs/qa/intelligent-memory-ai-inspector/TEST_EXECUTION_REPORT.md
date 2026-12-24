# Test Execution Report (Final Verification)

## 1. Automated Suite Results
- **Full Backend Unit Suite (`pytest -q tests/unit/`):** **`1043 passed, 0 failed`** (`5.09s`).
- **Backend Integration Suite (`pytest -q tests/integration/ --ignore=tests/integration/test_knowledge_rag_live_e2e.py`):** **`87 passed, 0 failed, 6 skipped`** (`24.94s`).
  - All 4 previously failing `test_auth.py` tests (`test_reset_single_use_revokes_all_sessions`, `test_outbox_encryption_retry_and_delivery`, `test_rate_limits_and_new_token_revokes_old`, `test_recovery_expiry_and_simultaneous_consumption`) updated to current OTP contracts + Mailpit and **all 4 pass**.
  - **Skipped (`6`):** `test_generations.py` (`3`), `test_private_memory_chat_flow.py` (`1`), `test_task0063_grounded_chat.py` (`1`) — legacy GGUF RuntimeProfile removed, covered by `test_generations_v2.py`; `test_disposable_migration_database.py` (`1`) — requires `SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS=1`.
  - **Blocked (`1`):** `tests/integration/test_knowledge_rag_live_e2e.py::test_live_rag_full_pipeline_with_real_components` — **BLOCKED** on missing local `Qwen3-Embedding-0.6B` weights (`SHANAYA_MODEL_DIR` / `model.safetensors` unavailable on this host for loopback CPU embedding worker on `127.0.0.1:19102`).
- **Frontend TypeScript & Vitest (`npm run typecheck && npm test`):** **`0` TypeScript errors; `12/12` files (`62/62` tests) passed**.
- **Playwright Admin E2E (`qa_admin_e2e.mjs`):** **`7 passed, 0 failed`**, `0` page errors.
- **Real PostgreSQL & Redis Verification (`9/9` passed):** Extraction & encrypted storage, dedup, rollback, expired short-term exclusion, cross-user isolation, consent revocation, concurrent `ResponseIssue` isolation, `AdminAuditLog` persistence, Redis `PING`.
- **Live Groq `qwen/qwen3.8-27b` (`LIVE_30_TURN`):** `memories_kept=1 | TTFT=202.2ms | Total=221.2ms | Reply=Your favorite drink is iced espresso.`
