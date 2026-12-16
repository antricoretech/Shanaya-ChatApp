# Local Shanaya application

## Current database migration boundary — 2026-11-15

The owner approved the guarded migration. Before applying additive
`0012_private_memory_semantic`, the local product database was backed up to a
private owner-only folder; the manifest's database identity/revision and dump
and media archive hashes were verified. The explicit `BACKUP` and `MIGRATE`
confirmations were supplied, and the migration completed. The current local
database is at `0012_private_memory_semantic` (OID `16385`, 30 tables).

The local app has since restarted and passed doctor/smoke checks. Manual memory,
semantic memory, and ordinary-user RAG remain disabled. No private notes or
embeddings exist in the product DB. The owner authorized the pinned CPU Qwen
embedding model for synthetic evaluation only; processing user-authored notes
or searches is not authorized. Migration application remains an explicit
operator action and is never run automatically by API workers.

These commands run only the dedicated `shanaya-local-product` Docker Compose
project and application processes started from this checkout. They do not
stop, reset, migrate, or remove another project, database, service, model, or
volume. PostgreSQL, Redis, SMTP, and Mailpit ports bind to loopback. The local
state, credentials, logs, backups, and future media files live outside Git in
`~/Library/Application Support/Shanaya/local-product/` on macOS.

## Prerequisites

- macOS with Docker Desktop or Colima and the Docker Compose plugin.
- Node.js 20+, Python 3.12, and `uv`.
- The approved Qwen3-14B Q4_K_M model loaded in LM Studio at its existing
  loopback endpoint, `http://127.0.0.1:1234/v1`.
- The accepted Task 005 profile JSON, kept outside Git, matching the existing
  verified model artifact. No model download or profile rewrite is performed.
- Run `npm ci` and `uv sync --project apps/api --locked` in this checkout when
  dependencies are absent.

## Start and check

Create a private environment once, referencing the existing profile file:

```bash
npm run local:init -- --profile "/path/to/existing/accepted-profile.json"
```

This creates a mode-0600 environment file with fresh local-only credentials.
It refuses to overwrite an existing file. Then start Shanaya:

```bash
npm run local:up
npm run local:doctor
npm run local:smoke
```

`local:up` first verifies the exact accepted model identity and configuration,
then starts PostgreSQL/pgvector, Redis, and Mailpit under the dedicated
Compose project. It bootstraps Alembic only if that newly created database is
empty and has no tables. It starts the FastAPI API, email/maintenance worker,
and Next.js on free loopback ports recorded in the private environment. If a
port is unavailable, a model is not loaded, the database has an unexpected
revision, or a service fails readiness, startup stops with a diagnostic.
LM Studio is checked but is never started or stopped by these commands.

The generated URLs are printed by `local:up`. The port layout defaults to
PostgreSQL 55450+, Redis 56399+, SMTP 12050+, Mailpit 19050+, API 8010+, and
web 3010+; selected ports are persisted in the private environment. Mailpit
is local-only and should not be exposed to a network.

RAG stays disabled. The approved CPU embedding worker is optional and only
starts for a dedicated evaluation run when the approved weights already
exist:

```bash
SHANAYA_MODEL_DIR="$HOME/.local/share/shanaya/models/qwen3-embedding-0.6b-97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3" \
  npm run local:up -- --with-embedding
```

This worker runs CPU-only on its own loopback port and owner-only lock path.
It does not enable RAG for ordinary accounts. Its version string must match
the worker's reported `qwen3-embedding-0.6b-97b0c614-cpu`; the model revision,
artifact hashes, and fingerprint are independently validated at runtime.

## Migrations and shutdown

Only the new, empty local-product database is bootstrapped automatically.
Later migration changes require an explicit command:

```bash
npm run local:migrate
```

For a populated local database, the command requires a verified backup and a
second typed confirmation. It refuses databases with missing or unexpected
identity, tables without Alembic metadata, and non-loopback targets. The
ordinary API startup never migrates.

