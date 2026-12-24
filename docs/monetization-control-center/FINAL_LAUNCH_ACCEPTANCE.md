# Final Monetization Launch Acceptance Report

**Date:** 2026-12-24  
**Target Module:** Access & Monetization Control Center (`0039_monetization_control_center`)  
**Recommendation:** **GO** *(Safe to deploy and activate after approval; two critical bugs discovered during acceptance testing were fixed and re-verified across all suites).*

---

## 1. Executive Summary

Final end-to-end business acceptance testing was executed against an isolated PostgreSQL + Redis + FastAPI environment (`shanaya-qa-acceptance`, migrated to `0039_monetization_control_center`) and the local Next.js + FastAPI operator console (`http://127.0.0.1:3010`, `http://127.0.0.1:8010`).

During acceptance execution, **two critical defects** were uncovered and resolved before final sign-off:
1. **`credits/service.py` (`finalize_turn_charge`):** Contained a stray duplicate promotional block referencing an undefined `is_image_request` variable, which raised `NameError` when a user exhausted a `limited_free` quota and transitioned back to `purchased_credits`. **Fixed** and re-verified.
2. **`api/v1/catalog.py` (`media_asset`):** Opened `sessions()` without `db.begin()`, causing `check_or_grant_resource_access(..., consume_if_needed=True)` on `GET /v1/media/{id}/asset?variant=full` to roll back `MonetizationUsage` and `MonetizationAccessGrant` when serving full-resolution media. **Fixed** (`async with ... sessions() as db, db.begin():`) and re-verified.

After both fixes, all unit, isolated integration, TypeScript/Vitest, and Playwright Admin UI acceptance checks passed.

---

## 2. Scenario Results & Evidence

### Scenario 1 — Everything Free (Zero Credits, Free Plan)
- **Setup:** Synthetic user with `wallet_balance = 0`, `free_messages_used = 0`, `plan_code = "free"`, and an active `everything_free` campaign in isolated Postgres/Redis.
- **Verified Authorizations:**
  - Chat turn: `("chat_message", "promotional_unlimited_free", 0)`
  - Image request turn: `("image_request", "promotional_unlimited_free", 0)`
  - Full-resolution Moment photo (`GET /v1/media/{id}/asset?variant=full`): `200 OK`, `Cache-Control: no-store`
  - Full-resolution Moment video (`GET /v1/media/{id}/asset?variant=full`): `200 OK`
  - Premium Content Pack (`POST /v1/credits/content-packs/{id}/unlock`): `201 Created`
- **Accounting Assertion:**
  - Before: `wallet_balance = 0`, `free_messages_used = 0`, `ledger_count = 0`, `permanent_media_unlocks = 0`, `permanent_pack_unlocks = 0`
  - After: `wallet_balance = 0`, `free_messages_used = 0`, `ledger_count = 0`, `permanent_media_unlocks = 0`, `permanent_pack_unlocks = 0`, `promo_usage = {"chat": 1, "image_requests": 1}`

### Scenario 2 — Limited Free (`chat=2`, `image_requests=1`, `moments_photos=1`, `moments_videos=1`, `content_packs=1`)
- **Failed & Repeated Chat Requests:** Failed chat turn released via `refund_generation_charge` without consuming quota; idempotent repeat with identical `generation_id` consumed slot `1/2` once.
- **Concurrent Boundary Test (5 parallel chat requests with 1/2 slots remaining):** Exactly `1` request used `promotional_limited_free` and `4` fell back to `purchased_credits` (`promo_hits = 1, paid_hits = 4`).
- **Image Exhaustion:** 1st image used `promotional_limited_free`, 2nd fell back to `purchased_credits`.
- **Moments & Content Packs:**
  - Photo 1 initial (`200`), Photo 1 reopen (`200`, 0 extra quota), Photo 2 (`403`)
  - Video 1 (`200`), Video 2 (`403`)
  - Content Pack 1 (`201`, promo grant), Content Pack 2 (`201`, paid `50` credits from wallet)
- **Accounting Assertion:**
  - Before: `wallet_balance = 100`, `ledger_count = 0`, `permanent_media_unlocks = 0`, `permanent_pack_unlocks = 0`
  - After: `wallet_balance = 41` (`50` pack2 + `4` chat turns + `1` image turn = `59` credits), `ledger_count = 6`, `permanent_media_unlocks = 0`, `permanent_pack_unlocks = 1`, `promo_usage = {"chat": 2, "image_requests": 1, "moments_photos": 1, "moments_videos": 1, "content_packs": 1}`

