# Task 003 — Authentication and private conversations

## Boundaries and ownership

Next.js remains at the repository root. The six approved routes and Romantic Noir design tokens are preserved. Guest chat, gallery, reminders, membership tiers, quotas and preferences remain explicitly labelled local demonstrations under `shanaya-demo-v1`. They are never imported into accounts. Membership and media controls do not represent server entitlements or payments.

`lib/auth-context.tsx` owns transient account state. `lib/api/account-client.ts` uses generated FastAPI DTOs; `lib/api/generated/transport.d.ts` remains generated. `lib/api/client.ts` is the retained future catalog/domain interface, not an implementation for speculative endpoints. `app/components/account/` contains account screens, saved chat, and the preserved guest Profile. Authenticated responses never enter localStorage. Account boundaries abort requests and invalidate late responses; account components remount when identity changes. Focus, visibility and cross-tab events revalidate sessions. Offline failures hide account data and offer retry. Expired protected writes return 401 and clear account state.

`app/api/v1/[...path]/route.ts` forwards to one server-configured origin. It forwards cookies, CSRF, Origin and request IDs, preserves Set-Cookie, rejects redirects and invalid path segments, bounds JSON bodies to 64 KiB, and returns no-store responses. It never forwards browser-supplied IP headers. `SHANAYA_API_URL` must be a bare trusted HTTP(S) origin without credentials, query or path. Set `SHANAYA_PUBLIC_ORIGIN` explicitly in any deployed proxy. Origin aliases must also be explicitly permitted by the API. Direct API access is loopback-only in this local milestone.

## Database

Migration `0001_foundation` remains unchanged. `0002_accounts_conversations` adds:

| Table | Responsibility |
| --- | --- |
| `users` | UUID account, normalized unique email, Argon2id digest, credential version, status and UTC lifecycle timestamps |
| `user_preferences` | Account notification preference; no semantic memory |
| `account_acknowledgements` | Versioned terms/privacy/AI disclosure and separate adult self-attestation |
| `sessions` | UUID identifier, opaque token digest, CSRF secret, preauth/authenticated kind, idle/absolute/revocation metadata |
| `auth_tokens` | Purpose-bound verification/reset/reactivation digests, expiry, consumption and credential version |
| `email_outbox` | Encrypted recipient/link payload, bounded delivery attempts and expiry |
| `conversations` | Owner, client retry UUID, mode, optimistic version, archive state, sequence allocator and timestamps |
| `messages` | Server-assigned owner/role/sequence, content, client retry UUID and creation timestamp |

Foreign keys cascade account/conversation deletion. A composite message/conversation owner foreign key prevents mismatched ownership even below the API. Uniqueness enforces per-conversation ordering and retries. Database checks constrain statuses and modes. Requests own transactions explicitly; consistent user → session → conversation locks serialize sensitive writes and deletion. Tokens lock user → token and recheck state after hashing. Only the worker purges accounts; workers never run inside every API process. Alembic runs explicitly.

All conversations default to `auto`. `romantic`, `playful`, and `deep_connection` are persisted manual preferences. Task 003 introduced no classifier or inference. Task 004 adds the read-only Persona Engine/style preview described in [PERSONA_ENGINE.md](PERSONA_ENGINE.md); live inference remains disabled. Browser message inputs forbid owner, role, timestamps and sequence fields. Only user messages can be created through the API. Archive retains history and blocks new writes until restored. Delete removes a conversation and its messages. Foreign-owned UUIDs have the same 404 response as missing UUIDs.

Conversation lists use descending `(created_at, id)` keysets with opaque validated cursors. Message history selects the latest page and returns ascending server sequences, using `before_sequence` for older pages. Defaults are 30 conversations/50 messages; maximum is 100. No offset pagination. Retry UUIDs must be reused after network failure; identical retries return 200 and conflicting payloads return 409. Updates use `expected_version` and reject stale versions.

## API inventory

All paths have `/v1`. Generated OpenAPI defines request/response schemas and validation errors. JSON errors contain public code/message/details and correlation ID, never exception details. Successful no-content operations return 204. Private responses use `Cache-Control: no-store` and `Referrer-Policy: no-referrer`.