Stop only this checkout's tracked processes and its Compose containers:

```bash
npm run local:down
```

Shutdown uses a private PID manifest plus process-command and working-directory
checks. It runs Compose `stop`; it never removes containers, volumes, or data.
LM Studio remains under the user's control.

## Backup and restore rehearsal

Create a new custom-format PostgreSQL dump and optional local-media archive.
The script writes an owner-only manifest with database identity, Alembic
revision, file sizes, and SHA-256 hashes. It never overwrites an existing
backup.

```bash
npm run local:backup
npm run local:restore-to-disposable -- \
  "$HOME/Library/Application Support/Shanaya/local-product/backups/<backup-id>"
```

Restore verifies the manifest and hashes, creates a uniquely named disposable
database with a run marker, and restores there. It never restores over the
working database and never drops the disposable rehearsal target. Media
archives are checked for path traversal and extracted to a separate restore
directory.

For the separate destructive migration test suite, use its existing explicit
`SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS=1` opt-in and uniquely marked
per-run database harness. Do not use the local application database for a
migration roundtrip.

Run the backend suite or account/AI browser regressions on a fresh isolated
schema with:

```bash
npm run test:api:isolated
npm run test:browser:isolated
```

These commands use the private `apps/api/.env.test` only to reach the existing
isolated PostgreSQL, Redis, and Mailpit services. They create a uniquely named
database with the disposable migration harness, apply the checked-in Alembic
chain, and run the selected API or Playwright suite against that database.
After test processes stop,
the runner verifies its database marker and OID before dropping only that
per-run database. It refuses non-test settings, enabled private memory/RAG,
default service ports, missing Mailpit, or any unmarked/pre-existing target.
Direct `npm run test:browser` performs a read-only Alembic schema drift check
first and fails closed if its configured test DB's actual schema differs from
its recorded revision.

To exercise the manual private-memory controls in a synthetic-only browser
journey, first compile Next.js into the isolated browser build directory and
then run:

```bash
npm run build:browser:isolated
npm run test:browser:memory:isolated
```

This specialized runner still requires the base test environment to keep
private memory, semantic processing, and RAG disabled. It enables manual
memory only in the isolated API child process, creates a one-run encryption
key, and uses a fresh marked database and synthetic account/note. Semantic
processing and AI inference remain off; the runner drops only its owned test
database. The default local product privacy gate is not changed.

## Service health

- Web: `http://localhost:<printed-web-port>/home`
- API liveness: `http://127.0.0.1:<printed-api-port>/v1/health`
- API readiness: `http://127.0.0.1:<printed-api-port>/v1/ready`
- Mailpit: `http://127.0.0.1:<printed-mailpit-port>`
- LM Studio: `http://127.0.0.1:1234/v1/models`
- Optional CPU embedding worker: `http://127.0.0.1:<printed-embedding-port>/health`

`local:smoke` checks liveness/readiness, all six product routes, and the
loaded accepted model identity. `local:doctor` is read-only and reports the
environment file mode, Compose containers, model, database identity/revision,
API/web, and Mailpit status. Service logs are private under the local state
directory. Operators can inspect them without printing credentials:

```bash
tail -n 100 "$HOME/Library/Application Support/Shanaya/local-product/logs/api.log"
tail -n 100 "$HOME/Library/Application Support/Shanaya/local-product/logs/worker.log"
tail -n 100 "$HOME/Library/Application Support/Shanaya/local-product/logs/web.log"
```

The complete synthetic account journey can be repeated against the running
local product stack with:

```bash
npm run test:browser:local-product
```

The Playwright configuration verifies the owner-only local environment file,
local database identity, recorded loopback web/API/Mailpit ports, local simulator,
and disabled memory/RAG gates before opening Chromium. The journey registers
and deletes a fresh `@example.com` account, uses the accepted local chat model,
and sends verification/reminder mail only to local Mailpit. Do not point this
command at another environment; it intentionally exercises live local data and
the currently approved model profile. If the journey fails after account
creation, its teardown retries deletion through the same Profile privacy flow
and fails the run unless the guest state is confirmed.

