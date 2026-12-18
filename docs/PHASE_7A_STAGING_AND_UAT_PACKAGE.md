# Shanaya V2.0 — Phase 7A Staging Preparation & Owner UAT Package

**Branch:** `feature/shanaya-v2`  
**Baseline Commit:** `4482e68c0745f22b364d83f45c945c7b5c710178` (Phase 6)  
**Target Environment:** Protected Staging Only (No production deploy, no live payments, no `main` merge)

---

## 1. Staging Architecture & Provisioning Plan (Awaiting Owner Approval for DNS / Infra)

Existing deployment uses PM2 (`shanaya` Next.js frontend + `shanaya-api` FastAPI Uvicorn on `127.0.0.1:8010`) behind a reverse proxy with PostgreSQL (`pgvector`), Redis, and private media storage.

To avoid touching production data or DNS without approval, staging will be provisioned as an isolated environment:

| Component | Staging Requirement | Isolation & Security Controls |
| --- | --- | --- |
| **Proposed Staging URL** | e.g., `https://staging-shanaya.quietchat.in` (requires owner DNS approval) | TLS/HTTPS termination; `X-Robots-Tag: noindex, nofollow` and `robots.txt` `Disallow: /` to block search indexing. |
| **Access Control** | IP allowlist or HTTP Basic Auth / VPN gate at reverse proxy | Prevents public/crawler access during UAT. |
| **PostgreSQL Database** | Separate `shanaya_staging` DB (`pgvector` enabled) | **Zero production user data copied.** Seeded strictly with synthetic catalog/plans and dedicated UAT test accounts. |
| **Redis** | Separate Redis DB index or dedicated instance (`shanaya-staging-redis`) | Isolated sessions, rate limits, and worker queues. |
| **Environment & Secrets** | Separate `.env.staging` owned by deploy user | Distinct `SHANAYA_MEMORY_ENCRYPTION_KEY`, `SHANAYA_OUTBOX_KEY`, session secrets, and **sandbox-only** payment keys. |
| **Media Storage** | Isolated `staging/` prefix or local staging media directory | Keeps staging uploads separate from production media. |
| **Monitoring & Logging** | Structured JSON logs (`shanaya_api.requests`), `/v1/health` + `/v1/admin/health`, PM2 log rotation | Alerts on `5xx` spikes, DB/Redis connectivity, and webhook signature failures. |

---

## 2. Test User & Operator Setup (Secure Channel)

- **Standard Test User:** Create via `POST /v1/auth/register` or staging seed script; verify via staging Mailpit/SMTP; assign `0` or test-only credits via Admin Credits adjustment.
- **Subscribed Test User:** Assign a staging membership tier via Admin Membership or sandbox checkout for quota/allowance testing.
- **Authorized Admin Operator:** Create via `apps/api/scripts/admin_cli.py` directly on the staging host; deliver credentials via secure password manager (never committed to Git or printed in logs).

---

## 3. Device-Wise Owner UAT Checklist (Physical Devices Required)

Browser emulation passed in Phase 6/7A, but the following **must** be checked by the owner on physical hardware over staging HTTPS:

- [ ] **iPhone (iOS Safari, notched device):** Safe-area bottom padding on navigation bar, virtual keyboard pushes chat composer cleanly without hiding messages, "Add to Home Screen" opens standalone with `Shanaya` icon and theme status bar.
- [ ] **Android (Chrome):** Contextual install banner appears when eligible, installs cleanly as standalone PWA, back gesture / navigation works inside Chat, Moments viewer, and Discover.
- [ ] **iPad / Tablet (768–1024px, portrait & landscape):** Navigation rail renders cleanly, Chat split view and Discover portrait feed adapt without stretched mobile cards.
- [ ] **Desktop (1280–1920px):** Sidebar navigation, right-hand contextual rail on Home, Quiet Chat hover/focus expansion, and Discover Up Next panel render cleanly.

---

## 4. Screen-Wise Acceptance Checklist

- [ ] **Home (`/home`):** Editorial hero, mood starters, Featured Moments, Discover preview, Quiet Chat promo expansion, social links (Instagram & Facebook), and right contextual panel (desktop).
- [ ] **Chat (`/chat`):** Native-style message bubbles, streaming reply, Image Request rate display, credit/free-message counter, offline banner when disconnected, and conversation history/memory controls.
- [ ] **Discover (`/discover`):** Vertical snap feed, photo/reel/carousel switching, authenticated Like & Save persistence across refresh, Share action, and desktop keyboard navigation.
- [ ] **Moments (`/moments`, `/moments/collections/[slug]`, `/moments/search`, `/moments/library`):** Collection hero & shelves, search, My Library (Saved / Unlocked / Private Chat Photos), immersive Media Viewer, and no duplicate charge on already-unlocked items.
- [ ] **Wallet (`/credits`) & Membership (`/membership`):** Server-backed balance, active packs, plan comparison, purchase review modal, and sandbox payment flow (live payments disabled).
- [ ] **Profile (`/profile`, `/profile/appearance`) & Auth (`/sign-in`, `/register`, `/forgot-password`):** Atelier <-> Rose Midnight instant switching without reload, persistence across refresh, and `/legal/*` policy links.