### Scenario 3 — Admin UI Modifications & RBAC (`/admin/monetization`)
Executed via Playwright against `http://127.0.0.1:3010/admin/monetization` using a disposable campaign (`QA Acceptance Disposable Campaign`), leaving `Shanaya Launch Week — 7 Days Free` untouched in `draft`:
- **Unauthorized Rejection:** `content_editor` (`qa-accept-editor@shanaya.local`) `POST /api/v1/admin/monetization/restore-original` returned **`403 Forbidden`**.
- **Super Admin UI Flows (`0` page errors):**
  - Created draft -> Activated (`Active Campaign: QA Acceptance Disposable Campaign`)
  - Edited `everything_free` -> `custom` (`limited_free`, limit `5`, `campaign_lifetime`)
  - Increased quota `5 -> 10`, decreased quota `10 -> 3`, extended `ends_at` to `2027-01-15T00:00`
  - Paused -> Resumed -> Clicked **Emergency Restore Original Pricing** -> Verified `No Active Override — Original Pricing Enforced`
  - Verified **Monetization Audit Log** displayed `monetization.emergency_restore_original`, `monetization.campaign_resumed`, `monetization.campaign_paused`, `monetization.campaign_updated`
- **Evidence Screenshot:** `docs/monetization-control-center/screenshots/admin-monetization-acceptance.png`

### Scenario 4 — Controlled Server-Time Campaign Expiry
- `starts_at - 1s`: `promotional_access = False`
- `starts_at` (exact start): `promotional_access = True`
- `ends_at - 1s`: `promotional_access = True`
- `ends_at` (exact expiry): `promotional_access = False`
- **In-flight generation** reserved before expiry and finalized after expiry: `wallet_balance = 0`, `ledger_count = 0` (no retroactive charge).

### Scenario 5 — Premium Media Security & Blur Behavior
- **Protected Media Endpoint (`GET /v1/media/{id}/asset?variant=full`):**
  - During active campaign: `200 OK`, `Cache-Control: no-store`
  - After campaign expiry: `403 Forbidden` (cache cannot bypass expired entitlement)
  - Purchased content (`MediaUnlock` row): `200 OK` even after campaign expiry
- **Frontend Blur Check (`/moments`):** Verified `68` blurred/locked elements for unauthenticated/free viewers (`docs/monetization-control-center/screenshots/moments-blur-check.png`).

### Scenario 6 — Accounting Reconciliation
- Zero unexpected wallet debits, zero permanent `MediaUnlock` or `ContentPackUnlock` rows created by promotional access, and exact parity between `MonetizationUsage.consumed_count`, `CreditWallet.balance`, and `CreditLedger` across all scenarios.

---

## 3. Full Test Suite Totals (Post-Fix)

| Suite | Executed | Passed | Failed | Skipped / Blocked |
|---|---|---|---|---|
| Isolated Backend Acceptance Script (`run_monetization_acceptance.py`) | 4 scenario groups | 4 | 0 | 0 |
| Backend Unit (`pytest -q tests/unit/`) | 1051 | 1051 | 0 | 0 |
| Backend Integration (`pytest -q tests/integration/ --ignore=test_knowledge_rag_live_e2e.py`) | 100 | 94 | 0 | 6 pre-existing skipped (`5` legacy GGUF, `1` opt-in migration) |
| Live RAG E2E (`test_knowledge_rag_live_e2e.py`) | 1 | 0 | 0 | 1 blocked (missing host `Qwen3-Embedding-0.6B` weights for port `19102`) |
| Frontend TypeScript (`npm run typecheck`) | 1 | 1 | 0 | 0 |
| Frontend Vitest (`npm test`) | 67 (14 files) | 67 | 0 | 0 |
| Playwright Admin & Media Blur E2E | 3 flows | 3 | 0 | 0 |

---

## 4. Launch Safety, Activation & Emergency Rollback

### Is the 7-Day Campaign Safe to Activate?
**Yes (GO).** `Shanaya Launch Week — 7 Days Free` (`2026-12-25 00:00 IST` to `2027-01-01 00:00 IST`, exclusive) remains in `draft` status locally and `GET /v1/monetization/effective` currently returns `{"campaign": null, ...}`.

### Exact Activation Steps (Once Approved for Production)
1. Apply migration `0039_monetization_control_center` (`alembic upgrade head`).
2. Seed or verify `Shanaya Launch Week — 7 Days Free` in `draft` status (`2026-12-25 00:00 IST` to `2027-01-01 00:00 IST`, exclusive).
3. Sign in to `/admin/monetization` as a `super_admin` (with MFA).
4. Click **Activate** (or **Schedule** for automatic start at `2026-12-25 00:00 IST`) on `Shanaya Launch Week — 7 Days Free`.
5. Confirm `GET /v1/monetization/effective` reflects the active campaign when inside the window.

### Exact Emergency Rollback Steps
1. Open `/admin/monetization` and click **Emergency Restore Original Pricing** (calls `POST /v1/admin/monetization/restore-original`).
2. Alternatively, click **Pause** or **Cancel** on the active campaign card.
3. Verify `GET /v1/monetization/effective` returns `{"campaign": null, ...}` and all features show `original`.
