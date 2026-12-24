# Admin Operations Guide — Access & Monetization

## Accessing the Control Center

1. Sign in to the Admin Operator Console (`/admin/login`) with MFA.
2. Navigate to **Access & Monetization** (`/admin/monetization`) in the admin sidebar.

## Creating & Configuring a Campaign

1. Click **New Campaign**.
2. Enter campaign name, description, and select duration model:
   - **Fixed Window:** Explicit start and exclusive end timestamps (displayed in `Asia/Kolkata` IST by default).
   - **Registration-Based Window:** Per-user window starting from registration/eligibility.
   - **Ongoing:** Active until manually paused, cancelled, or restored.
3. Select target audience (`all_authenticated`, `new_users`, `existing_users`, `selected_test_users`, or configured segment).
4. Choose a Global Preset (**Everything Free**, **Original Pricing**, or **Custom Feature Access**) and adjust per-feature modes (`original_pricing`, `unlimited_free`, `limited_free`, `feature_disabled`), limits, and quota periods (`campaign_lifetime`, `daily`, `weekly`, `unlimited`).
5. Save as **Draft** or **Schedule** for future activation.

## Lifecycle Actions

- **Activate:** Atomically transitions a draft/scheduled/paused campaign to `active`.
- **Schedule:** Sets `scheduled` status with validated start/end timestamps.
- **Pause / Resume:** Temporarily suspends or resumes an active campaign without losing configuration.
- **Cancel:** Permanently terminates a campaign.
- **Emergency Restore Original Pricing:** Immediately halts active promotional overrides across all features and restores `original_pricing`.

## Seeded Draft Campaign (Local)

A pre-configured unpublished draft campaign is seeded in local development:

- **Name:** `Shanaya Launch Week — 7 Days Free`
- **Status:** `draft` (inactive until explicitly scheduled/activated by an admin)
- **Window:** `2026-12-25 00:00 IST` to `2027-01-01 00:00 IST` (exclusive)
