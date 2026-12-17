# Shanaya V2.0 — Phase 7B Staging Blueprint (`staging-shanaya.quietchat.in`)

**Branch:** `feature/shanaya-v2`  
**Status:** **Awaiting Owner Approval for Infrastructure Provisioning & DNS** (No production deploy, no live payments, no `main` merge).

---

## 1. Existing Hosting Capacity & Isolation Assessment

- **Existing Production Host Pattern:** Single Linux VM running PM2-managed Node.js (`shanaya`, Next.js) and Python FastAPI (`shanaya-api`, Uvicorn on `127.0.0.1:8010`), alongside PostgreSQL (`pgvector`), Redis, and local private media storage, fronted by an HTTPS reverse proxy (Nginx/Caddy). Notice the VM also runs QuietChat services (`quietchat-backend`, `admin`, `agency`, `webadmin-quietchat`, `ai-admin-quietchat`).
- **Recommendation & Capacity:**
  - **Option A (Preferred — Dedicated Small Staging VPS or Isolated Staging Container Stack):** Provision a separate 2 vCPU / 4 GB RAM VPS for `staging-shanaya.quietchat.in` so staging builds (`npm run build` + `pytest`) never contend for RAM/CPU with production `shanaya` or QuietChat processes.
  - **Option B (Co-located Zero-Extra-Cost Alternative, if host has >= 2 GB free RAM):** Run `shanaya-staging-web` (port `3011`) and `shanaya-staging-api` (port `8011`) under PM2 with a separate PostgreSQL database (`shanaya_staging`), separate Redis DB index (`redis://127.0.0.1:6379/2`), and separate media directory (`/var/lib/shanaya-staging/media`).
- **Infrastructure Cost Implications:**
  - **Option A:** ~\$12–\$24/month for an isolated 2 vCPU / 4 GB staging VPS (or cloud equivalent).
  - **Option B:** \$0 additional hosting cost (uses existing VM + existing Let's Encrypt TLS), subject to confirming free RAM/disk on the production VM before provisioning.

---

## 2. Required DNS, TLS & Access Control Changes (Owner Approval Required)

| Item | Proposed Value / Action | Purpose |
| --- | --- | --- |
| **DNS Record** | `A` record: `staging-shanaya.quietchat.in` -> `<STAGING_HOST_IP>` | Routes staging subdomain over HTTPS. |
| **HTTPS Certificate** | Let's Encrypt TLS (`certbot` / ACME) for `staging-shanaya.quietchat.in` | Required for Service Worker registration (`public/sw.js`), secure cookies, and iOS/Android PWA installability. |
| **Access Protection** | Reverse-proxy HTTP Basic Auth (`auth_basic`) or IP allowlist | Restricts staging to owner and authorized testers only. |
| **Search Indexing Block** | `add_header X-Robots-Tag "noindex, nofollow" always;` + `Disallow: /` in staging `robots.txt` | Prevents search engines from indexing staging. |
| **Monitoring & Logs** | `/v1/health` + `/v1/admin/health` uptime probe, PM2 log rotation (`shanaya-staging-api`, `shanaya-staging-web`) | Tracks `5xx` errors, DB/Redis health, and sandbox webhook verification. |

---

## 3. Staging Database, Media & Sandbox Payment Configuration

- **Database:** Fresh PostgreSQL database `shanaya_staging` (`pgvector` extension enabled), migrated sequentially to `0028_moment_collections` via `alembic upgrade head`. **Zero production user data, conversations, financial records, or private media may be copied into staging.**
- **Media Isolation:** Dedicated `SHANAYA_MEDIA_ROOT=/var/lib/shanaya-staging/media` (or isolated `staging/` object-storage prefix). Seed only synthetic/approved public catalog assets.
- **Payment Providers (Sandbox Only):**
  - `SHANAYA_PAYMENTS_LIVE_ENABLED=false`
  - Use **Razorpay Test Keys (`rzp_test_...`)**, **Cashfree Sandbox**, and **PayPal Sandbox** only.
  - Verify quote-to-checkout consistency, webhook HMAC verification, and idempotent credit/membership ledger grants without real charges.

---

## 4. Authorized Staging UAT Test Accounts (Seed via Script / Secure Channel)

Create these 7 synthetic test accounts during staging provisioning (deliver passwords via password manager, never Git):

| Profile | Role / State | Purpose in UAT |
| --- | --- | --- |
| `uat-new@staging.local` | New user (`15` free messages, `0` purchased credits, Free plan) | Verify onboarding, disclosures, Atelier default theme, and first-message flow. |
| `uat-existing@staging.local` | Existing user with saved conversations & Rose Midnight theme | Verify cross-device Rose Midnight persistence, chat history, and Discover likes/saves. |
| `uat-free@staging.local` | Free-tier user (`0/15` free messages remaining) | Verify paywall / `"1 credit per message"` composer rate and insufficient-credit prompt. |
| `uat-member@staging.local` | Active paid Membership tier (sandbox-activated) | Verify plan allowances, chat/image/Moments quotas, and renewal/expiry display. |
| `uat-lowcredit@staging.local` | User with `2` credits (`<` Image Request / unlock cost) | Verify insufficient-credit blocking, no negative balance, and route to `/credits`. |
| `uat-unlocked@staging.local` | User with permanently unlocked Moments & content pack | Verify reopening unlocked media incurs `0` duplicate charges. |
| `uat-admin@staging.local` | Authorized Admin Operator (`admin_cli.py`) | Verify Admin Discover, Moments CMS, Credits/Membership config, and Payment orders. |

---

## 5. Device-Wise UAT Matrix (Browser + Installed PWA)

- **iPhone (iOS Safari):** Browser mode + "Add to Home Screen" standalone PWA; verify safe-area bottom nav, keyboard-aware chat composer, Discover vertical snap, and Moments media viewer.
- **Android (Chrome):** Browser mode + contextual PWA install banner / standalone app; verify hardware back navigation, offline/reconnected banners, and Discover video sound toggle.
- **iPad & Android Tablets (Portrait & Landscape):** Verify compact navigation rail, Chat split view, and Moments/Discover adaptation.
- **macOS (Safari & Chrome) & Windows (Edge & Chrome):** Verify desktop sidebar, Home contextual panel, Quiet Chat hover/focus expansion, keyboard Tab/Escape modal focus trap (`PurchaseReviewModal`), and theme switching (`Atelier` <-> `Rose Midnight`).
