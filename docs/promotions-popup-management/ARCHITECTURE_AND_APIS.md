# Promotional OfferWall & Popup Management — Architecture & APIs

## 1. Overview
The Promotional OfferWall and Popup Management System provides informational offer showcases and targeted popup announcements without altering wallet credits, membership entitlements, or task-based rewards.

## 2. Database Schema (`0038_promotions_offerwall_popups`)
- **`promotional_offers`:** Stores OfferWall campaigns (`slug`, `title`, `description`, `badge_text`, `cta_label`, `cta_url`, `creative_media_key`, `status` [`draft | scheduled | published | paused | archived`], `audience`, `page_targets` JSONB, `priority`, `display_order`, `starts_at`, `ends_at`).
- **`promotional_popups`:** Stores popup configurations (`offer_id` nullable FK, `name`, `title`, `description`, `cta_label`, `cta_url`, `secondary_cta_label`, `secondary_cta_url`, `close_label`, `desktop_media_key`, `mobile_media_key`, `page_targets` JSONB, `audience`, `device_target`, `display_trigger`, `delay_seconds`, `frequency` [`once_per_campaign | once_per_session | daily | every_visit`], `status` [`draft | active | paused | expired`], `priority`, `starts_at`, `ends_at`).
- **`promotion_analytics_events`:** Stores privacy-safe analytics (`entity_type`, `entity_id`, `event_type` [`impression | click | dismiss`], `viewer_key_hash` SHA-256, `is_authenticated`, `device_type`, `page_path`, `created_at`). Zero private chat content or raw PII is stored.

## 3. Backend APIs
### Admin (`/v1/admin/promotions/*`, RBAC: `promotions:read` / `promotions:write` + CSRF + `AdminAuditLog`)
- `GET/POST /v1/admin/promotions/offers`, `PATCH/DELETE /v1/admin/promotions/offers/{id}`, `POST /v1/admin/promotions/offers/{id}/duplicate`
- `GET/POST /v1/admin/promotions/popups`, `PATCH/DELETE /v1/admin/promotions/popups/{id}`, `POST /v1/admin/promotions/popups/{id}/duplicate`
- `POST /v1/admin/promotions/media/upload` (PNG/JPG/JPEG/WEBP, `<= 10 MB`, saved under `<media_root>/promotions/`)
- `GET /v1/admin/promotions/analytics` (totals, unique viewers, CTR, device & page breakdowns)

### Public / User (`/v1/promotions/*`)
- `GET /v1/promotions/offers?page=/offers` (respects `promotions_offerwall_enabled`, schedule, audience, page targets)
- `GET /v1/promotions/popups/eligible?page=/home&device=desktop` (respects `promotions_popups_enabled`, schedule, audience, page & device targets, sorted by `priority` ASC)
- `POST /v1/promotions/events` (rate-limited `120/60s`)
- `GET /v1/promotions/media/{filename}` (path-traversal protected `FileResponse`)

## 4. Seeded Unpublished Draft Campaign
- **Campaign:** `Shanaya Launch Celebration` (`status="draft"`)
- **Title:** `15 Days of Free Access`
- **Description:** `Celebrate Shanaya's launch with a special limited-time offer.`
- **CTA:** `Explore Shanaya`
- **Safety:** Both the OfferWall card and linked Popup are seeded as `draft` and do not modify credit charging or membership entitlements.
