# Deployment & Rollback Runbook — Promotional OfferWall & Popups

## 1. Feature Flags (Immediate Kill-Switch)
- `SHANAYA_PROMOTIONS_OFFERWALL_ENABLED=false` — Immediately disables `/v1/promotions/offers` (returns empty list).
- `SHANAYA_PROMOTIONS_POPUPS_ENABLED=false` — Immediately disables `/v1/promotions/popups/eligible` (returns empty list).

## 2. Database Migration & Rollback
- **Upgrade:**
  ```bash
  cd apps/api && SHANAYA_ENV_FILE=<env-file> .venv/bin/alembic upgrade 0038_promotions_offerwall_popups
  ```
- **Rollback (drops only the 3 additive promotion tables; zero impact on users, chats, wallets, or memories):**
  ```bash
  cd apps/api && SHANAYA_ENV_FILE=<env-file> .venv/bin/alembic downgrade 0037_response_issues_exports
  ```

## 3. Launch Safety
- The seeded **Shanaya Launch Celebration** (`15 Days of Free Access`) offer and popup are created in **`draft`** status and will not appear to users until explicitly published by an admin.
- Offers and popups are informational only; any future entitlement changes must be configured explicitly via `membership_subscriptions` / `credit_wallets`.