Authentication test accounts are created through the registration flow; the
verification message is available in Mailpit. Use synthetic identities only.

## Local catalog and reminders (Stage 2)

The local database now includes the explicit `0008_local_catalog` migration.
It adds catalog media, owner-scoped favourites, release announcements,
interests, reminder jobs, and the encrypted email outbox relationship. The
worker schedules due reminders and retries delivery through local Mailpit.
The worker does not migrate the database; apply future migrations through the
guarded `npm run local:migrate` workflow only.

The six original synthetic SVG illustrations and three fictional release
announcements can be listed and seeded with:

```bash
npm run local:catalog list
npm run local:catalog seed
```

The seed is idempotent and refuses to overwrite differing media files. The
operator command is restricted to synthetic local content; it is not an
external ingestion or content-rights workflow. Future real media requires
recorded ownership, commercial, derivative, embedding, and retrieval rights
before ingestion. Signed-in Moments and Discover state is server-backed;
guest demo state remains in browser storage. Unentitled full media returns a
server-side `403 entitlement_required`. Preview assets are locally stored,
authenticated and sandboxed; no real or exclusive media is included.

Create additional local content from operator-authored synthetic manifests.
`add-media` accepts title, collection, category, description, an existing
`required_plan` name, and two `#RRGGBB` colors. It generates a private local SVG
asset and creates a draft. `add-release` accepts an ISO-8601 timezone-aware
`release_at`, title, kind, category, description, an existing plan name, and
the UUID of an original synthetic hero media record. Releases also start as
drafts. Unknown fields, invalid plans/colors, and records that are not
original synthetic local content are refused.

```bash
npm run local:catalog -- add-media /path/to/synthetic-media.json
npm run local:catalog -- add-release /path/to/synthetic-release.json
```

For example, a media manifest is:

```json
{
  "title": "Velvet Garden",
  "collection": "Moments",
  "category": "Stories",
  "required_plan": "Free",
  "description": "An original synthetic local illustration.",
  "color_start": "#744d63",
  "color_end": "#dd9f9c"
}
```

The release manifest uses the same `title`, `category`, `required_plan`, and
`description` fields, plus `kind`, a timezone-aware `release_at`, and
`hero_media_id` set to the UUID returned by `add-media`.

Use the created record UUID with the publish commands below. These manifests
do not import external assets or establish content rights for future material.

The local catalog operator can inspect records and publish/archive only the
original synthetic assets:

```bash
npm run local:catalog list
npm run local:catalog publish-media <media-uuid>
npm run local:catalog archive-media <media-uuid>
npm run local:catalog publish-release <release-uuid>
npm run local:catalog archive-release <release-uuid>
npm run local:catalog list-reminders [failed]
npm run local:catalog retry-reminder <reminder-uuid>
```

Reminder status output omits owner IDs and recipient addresses. Retry accepts
only a failed reminder for an active account and an available original
synthetic release, requires no existing outbox entry, and refuses non-loopback
SMTP. The local worker schedules and sends the retry through Mailpit.

Knowledge ingestion, source-rights review, editorial publication, and worker
retry/cancellation use the separate local operator CLI documented in
[`KNOWLEDGE_OPERATIONS.md`](KNOWLEDGE_OPERATIONS.md). It refuses production
configuration and its status listings omit source bodies, evidence URIs, and
lease tokens. `npm run local:doctor` is the read-only local service health
view. The email/maintenance worker exposes sanitized status in its local log;
delivery retries are bounded, and failed Discover reminders can be inspected
or retried with the commands above.

The existing Free, Premium, and Premium Plus codes, names, and feature set
remain fixed. Quota descriptions follow the configured limits. Their current
displayed-price examples and quotas are the defaults. A development-only
operator may set local price examples and usage limits in the owner-only file
`~/Library/Application Support/Shanaya/local-product/membership-plans.json`;
the API loads it at startup. The operator command refuses production/test
environments, symlinks, unsafe file permissions, unknown plans, and invalid
limits. It never edits the defaults or enables real payments.

