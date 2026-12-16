# Task 006.4 Phase B1.1 — Safety and Incident Closure

**Status:** corrective implementation and verification complete; owner review
required. Phase B2, ordinary-user RAG, and Task 007 remain unstarted.

## Root cause and impact

The destructive test was
`test_migration_upgrade_downgrade_upgrade` in
`apps/api/tests/integration/test_services.py`. It called `migrate("base",
"downgrade")`; that fixture routed Alembic through the same private
`SHANAYA_TEST_ENV_FILE` used by the integration and browser services. The
configuration only proved `environment=test`, a `_test` suffix, and a
non-default port. It did not prove the database was newly created, owned by
the test run, or separate from the shared integration/browser database.

The pre-incident connection resolved to loopback PostgreSQL `127.0.0.1:56437`,
database `shanaya_task0062_eval_test`, Alembic revision
`0007_retrieval_snapshots`. Alembic used the bootstrap role from the same
private test environment. The downgrade removed the public schema's
migration-managed tables and rows; the upgrade recreated the 19-table schema
empty. The table names and investigation details are recorded in the
[incident report](TASK_006_4_B1_1_INCIDENT_AND_SAFETY.md).

Confirmed current state of that affected database: revision
`0007_retrieval_snapshots`; users 0, conversations 0, messages 0, generations
0. Knowledge tables are visible in the catalog but their rows cannot be
counted using the application role. No count is guessed. No backup, dump,
snapshot, or export was found in the repository or `/tmp`; other task volumes
were not used as reconstruction sources. The former synthetic records are not
faithfully recoverable from available evidence. No restore was attempted.

## Safety correction

- The generic API test fixture now does a read-only current-revision check; it
  never runs Alembic against the API integration/browser database.
- Destructive migration testing is opt-in with
  `SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS=1` and an explicit
  `SHANAYA_MIGRATION_TEST_ADMIN_URL`. Missing opt-in skips the destructive
  case with an explicit reason; opting in without the admin URL fails closed.
- The migration fixture creates a random per-run DB on a loopback endpoint,
  refuses default port 5432 and protected DB identities, and writes a unique
  ownership marker in the database comment. Every destructive command and
  cleanup checks endpoint, database name, OID, marker, and protected identity.
- Alembic receives explicit target host/port/name and bootstrap credentials in
  its child environment. It runs one registered command once. A failure never
  retries or redirects to another endpoint. Cleanup only drops the still
  marked database created by that fixture, without `IF EXISTS` or `FORCE`.
- Added a separate digest-pinned, loopback-only Compose project definition in
  [`compose.migration-safety.yaml`](../compose.migration-safety.yaml). Its
  project-scoped volume and services are independent of all existing stacks.

The new real-service integration test performed upgrade → downgrade to base →
upgrade on a fresh marked database. In a direct preservation run, a separate
populated API test database was snapshotted before and after; both measurements
were users 151, conversations 119, messages 227, generations 96. The migration
DB was removed only after marker verification. No run-specific migration DB
remained.

## Branch and preservation

- Branch: `feature/migration-test-safety`
- Base: approved B1 checkpoint `dfc204e372ccad95c1325f504c475009edf34f76`
- Corrective commit: recorded below after commit creation.
- The original checkout, its staged `.gitignore`/`AGENTS.md`, Phase A/B1
  branches, model assets, private reviewer keys, and historical calibration
  artifacts were not modified. The separate verification stack's test rows
  and Mailpit messages remain; no data cleanup was run.

## Verification

- Migration-guard unit tests: **13 passed**.
- Disposable migration roundtrip and populated protected-database test:
  **1 passed**. Missing opt-in behavior was separately confirmed as **1
  expected skip**.
- Full API suite on the new isolated API test database: **983 passed, 1
  skipped**. The skip is the explicit Task 006.3 local-model evaluation opt-in.
- Embedding-worker suite: **17 passed**.
- Frontend: **32 passed**; TypeScript, OpenAPI drift check, and production
  build passed.
- Browser: **6 passed** on the final rerun. The first run had five passes and
  a first-registration mail wait timeout; a full rerun on the same isolated
  services passed all six scenarios.
- The separate verification stack was healthy (PostgreSQL, Redis, Mailpit),
  all host ports loopback-bound. The API test DB remained at
  `0007_retrieval_snapshots`; final counts after the full regression runs are
  users 222, conversations 177, messages 338, generations 144. In the direct
  migration-preservation check, its before/after counts were users 151,
  conversations 119, messages 227, generations 96. The original affected DB
  remained at its pre-correction counts listed above.

The first full API attempt used a test-only CORS allowlist inconsistent with
the existing test expectation (981 passed, one failed, one skipped). The
private test environment was corrected to an empty allowlist and the complete
suite rerun successfully. A separate test collection issue due duplicate
filenames and a session-scoped async fixture loop mismatch were also corrected
before the successful run.

## Backup recommendation and sign-off

Use a read-only inventory, custom-format `pg_dump` plus size/SHA-256 manifest,
and a restore rehearsal into a separate disposable database before any future
schema roundtrip. Restoring over an existing database requires explicit owner
approval. The detailed steps are in the [incident report](TASK_006_4_B1_1_INCIDENT_AND_SAFETY.md).

The destructive-test path is now isolated and the protected-database check is
verified. I recommend accepting the B1.1 engineering correction. Final sign-off
for the B1 milestone should record the owner's acknowledgment that the
pre-incident synthetic records are unrecoverable from currently available
evidence. This task makes no claim that the lost rows were restored.
