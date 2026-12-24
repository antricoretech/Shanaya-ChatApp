# Feature Access Matrix

## Supported Features

| Feature Key | Label | Integration Point | Notes |
|---|---|---|---|
| `shanaya_chat` | Shanaya Chat | `credits/service.py` (`authorize_and_reserve_turn`, `finalize_turn_charge`, `refund_generation_charge`) | Counts successful billable turns; failed turns release reservation |
| `ai_image_requests` | AI Image Requests | `credits/service.py` | Counts successful delivered image requests; failed generations release reservation |
| `moments_photos` | Premium Moments Photos | `api/v1/catalog.py` (`list_media`, `_viewer_media_flags`, `media_asset`) | Counts distinct photo IDs per quota window; full-resolution asset gated server-side |
| `moments_videos` | Premium Moments Videos | `api/v1/catalog.py` (`list_media`, `_viewer_media_flags`, `media_asset`) | Independent rule & quota from photos |
| `content_packs` | Content Packs | `api/v1/credits.py` (`list_content_packs`, `unlock_content_pack`) | Counts distinct packs per quota window; never writes permanent `ContentPackUnlock` |

## Access Modes

| Mode | Behavior |
|---|---|
| `original_pricing` | Existing credit wallet, subscription/membership allowances, and unlock rules apply unchanged. |
| `unlimited_free` | Zero credit deduction and no promotional quota consumption. |
| `limited_free` | Free up to `quota_limit` (`1` to `1,000,000`) within the configured `quota_period`; reverts to `original_pricing` once exhausted. |
| `feature_disabled` | Operational block; returns access-denied response regardless of wallet balance. |

## Global Presets

- **Preset A — Everything Free:** Sets all 5 features to `unlimited_free`.
- **Preset B — Original Pricing:** Sets all 5 features to `original_pricing`.
- **Preset C — Custom Feature Access:** Independent per-feature mode, quota limit, and quota period persisted as explicit `MonetizationFeatureRule` rows.
