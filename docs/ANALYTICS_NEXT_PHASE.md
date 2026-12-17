# Analytics & User Monitoring — Next Phase Notes

**Status:** Parked for next phase  
**Current Baseline (Live):**
- Google Tag Manager (`GTM-WZS2F6VG`) installed in `<head>` via `app/layout.tsx`.
- Google Search Console verified via `<meta name="google-site-verification" ...>` and `https://shanaya.quietchat.in/sitemap.xml`.
- Next.js App Router SPA `page_view` tracking active (excluding `/admin/*`) via `app/components/GoogleAnalytics.tsx` and `lib/analytics.ts`.
- Baseline GA4 funnel events wired: `login`, `sign_up`, `moment_favorited`, `moment_unlocked`, `discover_chat_clicked`, `discover_post_liked`.

---

## Planned Next-Phase Enhancements

### 1. Google Tag Manager & GA4 Configuration
- Connect GA4 Measurement ID (`G-XXXXXXXXXX`) inside GTM container `GTM-WZS2F6VG` (Google Tag + GA4 Event tags for `page_view` and custom events).
- Mark key conversion events in GA4: `sign_up`, `moment_unlocked`, `membership_upgraded`.

### 2. Additional Funnel Events (Privacy-Safe, No PII or Chat Text)
- **Chat (`/chat` & `/home`):**
  - `chat_message_sent` (params: `mode`, `is_guest`)
  - `mood_starter_clicked` (params: `starter_id`)
  - `selfie_requested` (params: `is_guest`)
- **Membership & Quota (`/membership` & `/moments`):**
  - `membership_viewed`
  - `membership_upgrade_clicked` / `membership_upgraded` (params: `plan`)
  - `quota_limit_hit` (params: `quota_type`, `plan`)
- **Releases (`/moments`):**
  - `release_reminder_set` (params: `release_id`, `category`)

### 3. Cross-Device Deduplication & Error Monitoring
- Pass opaque account UUID (never email, name, or chat text) via `gtag('set', { user_id })` for signed-in users.
- Add client error / API 5xx exception tracking (`exception` event to GA4 or Sentry integration) + Core Web Vitals monitoring.

### 4. Privacy & Consent Compliance
- Keep all PII (email, display name, passwords, private chat content) strictly out of `dataLayer` / GA4.
- If expanding to EU/UK regions, add a lightweight cookie consent banner wired to Google Consent Mode v2.
