# Shanaya App — Development Pipeline

**Status:** Active Roadmap (`feature/shanaya-v2` — local testing first, production deploy after owner verification)  
**Last Updated:** 2026-12-20

---

## 0. Foundation & Admin Command Center (Completed Locally)

- **4-Layer Multi-Account Anti-Abuse & User 360° Console** — ✅ **Implemented (Local)** (`0030_anti_abuse_telemetry`, canonical email normalization, disposable domain blocklist, salted IP/device clustering, bonus freeze, session revocation, `/admin/users` Clusters & 360° modal)
- **Admin Command Center & Live Analytics** — ✅ **Implemented (Local)** (Live Knowledge metrics, DAU/WAU/MAU, Conversion Funnel, Credit Economy, AI/Email health, Date-Range filter & CSV Export)
- **Unified Credits, Packs, Subscription Plans & Membership Quotas** — ✅ **Implemented (Local)** (`/admin/credits` with Edit/Update for packs, content packs, plans, and membership tiers)
- **Admin Feature Flags & Rollout Center** — ✅ **Implemented (Local)** (`/admin/settings#feature-flags` with `ON/OFF` + `Admin Only` / `Paid Members` / `All Users` audience controls)

---

## 1. Referral System (Double-Sided + Milestone Engine) — ⏳ Not Implemented

### Approved Core Rules
- **Admin-Configurable Rewards:** Default `+50` Credits for the referrer and `+50` Bonus Credits for the invited friend (configurable in Admin → Credits / Referrals).
- **Qualification Gate:**
  - `pending_verification`: Friend registers with `?ref=CODE`.
  - `verified_awaiting_chat`: Friend verifies email → **Friend receives Invite Bonus** (`+50` Credits).
  - `rewarded`: Friend completes their **1st chat message** → **Referrer receives Referral Reward** (`+50` Credits) atomically.
- **Milestone Bonus:** Configurable bonus every `N` qualified referrals (default: `+100` extra Credits every `5` qualified referrals) with progress indicator (`X/5 to +100 bonus`).
- **Monthly Cap:** Configurable per-user monthly cap (default: `20` rewarded referrals/month) to prevent farming.
- **Anti-Fraud Guardrails:**
  - Unique `referred_user_id` DB constraint (each account can only be referred once).
  - Self-referral blocking, IP/rate-limit checks, and verified-email requirement.
  - Full `CreditTransaction` ledger audit (`source="referral_inviter"` / `"referral_invitee"` / `"referral_milestone"`).

---

## 2. Festival & Promotional Offer Code Campaigns — ⏳ Not Implemented

- **Admin Campaign Builder:** Create, schedule, pause, or expire custom/auto-generated festival and seasonal codes (e.g., `DIWALI2026`, `NEWYEAR50`, `HOLIGLOW`, `VALENTINE100`).
- **Campaign Types:**
  - `claim_credits`: Claimable directly in Wallet (`/credits`) or during registration (credited after email verification).
  - `topup_bonus`: Optional `%` bonus credits when applied at `/credits` checkout.
- **Controls & Targeting:**
  - `title`, `festival_tag`, `bonus_credits` / `bonus_percent`
  - `starts_at` & `expires_at` (IST window)
  - `max_redemptions` (global cap), `per_user_limit` (default `1`), `is_active` toggle
  - Audience targeting (`All Users`, `New Signups`, `Free Tier`, `Paid Members`)

---

## 3. Weekly & Monthly Top Earners Leaderboard — ⏳ Not Implemented

- **Time-Boxed IST Windows:**
  - **This Week** (Monday `00:00 IST` – Now)
  - **This Month** (1st of Month `00:00 IST` – Now)
- **Privacy-Safe Public Display:** Shows masked display name (first name + last initial, e.g., `Niraj S.`), qualified referral count, ambassador badge, and credits earned—never exposing emails.
- **Personal Rank Banner:** Always shows the signed-in user's live rank and distance to Top 3 / Top 10.
- **Optional Top-3 Perks:** Configurable bonus credits or free Moment unlock for Weekly/Monthly Top-3 earners.

---

## 4. Planned UX & Engagement Enhancements

1. **Cross-Page Referral Attribution (`?ref=CODE` Anywhere):** — ⏳ **Not Implemented**
   - Persist `?ref=CODE` in browser cookie/storage (`30-day` window) if a visitor lands on `/home`, `/discover`, or `/moments` before opening `/register`.
2. **Shanaya-Voiced Invites & Celebrations:** — ⏳ **Not Implemented**
   - Personalized `/register?ref=CODE` welcome card with Shanaya's portrait and warm invite copy.
   - Milestone & reward celebrations phrased in Shanaya's voice.