| Method and path | Contract / access |
| --- | --- |
| GET `/health`, `/ready` | Existing liveness and dependency/migration readiness |
| GET `/auth/csrf` | Existing session CSRF or a rate-limited preauth cookie plus CSRF |
| POST `/auth/register`, `/auth/email/verification/resend` | `EmailInput` → generic `Accepted` (202); preauth/auth CSRF and Origin |
| POST `/auth/email/verify` | `VerificationInput` → `AuthOutput`; single-use link, new password and development acknowledgements |
| POST `/auth/login` | `LoginInput` → `AuthOutput`; generic credential failure; rotates cookie |
| POST `/auth/password/reset/request` | `EmailInput` → generic 202 |
| POST `/auth/password/reset/confirm` | `ResetInput` → `Accepted`; revokes all sessions/tokens, no automatic login |
| POST `/auth/reactivation/request` | `EmailInput` → generic 202 |
| POST `/auth/reactivation/confirm` | `ReactivateInput` → `AuthOutput`; link plus current password |
| POST `/auth/reauthenticate` | Current account, CSRF, password → rotated `AuthOutput` |
| POST `/auth/logout` | Origin; valid sessions additionally require CSRF; clears expired cookies too |
| POST `/auth/logout-all` | Account + CSRF → revoke all sessions, clear cookie |
| GET `/auth/sessions` | Current account → up to 100 recent unexpired sessions; no raw tokens |
| DELETE `/auth/sessions/{id}` | Current account + CSRF; ownership enforced; clears cookie if current |
| GET, PATCH `/me` | Current account → `UserOutput`; PATCH `ProfileInput` permits display name only |
| GET, PATCH `/me/preferences` | Current account → `PreferencesOutput`; PATCH requires CSRF |
| POST `/me/deactivate` | Account + CSRF + recent password authentication; revoke all sessions |
| DELETE `/me` | Account + CSRF + recent password authentication; immediate access revocation, queued deletion |
| GET `/conversations` | Account → `ConversationPage`; bounded limit and cursor |
| POST `/conversations` | Account + CSRF; `ConversationInput` → `ConversationOutput` (201/200 retry) |
| GET, PATCH, DELETE `/conversations/{id}` | Owner only; PATCH `ConversationUpdate`; writes require CSRF |
| GET `/conversations/{id}/messages` | Owner only → `MessagePage`; limit and before_sequence |
| POST `/conversations/{id}/messages` | Owner + CSRF; `MessageInput` → `MessageOutput` (201/200 retry) |

Common errors: 400 invalid/expired token or cursor, 401 absent/expired credentials, 403 Origin/CSRF or recent-auth requirement, 404 missing/foreign resource, 409 version/retry/archive conflict, 413 body bound, 422 invalid input/policy/password, 429 abuse control, 503 unavailable dependency. No auth credentials are JSON response fields; `AuthOutput` contains public user/session metadata and a synchronizer token only.

## Sessions and abuse controls

Passwords use pwdlib/Argon2id (64 MiB, three iterations, one lane), NFC normalization, 15–128 characters and a small local common-password seed list. Hash operations are bounded to three concurrent tasks per event loop. Email identifiers use case-folded local parts and normalized domains. This is a product convention, not a claim that every mail provider treats case identically.

Cookies contain 256-bit random opaque credentials; only SHA-256 digests are persisted. Development uses `shanaya_session_dev`; HTTPS production forces host-only `__Host-shanaya_session`, Secure, HttpOnly, SameSite=Lax, Path=/. No Domain attribute. Successful login, verification, reactivation and reauthentication rotate sessions and CSRF. Activity extends server idle validity (default 30 minutes), never absolute validity (default 24 hours). Recent authentication defaults to five minutes. Preauth expires after 20 minutes. Verification links expire after 24 hours; reset/reactivation after 30 minutes. GET never consumes links.

Every unsafe account request validates an exact configured Origin and session-bound CSRF header. Redis atomic counters use keyed account/IP fingerprints, never raw emails/IPs in keys. Auth defaults: 10 attempts/account/15 minutes, IP ceiling ten times that; email requests 3/account/hour with 10× IP ceiling; preauth 50/minute with 10× IP ceiling. Redis failures fail closed for critical auth/email operations. Existing sessions, account reads and logout continue without Redis. `/ready` can report optional Redis degradation even while auth operations fail closed.

Only `SHANAYA_TRUSTED_PROXY_ADDRESSES` can authorize forwarded IP parsing; default is empty. The current Next proxy strips forwarded IP headers, so IP limits conservatively aggregate behind its address, with independent account limits. Production edge/IP propagation and distributed abuse tuning require review before launch. Never enable trust for all networks. Start Uvicorn with `--no-proxy-headers` to leave this trust decision to the explicit application configuration.

## Email and workers

