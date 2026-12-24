# Regression Report — Access & Monetization Control Center

## Existing Systems Verified

1. **Credit Wallet & Billing (`apps/api/src/shanaya_api/credits/service.py`):**
   - Existing credit deductions, generation reservations, refunds, and subscription allowances remain intact when no promotional campaign is active (`original_pricing`).
   - Exhausting a `limited_free` quota falls back cleanly to `original_pricing` without retroactive charges.
2. **Catalog & Media Entitlements (`apps/api/src/shanaya_api/api/v1/catalog.py`):**
   - Full-resolution `media_asset` (`variant=full`) and `list_media` blur/unlock flags continue to enforce paid/subscription entitlements when no promo grant exists.
3. **Content Packs (`apps/api/src/shanaya_api/api/v1/credits.py`):**
   - `list_content_packs` and `unlock_content_pack` preserve existing permanent unlock behavior outside promotional grants.
4. **Admin & Public Frontend:**
   - `npm run typecheck` passed with 0 errors and all 67 Vitest tests passed.
   - Playwright confirmed `/admin/monetization` and `/offers` load with zero runtime page errors.
5. **Backend Unit & Integration Suites:**
   - 1051 backend unit tests passed; 94 integration tests passed (6 pre-existing skips).