```bash
npm run local:plans -- show
npm run local:plans -- set premium --price-inr 499 --photos 22 --videos 5
npm run local:plans -- reset premium
```

After a change, restart the local app with `npm run local:down` and
`npm run local:up`. Changes affect local plan display and server-side
entitlement/quota checks. The simulator changes only an account's local
subscription state. Local synthetic test accounts are created through
registration, verified through Mailpit, and should use synthetic email
addresses only. There is no account-admin listing or bulk cleanup console.
Remove a local product account through its Profile privacy controls; isolated
test runners use fresh marked databases and drop only the exact database they
created after verifying its marker and OID.

Release reminders are opt-in. They schedule email one hour before release and
are delivered to the account's local development address through Mailpit.
There is no push notification implementation. Removing a reminder or turning
off release notifications cancels pending jobs and associated outbox mail.

## Membership and entitlements (Stage 3)

Migration `0009_membership_entitlements` adds account-scoped subscription,
event, and media-unlock records. Membership plans are served by the API with
the existing Free, Premium, and Premium Plus names, displayed prices, quotas,
and features preserved. The displayed prices are illustrative and are not
charged. A simulated usage period is 30 days; it is not a payment billing
cycle. Unlock limits and ownership are enforced by the API. A simulated
payment failure prevents new unlocks but leaves previously unlocked media
available. Cancellation takes effect at the end of the simulated period.

The local billing simulator is off by default and cannot be enabled in a
production environment. In the dedicated local environment, explicitly enable
it and restart the app:

```bash
npm run local:billing-simulator
npm run local:down
npm run local:up
```

Simulator operations are local API state transitions only: no card details,
payment provider, charge, or real payment event exists. Do not use this as a
production billing system. When migrating an existing database, first create
the guarded backup and then run `npm run local:migrate`; migrations do not run
automatically in API workers. Account export/deletion controls remain available.

Private memory is implemented behind an owner-reviewed privacy/security gate;
the [review packet](PRIVATE_MEMORY_REVIEW.md) records its current scope,
evidence, and remaining owner decisions.
Its local key can be provisioned without enabling the feature:

```bash
npm run local:memory-key
```

The key is generated into the owner-only private environment file and never
printed. `SHANAYA_PRIVATE_MEMORY_ENABLED` and
`SHANAYA_PRIVATE_MEMORY_PRIVACY_GATE_APPROVED` remain false by default; no
account has opted in. The owner-approved Profile notice is policy v2. Memory
is manual, encrypted, owner-scoped, exportable, and deletable, but it is not
connected to conversation generation. Do not enable the gate until key
recovery and backup-retention decisions are finalized and there is separate
activation approval. Ordinary-account RAG remains disabled.

The private-memory encryption key is stored in the mode-0600 local environment
and is intentionally excluded from database backups. A database restore can
recover encrypted note rows only when the matching key is restored separately
from an owner-controlled secret manager or other encrypted recovery mechanism
before the API starts. Losing the key makes those notes permanently unreadable;
replacing it does not decrypt old rows. Verify the recovered key against the
source environment before enabling the feature or accepting new notes. Never
copy the key into Git, a database dump, or an unencrypted backup directory.

Stage 5 adds explicit Alembic migration `0011_private_memory_vault`. The
dedicated local database was backed up before migration and now runs at this
head. Normal startup does not migrate databases.

## Stage 1 verification checkpoint

The dedicated local stack is running on loopback with PostgreSQL/pgvector,
Redis, Mailpit, FastAPI, the maintenance/email worker, Next.js, and the accepted
Task 005 model available through the user's existing LM Studio process. The
fresh local database reached Alembic head `0007_retrieval_snapshots`; no
existing test or evaluation database was used.

Verification completed on 2026-11-14:

