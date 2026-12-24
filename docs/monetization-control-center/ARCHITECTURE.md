# Access & Monetization Control Center — Architecture

## Overview

The Access & Monetization Control Center is a **non-destructive override layer** built on top of Shanaya's existing credit wallet, subscription/membership allowances, media unlocks, and content pack systems.

It allows administrators to dynamically control feature pricing and promotional access (`original_pricing`, `unlimited_free`, `limited_free`, `feature_disabled`) via scheduled or active campaigns without altering, deleting, or resetting underlying user balances, ledger entries, or permanent unlocks.

## Design Principles

1. **Non-Destructive Override Layer:** Existing `CreditWallet`, `CreditLedgerEntry`, `MembershipSubscription`, `MediaUnlock`, and `ContentPackUnlock` tables remain untouched. When a promotional campaign expires, pauses, or is cancelled—or when a user exhausts a `limited_free` quota—existing monetization rules resume immediately.
2. **Server-Side Authority:** No browser-supplied price, user ID, entitlement, or remaining quota is trusted. All decisions are evaluated server-side in `apps/api/src/shanaya_api/monetization/policy.py` and `quotas.py`.
3. **Atomic Quota Reservation & Idempotency:** Promotional chat and image requests reserve quota atomically using `MonetizationReservation` + `MonetizationUsage` inside the database transaction, keyed by idempotent request/generation IDs. Failed generations release reservations without burning quota.
4. **Temporary Promotional Access (No Permanent Grants):** Moments and Content Packs accessed under a promotional campaign create time-bounded `MonetizationAccessGrant` records (`expires_at` aligned to the quota window or campaign end), never permanent `MediaUnlock` or `ContentPackUnlock` rows.
5. **Graceful Degradation & Instant Recovery:** An atomic `/v1/admin/monetization/restore-original` endpoint pauses/cancels any active override and returns all features to `original_pricing`.

## Backend Modules

- `apps/api/src/shanaya_api/db/models.py`:
  - `MonetizationCampaign`
  - `MonetizationFeatureRule`
  - `MonetizationUsage`
  - `MonetizationAccessGrant`
  - `MonetizationReservation`
- `apps/api/src/shanaya_api/monetization/quotas.py`:
  - Feature constants (`ALL_FEATURES`), quota cap (`MAX_QUOTA_LIMIT = 1_000_000`), window calculation (`compute_quota_window`), `reserve_promotional_quota`, `commit_promotional_reservation`, `release_promotional_reservation`.
- `apps/api/src/shanaya_api/monetization/policy.py`:
  - `EffectiveAccessDecision`, `is_campaign_active_for_user`, `resolve_effective_access`, `resolve_all_features_for_user`, `check_or_grant_resource_access`, `get_promo_granted_resource_ids`.
- `apps/api/src/shanaya_api/credits/service.py`:
  - Integrates promotional overrides into `authorize_and_reserve_turn`, `finalize_turn_charge`, and `refund_generation_charge`.
- `apps/api/src/shanaya_api/api/v1/catalog.py`:
  - Enforces promotional access and blur/full-asset gating in `list_media`, `_viewer_media_flags`, and `media_asset` (`variant=full`).
- `apps/api/src/shanaya_api/api/v1/credits.py`:
  - Enforces promotional access in `list_content_packs` and `unlock_content_pack`.
- `apps/api/src/shanaya_api/api/v1/admin/monetization.py`:
  - Admin CRUD, lifecycle transitions, overview telemetry, and emergency restore.
- `apps/api/src/shanaya_api/api/v1/monetization.py`:
  - User-facing `/v1/monetization/effective` endpoint.

## Frontend Modules

- `app/admin/monetization/page.tsx`: Admin Control Center (`/admin/monetization`), KPI strip, active campaign feature matrix, draft/scheduled/historical campaigns, `New Campaign` modal, and `Emergency Restore Original Pricing` action.
- `app/admin/layout.tsx`: Navigation link for `Access & Monetization`.
- `app/components/monetization/MonetizationStatusBanner.tsx`: User-facing promotional banner mounted in `app/components/account/AccountChat.tsx` and `app/offers/page.tsx`.
