# Rollback & Recovery Procedures

## Instant Operational Rollback (No Redeploy Required)

1. Open `/admin/monetization` in the Operator Console.
2. Click **Emergency Restore Original Pricing** (calls `POST /v1/admin/monetization/restore-original`).
3. All active promotional overrides immediately cease, and every feature reverts to `original_pricing`.

## Campaign-Level Rollback

- **Pause:** Temporarily suspends a specific active campaign via `/v1/admin/monetization/campaigns/{id}/pause`.
- **Cancel:** Permanently ends a campaign via `/v1/admin/monetization/campaigns/{id}/cancel`.

## Database Rollback

Because `0039_monetization_control_center` is purely additive (`down_revision = "0038_promotions_offerwall_popups"`):
- Existing billing tables (`credit_wallets`, `credit_ledger_entries`, `membership_subscriptions`, `media_unlocks`, `content_pack_unlocks`) are untouched.
- If a schema rollback is ever required after halting campaigns:
  ```bash
  alembic downgrade 0038_promotions_offerwall_popups
  ```

## Verification After Rollback

- `GET /v1/monetization/effective` returns `{"campaign": null, "features": {...}}` with `original_pricing` for all features.
- Existing users retain their exact pre-campaign wallet balances, subscriptions, and permanent unlocks.
