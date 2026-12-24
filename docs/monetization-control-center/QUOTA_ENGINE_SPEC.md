# Quota Engine Specification

## Module

`apps/api/src/shanaya_api/monetization/quotas.py`

## Constants & Bounds

- `ALL_FEATURES`: `shanaya_chat`, `ai_image_requests`, `moments_photos`, `moments_videos`, `content_packs`
- `MAX_QUOTA_LIMIT = 1_000_000` (positive integer validation; prevents overflow/arithmetic abuse)

## Quota Periods (`compute_quota_window`)

1. **`campaign_lifetime`:** One window spanning the campaign's active lifetime per user.
2. **`daily`:** Resets at `00:00:00` each calendar day in the campaign timezone (`Asia/Kolkata` default).
3. **`weekly`:** Resets every 7-day window aligned to the campaign timezone/start boundary.
4. **`unlimited`:** No quota counter consumed (`unlimited_free` mode).

## Reservation Lifecycle (Chat & Image Requests)

1. **Reserve (`reserve_promotional_quota`):**
   - Evaluates active campaign and effective feature rule.
   - For `limited_free`, locks/checks `MonetizationUsage` for `(user_id, campaign_id, feature, window_key)` and creates a `MonetizationReservation` (`status="reserved"`).
   - Idempotent on reservation key: duplicate retries do not double-count.
   - If `used + reserved >= quota_limit`, returns quota exhausted so `credits/service.py` falls back seamlessly to `original_pricing`.
2. **Commit (`commit_promotional_reservation`):**
   - On successful generation delivery, marks reservation `committed` and increments `MonetizationUsage.used_count`.
3. **Release (`release_promotional_reservation`):**
   - On failed, cancelled, or error-terminated generation, marks reservation `released` so the user's promotional quota is not burned.

## Distinct Resource Access (Moments & Content Packs)

- Handled via `check_or_grant_resource_access` in `monetization/policy.py`.
- Checks for an existing non-expired `MonetizationAccessGrant` for `(user_id, campaign_id, feature, resource_id)`.
- Reopening the same Moment or Content Pack within the eligible window reuses the existing grant without consuming additional quota.
- Grants expire with the window/campaign (`expires_at`) and never write permanent `MediaUnlock` or `ContentPackUnlock` records.
