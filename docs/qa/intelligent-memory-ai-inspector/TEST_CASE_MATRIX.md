# Test Case Matrix — Intelligent Memory & AI Inspector

| Area | Suite / Test ID | Coverage | Execution Method | Status |
|---|---|---|---|---|
| Part 1: Baseline Backend | `apps/api/tests/unit/` (1010 tests) | Pre-existing unit suite | `pytest -q tests/unit/` | `1009 passed, 1 failed` (pre-existing `BUG-005`) |
| Part 1: Baseline Frontend | `tests/*.test.ts(x)` (12 files, 62 tests) | TypeScript + Vitest | `npm run typecheck && npm test` | `0 TS errors, 62/62 passed` |
| Part 2: Long Conversations | `LC-01` .. `LC-12` (12 × 30 turns = 360 turns) | Coherence, recall, mode stability | `test_qa_long_conversations_and_memory.py` + Live Groq | **PASS** (16384 ctx); **FAIL** under 8192 ctx (`BUG-002`) |
| Part 3: Long-Term Memory | `MEM-L01` .. `MEM-L15` | Extraction, dedup, update, delete, isolation, encryption | `test_qa_long_conversations_and_memory.py` | **PASS** |
| Part 4: Short-Term Events | 10 date-anchored scenarios + expiry boundaries | Date normalization, retention, expiry exclusion | `test_qa_long_conversations_and_memory.py` | **FAIL** (`0/10` extracted by `_extract_short_term_events`, `BUG-001`) |
| Part 5: Returning User | User A / B / C + consent revocation | Cross-session recall, isolation, disabled gate | `test_qa_long_conversations_and_memory.py` | **PASS** |
| Part 6: Mode Regression | Romantic, Sensual, Adult Intimacy | No mode drift, no memory blocking | `test_qa_long_conversations_and_memory.py` | **PASS** |
| Part 7: Refusal Detector | 14 labeled fixtures | Precision, recall, confusion matrix | `test_qa_detector_export_security_perf.py` | **PASS** (`TP=8, TN=6, FP=0, FN=0`) |
| Part 8: Issue Lifecycle | Signature, dedup, cross-user check | `ResponseIssue` signature scoping | `test_qa_detector_export_security_perf.py` + code inspection | **FAIL** (missing `owner_id` in signature, `BUG-004`) |
| Part 9: Export & ZIP | JSON, TXT, CSV, MD, 7-file ZIP, redaction | Structure, ZIP integrity, formula injection | `test_qa_detector_export_security_perf.py` | **FAIL** (CSV `=CMD('calc')` unescaped, `BUG-003`) |
| Part 10: Admin UI E2E | Login/MFA, Dashboard, Inspector 3 tabs, responsive | Playwright Chromium headless | `qa_admin_e2e.mjs` + 5 screenshots | **PASS** |
| Part 11: RBAC & Auth | `ROLE_PERMISSIONS`, unauth `401` | Role matrix + live HTTP `401` | `pytest` + `curl` | **PASS** |
| Part 12: Perf & Faults | `1, 5, 10, 20` concurrent + DB fault injection | TTFT/latency delta, graceful degradation | `test_qa_detector_export_security_perf.py` | **PASS** |
| Part 13: Migrations | `0036_intelligent_memory` -> `0037_response_issues_exports` | Alembic head + revision chain + upgrade/downgrade | `alembic current` + `pytest` | **PASS** |
