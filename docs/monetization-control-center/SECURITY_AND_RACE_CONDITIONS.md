# Security & Race Conditions Analysis

## Threat Mitigations

1. **Client-Side Trust Prohibition:**
   - All promotional access checks (`resolve_effective_access`, `check_or_grant_resource_access`, `reserve_promotional_quota`) execute server-side using the authenticated `user_id` from session state. Client-supplied pricing, quotas, or entitlement flags are ignored.
2. **Media & Full-Asset Enforcement:**
   - `apps/api/src/shanaya_api/api/v1/catalog.py` enforces promotional/paid entitlement on `media_asset` (`variant=full`) so direct asset URL requests cannot bypass blurred preview restrictions.
3. **Permanent Unlock Isolation:**
   - Promotional Moments and Content Pack access creates temporary `MonetizationAccessGrant` records only. Permanent `MediaUnlock` and `ContentPackUnlock` tables are never written during promotional access.
4. **Admin RBAC & CSRF:**
   - `content_editor` is restricted to `monetization:read` (`apps/api/src/shanaya_api/auth/admin_security.py`). Campaign creation, activation, pause, resume, cancel, and emergency restore require higher admin privileges and valid MFA/CSRF-protected admin sessions.
5. **Quota Bounds Validation:**
   - Quota limits are strictly validated as positive integers capped at `MAX_QUOTA_LIMIT = 1_000_000`.

## Concurrency & Race Condition Controls

- **Atomic Reservation (`reserve_promotional_quota`):** Uses transactional locking/checks against `MonetizationUsage` and `MonetizationReservation` so concurrent requests cannot exceed `quota_limit`.
- **Idempotency Keys:** Duplicate retries with the same generation/request ID reuse the existing reservation without double-counting.
- **Verified Under Load:** Tested in `test_monetization_integration.py` against real PostgreSQL at `1`, `5`, `10`, and `20` concurrent workers with zero quota overruns.