The same transaction writes a digest token and Fernet-encrypted email payload. API/worker startup requires an outbox key. The encryption key must be independently generated and kept private; losing/rotating it without draining the queue invalidates pending mail. Tokens appear only in URL fragments; Next strips fragments from browser history on the link screen and sends no referrers. There are no analytics integrations. No raw token, password, message, cookie, email payload or recipient is logged by application logging.

Run `python -m shanaya_api.workers` as a separate supervised process (or `--once` for scheduled execution). Each cycle cleans up and delivers at most 20 messages; rows use SKIP LOCKED, socket timeout, five attempts, exponential retry from 30 seconds capped at an hour, and token/payload expiry. Revoked/consumed-token mail is dropped. Exhausted mail is dropped with a sanitized event; users can request a fresh link. SMTP is **at-least-once** across crashes after SMTP acceptance; single-use token consumption remains authoritative. A failed cycle logs a safe event and retries after ten seconds; `--once` returns failure for a failed cycle.

Mailpit is local test infrastructure, bound to loopback; UI/email links are sensitive. Do not expose it publicly or use it as a production provider. It retains mail for at most one day. Production settings require HTTPS origins, STARTTLS and a non-local sender; actual provider credentials, sender-domain setup and delivery monitoring remain deployment work.

## Privacy and operational limitations

18+ is an explicit product eligibility self-attestation, stored separately from email verification. No identity or age verification is claimed. `development-v1` notices record provisional acknowledgement of terms/privacy/AI disclosure, not final legal terms or completed launch compliance. When changing policy version, match `NEXT_PUBLIC_POLICY_VERSION` and `SHANAYA_POLICY_VERSION`; finalized text/version rollout requires review.

Deactivation immediately revokes access while retaining data, with email/password reactivation. Deletion immediately changes status and revokes all sessions; the idempotent worker targets deletion from the primary database within 24 hours, usually the next cycle. A stopped/failed worker cannot meet that target: supervision, alerting and an operational deletion SLA are prerequisites for launch. Cascades remove preferences, acknowledgements, conversations, messages, sessions, tokens and queued mail. Security metadata is provisionally retained 30 days after expiry/revocation (configurable); expired preauth data is removed promptly. Old abandoned registrations are removed when no live verification link remains.

The 30-day setting applies to database security rows; stdout/external log retention must be configured separately. No backup/replication retention policy or restore suppression ledger is implemented. Deleted rows may remain in snapshots, PostgreSQL WAL, provider backups or already delivered email until separately configured retention expires. Restore procedures must reapply deletion decisions before serving traffic. These limitations must be settled before real production data. No production remote PostgreSQL/Redis TLS deployment or security audit is claimed.

## Development and verification

Follow README setup. Add Mailpit/outbox settings if upgrading an existing Task 002 local `.env`; do not overwrite credentials or database volumes. Generate a Fernet key using `uv run python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'` and place it privately in the env file; never paste it into issue reports. Example files contain no actual secrets.

Real-browser tests require isolated test PostgreSQL, Redis and Mailpit, migrated to head. `npm run test:browser:isolated` creates a fresh uniquely named database with the existing ownership-marker harness, migrates it to head, and runs the browser suite against it. It drops only that per-run database after verifying its marker and OID; the shared `.env.test` database is protected. Direct `npm run test:browser` performs a read-only Alembic schema-drift check and refuses a stale schema. Browser tests supervise their own API, worker and production Next server on ports 38003/33003 and use an explicitly configured loopback Mailpit URL. Tests shorten idle/absolute lifetimes to 6/300 seconds **only in their subprocesses**. Destructive migration roundtrips still require explicit opt-in and use their own fresh per-run database. Traces and default screenshots are disabled to avoid recording token links; the public layout test writes screenshots to ignored/temporary test output.

Tests cover real PostgreSQL constraints/migration roundtrip, auth/session/recovery/CSRF/CORS/Redis failure, owner isolation, ordering/concurrent retries, modes/archive/delete, outbox retry/exhaustion/SMTP, cleanup and cache cancellation, plus real Chromium cookies/proxy/account switching/recovery/expiry and a 390px mobile layout. HTTPS cookie flags are API-tested; actual deployed HTTPS, Safari/Firefox and physical-device QA remain pending.

Contract generation remains `npm run api:generate`; `npm run api:check` rejects drift. No speculative AI, media or payment transport endpoints exist.

Implementation references: [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [FastAPI cookies](https://fastapi.tiangolo.com/advanced/response-cookies/), and [Mailpit runtime options](https://mailpit.axllent.org/docs/configuration/runtime-options/).
