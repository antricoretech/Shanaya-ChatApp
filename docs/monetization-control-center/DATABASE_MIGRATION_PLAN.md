# Database Migration Plan — `0039_monetization_control_center`

## Revision Chain

- **Revision:** `0039_monetization_control_center`
- **Down Revision:** `0038_promotions_offerwall_popups`
- **Migration File:** `apps/api/migrations/versions/0039_monetization_control_center.py`
- **Backward Compatibility:** Strictly additive (`CREATE TABLE` / indexes only). Zero destructive alterations to `credit_wallets`, `credit_ledger_entries`, `membership_subscriptions`, `media_unlocks`, or `content_pack_unlocks`.

## New Tables (`apps/api/src/shanaya_api/db/models.py`)

1. **`monetization_campaigns` (`MonetizationCampaign`):**
   - Stores campaign metadata, status (`draft`, `scheduled`, `active`, `paused`, `expired`, `cancelled`, `archived`), duration model, timezone-aware `starts_at` / `ends_at`, audience target configuration, and version/audit timestamps.
2. **`monetization_feature_rules` (`MonetizationFeatureRule`):**
   - Per-campaign, per-feature access mode (`original_pricing`, `unlimited_free`, `limited_free`, `feature_disabled`), `quota_limit`, and `quota_period`.
3. **`monetization_usages` (`MonetizationUsage`):**
   - Tracks per-user, per-campaign, per-feature, per-window usage counters (`used_count`, `reserved_count`).
4. **`monetization_access_grants` (`MonetizationAccessGrant`):**
   - Time-bounded promotional access grants for distinct Moments and Content Packs, preventing duplicate quota deductions during the active window without writing permanent unlocks.
5. **`monetization_reservations` (`MonetizationReservation`):**
   - Idempotent pre-generation reservations (`reserved`, `committed`, `released`) ensuring failed requests do not burn promotional quota.

## Local Verification

- Executed `alembic upgrade head` in local environment: `alembic current` verified at `0039_monetization_control_center (head)`.
- Seeded unpublished `draft` campaign `Shanaya Launch Week — 7 Days Free` (`2026-12-25 00:00 IST` to `2027-01-01 00:00 IST`, exclusive).
