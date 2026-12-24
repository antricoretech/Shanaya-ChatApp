# Backup, Privacy & Production Smoke Report (TEST 10)

## Backup & Restore Verification

- Seeded synthetic user (`backup-qa@example.com`), credit wallet (`777`), membership (`free`), and conversation (`Backup Conv`) in isolated PostgreSQL 17 (`shanaya-qa-prelaunch`).
- Executed `pg_dump -Fc` -> created disposable database `shanaya_restore_test` -> enabled `CREATE EXTENSION IF NOT EXISTS vector;` -> executed `pg_restore --no-owner`.
- Verified restored row: `backup-qa@example.com | 777 | free | Backup Conv`.
- **Important Operational Note:** Target restore databases must have the `pgvector` extension (`CREATE EXTENSION IF NOT EXISTS vector;`) enabled prior to `pg_restore` when restoring as a non-superuser role.

## Legal & Privacy Routes

- Verified `/legal`, `/legal/terms`, `/legal/privacy`, and `/legal/refund-policy` return `200 OK` on production (`https://shanaya.quietchat.in`) and `/legal/terms` renders with `0` overflow across `320px`–`1366px` locally.

## Production Read-Only Smoke (`https://shanaya.quietchat.in`)

- **HTTPS / Security Headers:** `HTTP/2`, `strict-origin-when-cross-origin`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security: max-age=31536000; includeSubDomains`, CSP active.
- **Health & Readiness:**
  - `GET /api/v1/health` -> `{"status":"ok"}`
  - `GET /api/v1/ready` -> `{"status":"ready","checks":{"database":"ok","migrations":"ok","redis":"ok"}}`
- **Routes:** `/` (`307` -> `/home`), `/legal` (`200`), `/legal/terms` (`200`), `/legal/privacy` (`200`), `/legal/refund-policy` (`200`), `/discover` (`200`), `/moments` (`200`).
- **Expected Delta:** `/offers` returned `404` on production because the local release candidate (`feature/shanaya-v2` + 62 uncommitted changes) has not yet been deployed.
- **Playwright Smoke (`/home`):** `brokenImgs: 0`, `pageErrors: []` (`screenshots/prod-home-smoke.png`).
