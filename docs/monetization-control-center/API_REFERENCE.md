# API Reference — Access & Monetization Control Center

## Public / Authenticated User Endpoint

### `GET /v1/monetization/effective`
- **Router:** `apps/api/src/shanaya_api/api/v1/monetization.py`
- **Purpose:** Returns the caller's effective campaign summary and per-feature access state (`campaign`, `features`).
- **Unauthenticated / No Active Campaign:** Returns `{"campaign": null, "features": {...}}` with `original_pricing` defaults.

## Admin Endpoints

**Router:** `apps/api/src/shanaya_api/api/v1/admin/monetization.py`  
**RBAC:** Requires authenticated Admin Operator session. `monetization:read` granted to `content_editor` and higher; write/lifecycle mutations require elevated admin permissions and CSRF validation.

### `GET /v1/admin/monetization/overview`
- Returns current effective monetization status, active/scheduled/draft campaigns, promotional usage metrics, waived credits summary, and audit context.

### `POST /v1/admin/monetization/campaigns`
- Creates a new campaign with validated duration model, audience rules, and explicit per-feature `MonetizationFeatureRule` configuration.

### `POST /v1/admin/monetization/campaigns/{campaign_id}/activate`
- Atomically activates a campaign.

### `POST /v1/admin/monetization/campaigns/{campaign_id}/schedule`
- Schedules a campaign for future activation within its configured start/end window.

### `POST /v1/admin/monetization/campaigns/{campaign_id}/pause`
- Pauses an active campaign.

### `POST /v1/admin/monetization/campaigns/{campaign_id}/resume`
- Resumes a paused campaign.

### `POST /v1/admin/monetization/campaigns/{campaign_id}/cancel`
- Cancels a campaign permanently.

### `POST /v1/admin/monetization/restore-original`
- Emergency restoration endpoint: halts active promotional overrides and restores `original_pricing` across all features.