---

## 5. Automated Test & Audit Evidence Summary (Phase 7A)

- **Frontend Unit Tests (`npm test`):** `12` files / `61` tests passed.
- **TypeScript (`npm run typecheck`) & OpenAPI (`npm run api:check`):** Passed.
- **Secrets Scan (`npm run security:scan`):** Passed (`0` leaks across `567` tracked files).
- **Backend Unit Tests (`pytest apps/api/tests/unit`):** `973` passed.
- **Backend Isolated Integration Tests (`apps/api/tests/integration`):**
  - `42` passed (including `test_admin_api.py`, `test_knowledge_retrieval*.py`, `test_knowledge_worker_processes.py`, `test_phase4_moments_integration.py`, `test_phase5_payments_integration.py`, `test_schema.py`, `test_services.py`).
  - `42` legacy integration tests failed due to pre-existing `signup()` fixture missing newly required registration fields (`display_name`, `password`, `terms_version`, `privacy_version`, `ai_disclosure_version`, `adult_attested`) or missing local RAG/Mailpit test expectations.
  - `5` legacy inference integration test files errored on collection (`ModuleNotFoundError: No module named 'shanaya_api.inference.profile'`).
  - `1` skipped (`test_disposable_migration_database.py` requires `SHANAYA_MIGRATION_TEST_ADMIN_URL`).
- **Playwright Multi-Viewport & Accessibility Audits:**
  - `180` viewport checks (`9` routes × `10` widths `320–1920px` × `2` themes) + `8` landscape checks (`844x390`): `0` horizontal overflow failures, `0` missing `<h1>`, `0` `5xx` errors.
  - WCAG 2.2 AA body contrast: Atelier `15.5:1`, Rose Midnight `16.55:1`; `0` images missing `alt`, `0` unlabeled buttons, `6`-stop keyboard Tab traversal verified.
- **Throttled Mobile Performance (4x CPU + Slow 4G via CDP):**
  - `/home`: LCP `236ms`, CLS `0.4276`, interaction `17ms`
  - `/chat`: LCP `440ms`, CLS `0.0302`, interaction `6ms`
  - `/discover`: LCP `572ms`, CLS `0.0491`, interaction `4ms`
  - `/moments`: LCP `600ms`, CLS `0.5937`, interaction `5ms`
  - `/credits`: LCP `15896ms`, CLS `3.8435`, interaction `13ms` (flagged for skeleton height reservation in Phase 7B polish).
- **PWA Rollback & Safety:**
  - Sending `RETIRE` to `public/sw.js` reduced active registrations from `1` to `0` and deleted all Cache Storage entries (`0` caches remaining).
  - `NEXT_PUBLIC_DISABLE_SW=true` in `PwaManager.tsx` automatically unregisters existing service workers and clears caches on client load.
- **Screenshots:** `48` screenshots across both themes and `mobile-390`, `tablet-768`, `desktop-1440` archived in `phase6-screenshots.zip`.

---

## 6. Database Migration & Backup Rehearsal Results

- **Step-by-Step Upgrade Rehearsal (`shanaya_rehearsal_v2`):** Successfully upgraded sequentially through `0025_credits_and_payments` -> `0026_user_appearance_theme` -> `0027_discover_user_interactions` -> `0028_moment_collections (head)` with zero errors.
- **Backup & Restore Rehearsal (`npm run local:backup` & `local:restore-to-disposable`):**
  - Backup created from `shanaya_local_product` (`49` public tables, head `0028_moment_collections`).
  - Restored cleanly into isolated DB `shanaya_restore_cb2d46f4e7c941ca` with verified row preservation (`56` users, `141` conversations, `1` credit_wallet, `56` memberships, `1` credit_ledger, `1` media_favorites, `1` media_unlocks, `3` moment_collections, `224` account_acknowledgements).

---

## 7. Deployment & Rollback Runbook (Staging)

### Deploy
1. Take pre-deploy DB backup (`pg_dump` / `local:backup`).
2. Pull `feature/shanaya-v2` on staging host and install dependencies.
3. Run additive migrations: `alembic upgrade head` (reaches `0028_moment_collections`).
4. Build Next.js (`npm run build`) and restart `shanaya-api` + `shanaya` via PM2.
5. Verify `/v1/health`, `/manifest.webmanifest`, `/sw.js`, and smoke-test sign-in, Chat, Discover, Moments, and Wallet.

### Rollback (Non-Destructive Preferred)
1. **Application & PWA Rollback:** Check out prior release tag/commit, set `NEXT_PUBLIC_DISABLE_SW=true` (or deploy self-retiring `sw.js` that clears caches and unregisters itself) so existing browsers retire the Phase 6 service worker cleanly, rebuild Next.js, and restart PM2.
2. **Database:** Because `0026`, `0027`, and `0028` are strictly additive, the prior application version can run against the upgraded schema without destructive `alembic downgrade`. Restore from the pre-deploy backup only if data corruption occurred.