3. **Ambassador Tiers & Badges:** — ⏳ **Not Implemented**
   - Progressive titles (`1+` Inner Circle, `5+` Confidant, `15+` Shanaya's Muse) shown on Profile & Leaderboard.
4. **Live Festival Campaign Banner:** — ⏳ **Not Implemented**
   - Dismissible countdown banner on Home & Wallet (`Ends in 2d 14h`) with **1-Click Claim** when a festival campaign is active.
5. **Pre-Written Multi-Channel & QR Share Kit:** — ⏳ **Not Implemented**
   - 1-tap WhatsApp, Telegram, and Native Share with curated English & Hinglish invite messages + instant downloadable QR code for referral links and festival campaigns.
6. **Peak-Moment Share Nudges & Friend Progress Tracker:** — ⏳ **Not Implemented**
   - Low-credit nudge (`< 10` credits left) offering *"Invite a friend for +50 credits"* alongside Top Up.
   - Per-friend status pills (`Signed Up → Email Verified → 1st Chat Sent ✓`).
7. **Daily Check-In Streak (7-Day Retention Loop):** — ⏳ **Not Implemented**
   - Optional daily check-in drip (`+5` credits/day, `+25` on Day 7, configurable in Admin) to retain referred users after their 1st chat.
8. **Automated Referral & Campaign Notifications:** — ⏳ **Not Implemented**
   - In-app & email alerts when a friend joins, when referral credits land, and when a festival campaign launches or nears expiry.
9. **Admin Funnel, ROI & Anti-Abuse Dashboard:** — 🟡 **Partial (Local)**
   - ✅ Conversion funnel (`Signed Up → Verified → Chat → Paid`) and Multi-Account Anti-Abuse Clusters/360° are implemented locally.
   - ⏳ Campaign ROI metrics and referral-specific pending review queue remain pending until Referral System is built.

---

## 5. Upcoming Release Roadmap (Admin-Controlled Feature Flags)

- **Centralized Admin Feature Flags & Rollout Center (`/admin/settings#feature-flags`):** — ✅ **Implemented (Local)** (`ON/OFF` switch + `Admin Only` / `Paid Members` / `All Users` audience controls).

### A. Interactive & Sensory Experiences
1. **Short Voice Notes from Shanaya (`voice_notes`):** — ⏳ **Not Implemented** (Flag ready) — Playable 10–20s warm voice notes inside Chat, Discover, or Moments, optionally gated by Membership or Credits.
2. **"Choose Your Evening" Interactive Story Arcs (`story_arcs`):** — ⏳ **Not Implemented** (Flag ready) — Multi-step interactive mini-stories where user choices shape Shanaya's replies and culminate in an exclusive Moment unlock.
3. **"Style Shanaya" Guided Photo Studio (`style_studio`):** — ⏳ **Not Implemented** — Curated preset builder (**Outfit + Location + Mood/Lighting**) to generate custom PixVerse portraits for Credits without writing prompts from scratch.

### B. Emotional Connection & Personalization
4. **Special Occasions & Birthday Vault (`occasion_gifts`):** — ⏳ **Not Implemented** — Users save their birthday or special dates in Profile; Shanaya sends a personal celebration greeting and configurable gift (bonus Credits or Moment card).
5. **Morning & 1 AM Check-In Rituals (`daily_rituals`):** — ⏳ **Not Implemented** — Opt-in daily personalized notes from Shanaya tailored to time of day and mood.
6. **VIP Custom Nickname & Chat Themes (`vip_personalization`):** — ⏳ **Not Implemented** — Paid Members can set a custom nickname Shanaya uses and unlock exclusive chat backgrounds/bubble styles.

### C. Engagement, Scarcity & Community Loops
7. **"Help Shanaya Decide" Interactive Polls on Discover (`community_polls`):** — ⏳ **Not Implemented** (Flag ready) — Vote directly on Discover posts (e.g. outfit/location choices) with live aggregate counts and follow-up Chat prompts.
8. **24-Hour Limited "Flash Drops" (`flash_drops`):** — ⏳ **Not Implemented** (Flag ready) — Time-limited Moments or collections with live countdowns controlled from Admin.
9. **Daily Check-In Streak & Luxury Mystery Box (`daily_streaks`):** — ⏳ **Not Implemented** (Flag ready) — 7-day check-in streak culminating in a mystery box unwrap awarding configurable bonus Credits or a free Moment unlock.

---

## 6. Planned Technical Architecture

- **Database (Additive Alembic Migration `0031_referrals_and_campaigns`):**
  - `users`: `referral_code` (unique), `referred_by_id` (nullable FK).
  - `referrals`: `id`, `referrer_id`, `referred_user_id` (UNIQUE), `referral_code`, `status`, `inviter_credits`, `invitee_credits`, `milestone_bonus_credits`, `created_at`, `verified_at`, `rewarded_at`.
  - `promo_campaigns`: `id`, `code` (UNIQUE uppercase), `title`, `festival_tag`, `campaign_type`, `bonus_credits`, `bonus_percent`, `audience`, `starts_at`, `expires_at`, `max_redemptions`, `redemptions_count`, `per_user_limit`, `is_active`, `created_at`.
  - `promo_redemptions`: `id`, `campaign_id`, `user_id`, `credits_granted`, `redeemed_at` (unique `(campaign_id, user_id)`).
- **Backend Endpoints:**
  - `GET /v1/referrals/me`, `GET /v1/referrals/leaderboard?period=week|month`, `POST /v1/promos/redeem`, `GET /v1/promos/active`
  - Admin endpoints under `/v1/admin/referrals/*` and `/v1/admin/promos/*`
- **Frontend Routes/Components:**
  - Wallet (`/credits`), Profile (`/profile`), Registration (`/register`), Home festival banner, and Admin → Referrals & Campaigns.
