# Identity, Branding & Conversation Consistency Audit Plan

## Scope & Environment

- **Repository:** `antricoretech/Shanaya-ChatApp` (`feature/shanaya-v2`)
- **Local Frontend:** `http://127.0.0.1:3010`
- **Local Backend:** `http://127.0.0.1:8010`
- **Production Reference (Read-Only):** `https://shanaya.quietchat.in`

## Audit Phases

1. **Codebase & DB Content Scan:** Scan `app/`, `apps/api/src/`, `lib/`, `public/`, `docs/` (`402` files scanned) and inspect local PostgreSQL admin-managed tables (`seo_page_configs`, `email_templates`, `promotional_offers`, `monetization_campaigns`, `catalog_media`).
2. **Persona & Prompt Pipeline Audit:** Compare `shanaya.v1.8-all-modes.json` with `_build_cloud_system_prompt` in `apps/api/src/shanaya_api/generations/runner.py`.
3. **Live Model Evaluation (C01–C12):** Execute 11 live scenarios (`130` initial turns + `9` post-fix verification turns = `139` live turns) plus C11 provider pool/fallback verification (`683 passed` unit tests).
4. **Safe Remediation & Regression:** Fix confirmed defects in `generations/runner.py`, add `test_identity_consistency.py`, re-run backend unit (`1053 passed`), frontend TypeScript/Vitest (`67 passed`), and Playwright desktop/mobile E2E (`18/18` checks).
