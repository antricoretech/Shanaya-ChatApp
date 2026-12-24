# Test Case Matrix

| ID | Area | Scenario | Verification Layer | Status |
|---|---|---|---|---|
| MON-U01 | Scheduling | Fixed window boundaries (`starts_at` inclusive, `ends_at` exclusive) & `F01`–`F04`, `F09` | Backend Unit (`test_monetization_control_center.py`) | Passed |
| MON-U02 | Audience | `all_authenticated`, `new_users`, `existing_users`, `selected_test_users` | Backend Unit | Passed |
| MON-U03 | Quotas | `daily`, `weekly`, `campaign_lifetime` window key computation | Backend Unit | Passed |
| MON-U04 | Validation & RBAC | Positive integer quota bounds (`MAX_QUOTA_LIMIT = 1_000_000`), `monetization:read` RBAC | Backend Unit | Passed |
| MON-I01 | Chat & Image Quotas | `limited_free` reserve -> commit -> exhaustion fallback to `original_pricing` | Backend Integration (`test_monetization_integration.py`) | Passed |
| MON-I02 | Failure Release | Failed generation calls `refund_generation_charge` / releases reservation cleanly | Backend Integration | Passed |
| MON-I03 | In-Flight Expiry | Campaign ending mid-flight does not double-charge or corrupt state | Backend Integration | Passed |
| MON-I04 | Moments & Packs | Distinct resource counting, reopen idempotency, zero permanent `MediaUnlock`/`ContentPackUnlock` | Backend Integration | Passed |
| MON-I05 | Concurrency | Parallel quota requests at `1`, `5`, `10`, `20` concurrency maintain exact quota ceiling | Backend Integration | Passed |
| MON-F01 | User UI Banner | `MonetizationStatusBanner` rendering across states | Frontend Vitest (`tests/monetization-banner.test.tsx`) | Passed |
| MON-E01 | Admin Console | `/admin/monetization` MFA login, draft card visibility, desktop & mobile (`390x844`) layout | Playwright Browser E2E | Passed (0 page errors, no overflow) |
| REG-01 | Full Backend Unit | Existing + new unit tests (`pytest -q tests/unit/`) | Backend Unit | Passed (1051 passed) |
| REG-02 | Full Integration | Existing + new integration tests (`--ignore=test_knowledge_rag_live_e2e.py`) | Backend Integration | Passed (94 passed, 6 pre-existing skipped) |
| REG-03 | Live RAG E2E | `test_knowledge_rag_live_e2e.py::test_live_rag_full_pipeline_with_real_components` | Backend Integration | Blocked (missing local `Qwen3-Embedding-0.6B` weights for port `19102`) |
