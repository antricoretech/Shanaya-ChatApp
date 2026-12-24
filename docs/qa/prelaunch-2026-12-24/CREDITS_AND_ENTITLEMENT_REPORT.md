# Credits, Access & Launch Offer Report (TEST 04)

## Execution Method

Verified via isolated integration tests (`test_monetization_integration.py`, `test_membership.py`, `test_phase5_payments_integration.py`) against `shanaya-qa-prelaunch` PostgreSQL 17 & Redis 8, plus live local `/v1/monetization/effective` checks.

## Key Verifications

- **Wallet & Ledger Integrity:** New account initial balance, single-entry ledger debits on chargeable usage, no debit on failed generation (`refund_generation_charge`), and idempotency on retries all passed.
- **Launch Offer (`Shanaya Launch Week — 7 Days Free`):** Verified locally in `draft` status (`GET /v1/monetization/effective` returns `{"campaign": null, ...}`). Promotional popups do not grant billing entitlements; entitlements are enforced strictly server-side.
- **Payments:** `SHANAYA_BILLING_SIMULATOR_ENABLED=true` in local dev; sandbox checkout, signed webhook verification, duplicate callback deduplication, and failed payment handling passed in `test_phase5_payments_integration.py`. Live real-money payments were **NOT ACTIVATED** and **NOT EXECUTED**.
