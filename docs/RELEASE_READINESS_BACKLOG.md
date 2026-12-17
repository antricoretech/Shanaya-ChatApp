# Shanaya V2.0 — Consolidated Release Readiness Backlog

**Branch:** `feature/shanaya-v2`  
**Phase Completed:** Phase 6 (Native-Feel Mobile Experience, PWA, Performance, Accessibility & Commercial Regression)  
**Production Status:** **Not Production-Ready** (Owner physical-device verification, legal entity sign-off, and payment-provider merchant approval are pending before Phase 7 UAT / live activation).

---

## 1. Release-Blocking Items (Must Be Resolved Before Live Launch)

| ID | Category | Issue Description | Severity | Affected Device / Journey | Reproduction / Verification Steps | Proposed Resolution | Current Status | Release Blocking |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **REL-01** | Legal & Entity | Legal entity name, registered business address, grievance officer details, and governing jurisdiction placeholders remain unconfirmed in public legal policies. | High | All users / `/legal/*`, `/register`, Checkout review | Open `/legal/terms`, `/legal/privacy`, `/legal/refund-policy`, `/legal/support`. | Project owner to supply final legal entity details, grievance officer email/address, and approve effective dates. | Pending Owner Input | **Yes** |
| **REL-02** | Payments & Compliance | Live payment gateway merchant accounts (Razorpay, Cashfree, PayPal) are not yet approved or activated for AI digital companion / 18+ entertainment classification. | Critical | All users / `/credits`, `/membership` checkout | See [PAYMENT_PROVIDER_READINESS.md](./PAYMENT_PROVIDER_READINESS.md). | Complete merchant KYC, submit final policy URLs, obtain written provider approval, and verify live webhook secrets in Phase 7. | Pending Merchant Approval | **Yes** |
| **REL-03** | Physical Device QA | Real physical iOS Safari (notched iPhone) and Android Chrome PWA installation, virtual keyboard resizing, and touch gesture ergonomics have only been verified in Chromium desktop/mobile emulation. | High | iOS Safari & Android Chrome mobile devices | Open app on physical iPhone (Safari) and Android (Chrome): test Add to Home Screen, keyboard-aware chat composer, Discover vertical snap, and Moments zoom viewer. | Project owner to execute physical-device UAT checklist during Phase 7 staging validation. | Pending Owner UAT | **Yes** |

---

## 2. Non-Blocking & Tracked Items (Phases 1–6)

| ID | Phase | Issue Description | Severity | Affected Device / Journey | Reproduction Steps | Proposed Resolution | Current Status | Release Blocking |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **TRK-01** | Phase 6 | `PwaManager` sign-out cache clear (`CLEAR_CACHES`) relies on active SW controller message; static `/_next/static/*` cache may remain present briefly after sign-out if `/sign-in` immediately re-fetches chunks. | Low | Browser PWA sign-out / account switching | Sign in, visit `/home`, click Sign out on `/profile`, inspect `caches.keys()`. | Safe by design: `public/sw.js` caches only immutable `/_next/static/*` assets and public icons, and never caches HTML, `/api/*`, or private user data. | Accepted (Safe) | No |
| **TRK-02** | Phase 6 | `next build` emits `ECONNREFUSED 127.0.0.1:8010` warnings during static page generation when the local FastAPI server is not running during build time. | Low | Build environment | Run `npm run build` without FastAPI running on port `8010`. | Pre-rendered fallback pages render cleanly and hydrate client-side; in CI/staging, either start API during build or keep graceful static fallbacks. | Known / Non-blocking | No |
| **TRK-03** | Phase 6 | Mobile 390px Atelier hero preview image area appears taller/blank before image decode if hero media is lazily loaded on initial paint. | Low | Mobile 390px `/home` | Load `/home` at `390x844` in Atelier theme. | Prioritize eager loading (`priority` / `fetchPriority="high"`) on the active mobile hero card image in Phase 7 polish if needed. | Open (Polish) | No |
| **TRK-04** | Phase 5 | External webhook replay / live sandbox callbacks from Razorpay, Cashfree, and PayPal require publicly reachable staging HTTPS URLs to test end-to-end outside local HMAC simulation. | Medium | Staging `/api/v1/payments/webhooks/*` | Trigger real sandbox checkout on staging domain. | Verify end-to-end sandbox callbacks on staging environment in Phase 7. | Deferred to Phase 7 | No (for Phase 6) |
| **TRK-05** | Phase 4 | End-to-end Playwright admin UI upload and scheduled-collection transition tests can be further expanded alongside staging UAT. | Low | `/admin/moments`, `/admin/discover` | Open Admin panel in staging with operator role. | Backend API permissions, audit logging, and integration tests are verified; run operator UAT script in Phase 7. | Mitigated via API tests | No |

---

## 3. Verified Phase 6 Commercial & Technical Controls

- **Quote-to-Checkout Price Integrity:** Verified via isolated PostgreSQL integration test (`test_phase6_changed_price_wrong_amount_failed_webhook_and_subscription_activation`) that changing pack price between quote and checkout enforces the current server price (`15000`), mismatched webhook amounts flag the order `flagged_review` with `0` credits granted, and `payment.failed` webhooks transition orders to `failed` with `0` credits granted.
- **PWA & Safe Service Worker:** `app/manifest.ts` serves `Shanaya — Your Private World` (`standalone`, `start_url: /home`, `scope: /`, `any` + `maskable` icons). `public/sw.js` caches only `/_next/static/*` and public brand icons, bypassing all navigations, HTML, `Authorization`, `/api/*`, and `/admin*` routes.
- **Responsive & Accessibility Baseline:** Verified `0` horizontal overflow failures and `0` `5xx` errors across `180` viewport checks (`9` routes × `10` widths `320–1920px` × `2` themes) plus `8` landscape checks (`844x390`).
