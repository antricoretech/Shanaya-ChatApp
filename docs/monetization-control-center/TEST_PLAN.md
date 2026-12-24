# Test Plan — Access & Monetization Control Center

## Scope

Validate the end-to-end correctness, concurrency safety, security, and non-regression of the Access & Monetization Control Center across backend, database, frontend, and admin UI.

## Test Layers

1. **Backend Unit Tests (`apps/api/tests/unit/test_monetization_control_center.py` + existing unit suite):**
   - Scheduling transitions (`F01`–`F04`, `F09`), audience segmentation, `daily`/`weekly`/`campaign_lifetime` window math, RBAC (`content_editor` read-only vs admin mutation), and positive integer limit validation (`<= 1_000_000`).
2. **Backend Integration Tests (`apps/api/tests/integration/test_monetization_integration.py` + full integration suite):**
   - Isolated PostgreSQL + Redis (`shanaya-qa-integration` Docker Compose stack, migrated to `0039_monetization_control_center`).
   - Chat & image quota reservation, commit, exhaustion fallback to `original_pricing`, failure release/refund, and in-flight campaign expiry.
   - Moments photos/videos & Content Packs distinct-resource gating, reopen idempotency, and verification that zero permanent `MediaUnlock` or `ContentPackUnlock` rows are created.
   - Concurrency stress tests at `1`, `5`, `10`, and `20` parallel requests.
3. **Frontend TypeScript & Vitest (`npm run typecheck && npm test`):**
   - `tests/monetization-banner.test.tsx` and full frontend component/client suite.
4. **Playwright Admin Browser Verification:**
   - Authenticated admin MFA login -> `/admin/monetization` on desktop (`1440x900`) and mobile (`390x844`), verifying `Access & Monetization Control Center`, seeded `Shanaya Launch Week — 7 Days Free` draft, zero horizontal overflow, and `/offers` render.
