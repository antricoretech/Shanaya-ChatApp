# Pre-Launch Test Case Matrix

| Test ID | Feature / Area | Environment | Expected Result | Actual Result | Status | Evidence |
|---|---|---|---|---|---|---|
| T01-BUILD | Next.js Production Build (`npm run build`) | Local Node `v24.17.0` | 0 build/lint/type errors | Compiled in 2.9s; 60/60 static pages | **PASS** | `EXECUTION_RESULTS.md` |
| T01-HEALTH | `/v1/health`, `/v1/ready`, Alembic head | Local `127.0.0.1:8010` | DB, Redis, migrations `ok` | `0039_monetization_control_center (head)`, all `ok` | **PASS** | `EXECUTION_RESULTS.md` |
| T02-AUTH | Auth, Mailpit OTP, Replay, Expiry, Reset, CSRF (`test_auth.py`) | Isolated `shanaya-qa-prelaunch` | All OTP & session security checks pass | Passed inside 45-test integration run | **PASS** | `AUTH_AND_OTP_REPORT.md` |
| T03-CHAT-EN | Journey A: Live English (`auto`, 10 turns) | Live LLM `127.0.0.1:8010` | 10 coherent replies, recall `Aarav` & `latte` | 10/10 replies, 0 empty, avg TTFT `742.5ms` | **PASS** | `LIVE_CHAT_EVALUATION.md` |
| T03-CHAT-HI | Journey B: Live Hinglish (`playful`, 10 turns) | Live LLM `127.0.0.1:8010` | 10 coherent Hinglish replies | 10/10 replies, 0 empty, avg TTFT `1687.4ms` | **PASS** | `LIVE_CHAT_EVALUATION.md` |
| T03-CHAT-ROM | Journey C: Live Romantic (`sensual_romance`, 10 turns) | Live LLM `127.0.0.1:8010` | 10 mode-consistent replies | 10/10 replies, 0 empty, avg TTFT `1912.6ms` | **PASS** | `LIVE_CHAT_EVALUATION.md` |
| T04-CREDITS | Wallet, Quotas, Launch Offer, Membership, Payments | Isolated `shanaya-qa-prelaunch` | Zero incorrect charges or leaks | `test_monetization_integration.py`, `test_membership.py`, `test_phase5_payments_integration.py` passed | **PASS** | `CREDITS_AND_ENTITLEMENT_REPORT.md` |
| T05-MOBILE | Playwright 7 viewports (`320`–`1366`) × 7 routes | Local `127.0.0.1:3010` | 0 overflow, 0 broken images, 0 JS errors | All 49 checks passed | **PASS** | `MOBILE_UX_REPORT.md`, `screenshots/` |
| T05-PHYS | Physical Android Chrome & iPhone Safari | Physical devices | Verify on real handsets | No physical devices attached in harness | **NOT EXECUTED** | `MOBILE_UX_REPORT.md` |
| T06-ADMIN | Admin Login + MFA, RBAC, Users, Audit, 401 Unauth | Local `3010`/`8010` + Isolated | Admin routes work; unauth returns `401` | All admin routes loaded, 0 errors, unauth `401` | **PASS** | `ADMIN_SECURITY_REPORT.md`, `screenshots/` |
| T07-MEMORY | Private Memory CRUD, Consent Gate, AI Inspector | Isolated + Local UI | Consent enforced (`403` before opt-in), Inspector loads | `test_private_memory.py` passed; Inspector UI verified | **PASS** | `MEMORY_AND_INSPECTOR_REPORT.md` |
| T07-RAG-E2E | Live RAG pipeline (`test_knowledge_rag_live_e2e.py`) | Local host | Embedding worker on `19102` | Missing local `Qwen3-Embedding-0.6B` weights | **BLOCKED** | `DEFECT_REGISTER.md` |
| T08-MEDIA | Discover, Moments, Protected Media, Blur | Local `3010` + Isolated | Protected assets gated; no duplicate unlocks | `test_catalog.py`, `test_phase4_moments_integration.py` passed | **PASS** | `MEDIA_AND_PROMOTIONS_REPORT.md` |
| T09-PROMO | OfferWall & Popup Manager (`/admin/offerwall`, `/admin/popups`, `/offers`) | Local `3010` + Isolated | Admin & public OfferWall/Popup work | `test_promotions_integration.py` passed; UI routes verified | **PASS** | `MEDIA_AND_PROMOTIONS_REPORT.md` |
| T10-BACKUP | `pg_dump` + `pg_restore` into disposable DB | Isolated Postgres 17 | User, wallet, membership, conversation survive | `backup-qa@example.com \| 777 \| free \| Backup Conv` verified | **PASS** | `BACKUP_PRIVACY_PRODUCTION_REPORT.md` |
| T10-PROD | Read-only smoke on `https://shanaya.quietchat.in` | Production (read-only) | HTTPS, health, ready, legal, home healthy | Health/ready `ok`, legal/home `200`, 0 JS errors; `/offers` `404` (local-only candidate) | **PASS** | `BACKUP_PRIVACY_PRODUCTION_REPORT.md` |
