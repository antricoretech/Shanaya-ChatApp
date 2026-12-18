# Shanaya V2.0 — Local UAT & Controlled Production Release Runbook

**Branch:** `feature/shanaya-v2`  
**Status:** **Go/No-Go Checkpoint — Awaiting Owner Confirmation** (Do not deploy or enable live payments without owner sign-off).

---

## 1. Local UAT Access & Physical-Device Testing

- **Local Mac URL:** `http://localhost:3010` (Next.js production build) backed by FastAPI `http://127.0.0.1:8010`.
- **LAN Device Access (Same Wi-Fi):** `http://192.168.0.178:3010` (for browser layout & touch testing on iPhone/Android/iPad/Windows).
- **Secure Context for Physical-Device PWA Install:** iOS Safari and Android Chrome require HTTPS (or `localhost`) for Service Worker registration and PWA "Add to Home Screen". For physical-device PWA UAT from your Mac, expose port `3010` via an HTTPS tunnel (e.g., Tailscale Funnel or Cloudflare Tunnel) pointing to `http://127.0.0.1:3010`.
- **Representative Local UAT Accounts:**
  - Consumer test user: `testuser1941@example.com` (Password stored in local test notes; use `/register` or `admin_cli.py` to create additional test profiles).
  - Admin operator: `phase-test-admin@example.com` (at `/admin/login`).

---

## 2. Production Environment Pre-Flight Inspection (Read-Only)

Run these read-only checks on the production host (`/home/quietchat/app/shanaya-prototype`) before any backup or migration (never modify QuietChat PM2 processes):

```bash
cd /home/quietchat/app/shanaya-prototype
git status && git rev-parse HEAD
pm2 status shanaya shanaya-api
free -h && df -h
cd apps/api && SHANAYA_ENV_FILE=/home/quietchat/app/shanaya-prototype/.env .venv/bin/alembic -c alembic.ini current
```

Confirm:
- Existing production payment provider configuration in `.env` is **preserved as-is** (do not silently disable existing services or activate unapproved providers without owner confirmation).
- Reverse proxy (`nginx`/`caddy`) and Let's Encrypt SSL certificates for `https://shanaya.quietchat.in` remain untouched.

---

## 3. Production Backup & Recovery Verification

Before pulling or migrating:

```bash
mkdir -p /home/quietchat/backups/shanaya-$(date -u +%Y%m%dT%H%M%SZ)
BACKUP_DIR=/home/quietchat/backups/shanaya-$(date -u +%Y%m%dT%H%M%SZ)

# 1. Record current commit
git -C /home/quietchat/app/shanaya-prototype rev-parse HEAD > "$BACKUP_DIR/commit.txt"

# 2. PostgreSQL custom-format backup (using credentials from .env)
pg_dump -Fc -U "$SHANAYA_DB_USER" -h 127.0.0.1 -p "$SHANAYA_DB_PORT" "$SHANAYA_DB_NAME" -f "$BACKUP_DIR/shanaya_prod.dump"

# 3. Backup private media & Discover catalogue JSON/assets
tar -czf "$BACKUP_DIR/shanaya_media_catalog.tar.gz" -C /home/quietchat/app/shanaya-prototype public/moments public/discover apps/api/data 2>/dev/null || true

# 4. Verify dump integrity before proceeding
pg_restore --list "$BACKUP_DIR/shanaya_prod.dump" > /dev/null && echo "Backup verified"
```

*(Rehearsed locally via `npm run local:backup` and `local:restore-to-disposable`, preserving 49 public tables and all user/wallet/membership/ledger/unlock/consent rows.)*

---

## 4. Production Database Migration Plan

Migrations are strictly additive and preserve all existing user accounts, conversations, memberships, wallet balances, payment records, credit ledgers, favorites, unlocked content, private media, and consent records:

1. `0026_user_appearance_theme` (nullable `appearance_theme` on `user_preferences`)
2. `0027_discover_user_interactions` (`discover_user_interactions` table)
3. `0028_moment_collections` (`moment_collections`, `moment_collection_items`, non-destructive backfill)
4. `0029_reconcile_v2_indexes` (adds missing indexes on `content_pack_unlocks.pack_id`, `payment_orders.user_id`, `payment_provider_events.order_id`, drops redundant `moment_collections_slug_key` while keeping `ix_moment_collections_slug`)

```bash
cd /home/quietchat/app/shanaya-prototype/apps/api
SHANAYA_ENV_FILE=/home/quietchat/app/shanaya-prototype/.env .venv/bin/alembic -c alembic.ini upgrade head
SHANAYA_ENV_FILE=/home/quietchat/app/shanaya-prototype/.env .venv/bin/alembic -c alembic.ini check
```

---

## 5. Production Deployment & Non-Destructive Rollback

### Deploy (Expected Downtime: ~5–15 seconds during PM2 reload)
```bash
cd /home/quietchat/app/shanaya-prototype
git pull origin main
npm ci && npm run build
cd apps/api && uv sync --frozen
SHANAYA_ENV_FILE=/home/quietchat/app/shanaya-prototype/.env .venv/bin/alembic -c alembic.ini upgrade head
pm2 restart shanaya-api shanaya
curl -fsS http://127.0.0.1:8010/v1/health && curl -fsS -I https://shanaya.quietchat.in/home
```

### Rollback (Non-Destructive — Preferred)
Because `0026`–`0029` are additive, the previous release runs against the upgraded schema without destructive `alembic downgrade`:
```bash
cd /home/quietchat/app/shanaya-prototype
git checkout <PRIOR_COMMIT_SHA>
NEXT_PUBLIC_DISABLE_SW=true npm run build
pm2 restart shanaya-api shanaya
```
Setting `NEXT_PUBLIC_DISABLE_SW=true` instructs `PwaManager` to unregister the Phase 6 service worker and clear `shanaya-*` Cache Storage entries in returning browsers.
