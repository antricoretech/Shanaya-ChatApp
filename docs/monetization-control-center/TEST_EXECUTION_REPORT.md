# Test Execution Report — Access & Monetization Control Center

## Summary Matrix

| Suite | Scope | Result | Environment | Notes |
|---|---|---|---|---|
| Backend Unit (`pytest -q tests/unit/`) | Full backend unit suite + `test_monetization_control_center.py` | **1051 passed**, 0 failed | Local Python `.venv` | Includes `F01`–`F04`, `F09`, audience, quota windows, RBAC, validation |
| Backend Integration (`pytest -q tests/integration/ --ignore=tests/integration/test_knowledge_rag_live_e2e.py`) | Full integration suite + `test_monetization_integration.py` | **94 passed**, 6 skipped, 0 failed | Isolated `shanaya-qa-integration` Docker Compose (PostgreSQL + Redis, `0039_monetization_control_center`), torn down after run | 6 skipped are pre-existing (`5` legacy GGUF `RuntimeProfile` + `1` `test_disposable_migration_database.py` opt-in) |
| Live RAG E2E (`test_knowledge_rag_live_e2e.py::test_live_rag_full_pipeline_with_real_components`) | Real embedding worker RAG pipeline | **1 blocked** | Local host | Missing local `Qwen3-Embedding-0.6B` weights (`SHANAYA_MODEL_DIR` / `model.safetensors`) for loopback port `19102` |
| Frontend TypeScript & Vitest (`npm run typecheck && npm test`) | Full frontend typecheck + `tests/monetization-banner.test.tsx` + existing Vitest suite | **0 TS errors**, **67 passed** (`14` test files) | Local Node/Vitest | All suites green |
| Playwright Admin Browser Verification | `/admin/login` MFA -> `/admin/monetization` (desktop `1440x900` & mobile `390x844`) + `/offers` | **Passed** (`0` page errors) | Local `http://127.0.0.1:3010` & `http://127.0.0.1:8010` | Verified `Access & Monetization Control Center`, `Shanaya Launch Week — 7 Days Free` draft, `desktopOverflow: false`, `mobileOverflow: false` |
| Local API Smoke Check | `GET /v1/monetization/effective` | **200 OK** | Local `http://127.0.0.1:8010` | Returned `{"campaign":null,"features":{...}}` |