- Backend unit tests: 900 passed, zero skipped.
- Frontend regression tests: 32 passed.
- TypeScript check and isolated production build: passed.
- Local doctor: private env/permissions, 3 healthy Compose services, API
  readiness, web response, database revision, Mailpit, and model identity
  passed.
- Local smoke: API liveness/readiness and all six screens returned HTTP 200;
  accepted model identity passed.
- Backup: custom PostgreSQL dump, private manifest, and SHA-256 verification
  created successfully.
- Restore rehearsal: verified backup restored into uniquely named disposable
  database and Alembic revision matched. The disposable database is retained;
  no database or volume was dropped.
- RAG remains disabled and the CPU embedding worker was not started.

## Stage 2 verification checkpoint

The local product database was explicitly backed up before migration and
advanced to `0008_local_catalog`; the independent integration stack was also
migrated and marked separately. The local synthetic catalog contains six
media records and three scheduled releases. A real Chrome journey registered
and verified a synthetic account through Mailpit, checked that Home did not
show browser-demo membership or quotas, saved and reloaded a server favourite,
saved Discover interests and an email reminder, and opened the account
reminder drawer. At 390 px, Home, Moments, Discover, and Profile had no
horizontal overflow. This is focused local QA, not a complete device or
assistive-technology audit.

The integration database is isolated on separate loopback ports and has its
own environment file and Compose volume. Destructive migration tests remain
behind their pre-existing explicit opt-in. See the current project test log
and Task 002/003 regression notes in `docs/CHANGELOG.md` for the full final
test counts; no skipped infrastructure test is described as passed.

The Compose PostgreSQL service uses the already-qualified, digest-pinned
PostgreSQL 17/pgvector 0.8.7 image and the existing read-only bootstrap script.

## Stage 3 verification checkpoint

The dedicated local database was backed up and advanced to
`0009_membership_entitlements`; the isolated integration database is also at
the same revision. Backend tests passed 1,002 with two explicit opt-in skips:
the destructive disposable migration roundtrip and live-model Task 006.3
evaluation. Frontend tests passed 37; TypeScript, OpenAPI drift and production
build passed. Existing Chromium regression passed 6/6. Focused local Chrome
checks exercised simulator upgrade, quota display, media unlock, payment
failure, prior-unlock retention, recovery, period-end cancellation, and a
390px Membership layout. Simulator actions were local only; no payment
provider was contacted. The full results are recorded in `CHANGELOG.md`.

## Profile privacy, export, and deletion (Stage 4)

Migration `0010_profile_privacy_controls` adds saved preferred language and
new-conversation mode, plus a minimal deletion-status record. Existing users
receive `Auto` defaults. New conversations use the selected default mode.
Language detection follows conversational evidence and explicit requests; the
saved language is used only as a fallback when the current message is unclear.

In Profile, enter the current password to download a JSON account export or to
deactivate/delete the account. Export reauthentication rotates the session and
includes profile/preferences, acknowledgements, conversation history, message
and generation status, favourites, Discover interests/reminders, membership
events, and media unlock history. Password hashes, session/CSRF values, auth
tokens, and encrypted outbox payloads are excluded. The export is generated
on demand, returned with `Cache-Control: no-store`, and downloaded by the
browser.

Deactivation revokes sessions and retains the account for email reactivation.
Deletion revokes sessions immediately and places the account in the worker's
cleanup queue. With the local maintenance worker running, the signed-out
Profile screen monitors status using a 30-day, same-site, HttpOnly status
cookie; no monitor token is stored in localStorage. If the worker is stopped,
the account remains pending and the UI reports/retries status when the service
returns. The worker records completion and then removes the primary account
and owned rows. Local operator backup files are separate and are never
automatically removed by account deletion. Provisional security metadata
retention remains 30 days.

This is local account-data functionality, not a reviewed production privacy
policy or a guarantee about external backups. Before a production deployment,
review retention, backup lifecycle, legal notices, and deletion SLOs.
