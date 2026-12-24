# Regression Comparison Report (Final)

| Suite | Initial QA Baseline | Final Post-Remediation | Delta |
|---|---|---|---|
| Backend Unit (`pytest -q tests/unit/`) | `1009 passed, 1 failed` (`BUG-005`) | **`1043 passed, 0 failed`** | `+34` passing, `0` failures |
| Backend Integration (`tests/integration/` excl. blocked `test_knowledge_rag_live_e2e.py`) | `42 passed, 45 failed, 6 skipped` | **`87 passed, 0 failed, 6 skipped`** | **`+45` passing, `0` failures** |
| Real PostgreSQL & Redis (`shanaya_test`) | Not run | **`9/9` passed** | Verified against real DB/Redis |
| Frontend (`npm run typecheck && npm test`) | `0 TS errors, 62/62 passed` | **`0 TS errors, 62/62 passed`** | No regressions |
| Playwright Admin E2E (`qa_admin_e2e.mjs`) | `7 passed, 0 failed` | **`7 passed, 0 failed`** | No regressions |
