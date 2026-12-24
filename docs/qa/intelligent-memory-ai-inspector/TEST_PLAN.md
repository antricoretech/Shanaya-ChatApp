# Test Plan — Intelligent Memory Manager & AI Inspector

## 1. Scope & Environment
- **Target Repository:** `antricoretech/Shanaya-ChatApp` (`feature/shanaya-v2`, HEAD `64229cab88474b0cc3a6384231af758a9aae23af`)
- **Local Web App:** `http://127.0.0.1:3010` (`next-server` v15.5.29)
- **Local Backend:** `http://127.0.0.1:8010` (`uvicorn shanaya_api.main:create_app`)
- **Database Head:** `0037_response_issues_exports (head)`
- **Redis:** Connected (`ping: True`)
- **Active LLM Provider/Model:** `cloud_api` / `qwen/qwen3.8-27b`
- **Runtime Versions:** Python `3.12.16`, Node.js `v24.17.0`, npm `11.13.0`, Playwright `1.65.0`

## 2. Test Strategy (Parts 1–15)
1. **Baseline & Source Audit (Part 1):** Verify existence of all 11 source modules, runtime environment health, and run existing backend (`pytest`) and frontend (`npm run typecheck && npm test`) suites prior to QA test execution.
2. **Long-Conversation Quality (Part 2):** 12 synthetic 30-turn scenarios (`LC-01` through `LC-12`, 360+ user turns) across English, Hinglish, Hindi, Multilingual, and Adult Intimacy modes, plus a live-model Groq `qwen/qwen3.8-27b` evaluation subset.
3. **Long-Term & Short-Term Memory (Parts 3–5):** Verify `MEM-L01` through `MEM-L15`, 10 date-anchored short-term event scenarios with controllable clocks, boundary expiry checks, returning-user isolation, and consent revocation.
4. **Mode Regression (Part 6):** Validate Romantic, Sensual Romance, and Adult Intimacy mode continuity with memory enabled vs. disabled.
5. **Automatic Refusal & Issue Detection + Lifecycle (Parts 7–8):** Deterministic fixture precision/recall evaluation and `ResponseIssue` lifecycle, deduplication, and signature isolation.
6. **Conversation Export & ZIP Diagnostic Bundles (Part 9):** Validate JSON, TXT, CSV, Markdown, and 7-file ZIP bundle integrity, PII redaction, and CSV formula injection protection.
7. **Admin AI Inspector UI (Part 10):** Playwright E2E testing across `/admin/login`, `/admin`, and `/admin/ai-inspector` (tabs, keyboard focus, mobile/tablet/desktop responsiveness, screenshot evidence).
8. **RBAC, Security & Performance (Parts 11–12):** Role permission boundaries, unauthenticated `401` enforcement, concurrency benchmarking (`1, 5, 10, 20` concurrent chats), and transient DB fault injection.
9. **Migrations & Release Readiness (Parts 13–15):** Verify `0036_intelligent_memory` and `0037_response_issues_exports` revision chain, `upgrade`/`downgrade` callables, and final Go/No-Go assessment.

## 3. Non-Negotiable Constraints Followed
- Zero production modifications, commits, or deployments.
- Synthetic test accounts, conversations, and memories only.
- Implementation code was **not** silently patched during QA; genuine defects are logged in `BUG_REGISTER.md`.
