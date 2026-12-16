# Task 006.4 Phase B1.1 — Migration-Test Incident and Isolation

## Incident summary

The data-loss incident was caused by
`apps/api/tests/integration/test_services.py::test_migration_upgrade_downgrade_upgrade`.
It called `migrate("base", "downgrade")` through the generic `migrate`
fixture and then upgraded the same target. The fixture accepted a test
environment, `_test` database suffix, and non-default ports, but it had no
per-run database, ownership marker, database identity pin, or destructive
opt-in.

The run used `SHANAYA_TEST_ENV_FILE` to select a private temporary test
environment file outside Git (the sensitive file path is omitted here).
`tests/integration/conftest.py` loaded it as `integration_settings`; the
`migrate` fixture exported that same file as `SHANAYA_ENV_FILE` to Alembic.
The Alembic migration environment read `SHANAYA_POSTGRES_USER` and
`SHANAYA_POSTGRES_PASSWORD` from that file for its bootstrap connection.
Read-only settings inspection confirmed `environment=test`, host `127.0.0.1`,
port `56437`, database `shanaya_task0062_eval_test`; the same
`SHANAYA_TEST_ENV_FILE` selector is consumed by integration and browser test
services. Thus the migration roundtrip and ordinary API/browser checks shared
one PostgreSQL database.

The test validated configuration labels, not ownership or disposability. It
therefore treated a pre-existing shared test database as safe for downgrade.
The downgrade removed all migration-managed public tables and their rows, then
the upgrade recreated the schema empty. Current read-only inspection reports
revision `0007_retrieval_snapshots`, 19 public tables, and zero rows in users,
conversations, messages, and generations. The restricted application role
cannot count knowledge tables; no value is inferred for those tables.
The recreated public tables are `account_acknowledgements`,
`alembic_version`, `auth_tokens`, `conversations`, `email_outbox`,
`generations`, `knowledge_chunk_embeddings`, `knowledge_chunks`,
`knowledge_document_revisions`, `knowledge_documents`,
`knowledge_embedding_model_versions`, `knowledge_ingestion_jobs`,
`knowledge_review_events`, `knowledge_source_permission_reviews`,
`knowledge_sources`, `messages`, `sessions`, `user_preferences`, and `users`.

Redis and Mailpit were not involved in this destructive DDL and their existing
services/volumes were not altered by this corrective task.

## Recovery assessment

Read-only inventory found no SQL dump, PostgreSQL backup, snapshot, or export
artifact in the repository or `/tmp`. Existing Docker volumes are live data
stores, not recorded backups. Other task volumes were not queried or used as
reconstruction sources. No restoration was attempted. The prior synthetic
records are not faithfully recoverable from the evidence available here;
re-running fixtures would create new records and would not restore the old
ones. A snapshot or backup outside the inspected locations remains unknown.

No current database was restored or overwritten. The affected database stays
at its current migration head with the observed row counts above.

## Destructive-test inventory

- `test_migration_upgrade_downgrade_upgrade` was the only test invoking
  Alembic downgrade. It is replaced with a separately allocated migration DB.
- `test_explicit_commit_rollback_and_session_cleanup` creates a UUID-named
  scratch table and drops that same table in `finally`; it does not invoke
  migration DDL or touch another table.
- Repository test/script scan found no other `DROP DATABASE`, `DROP SCHEMA`,
  `TRUNCATE`, `drop_all`, or Alembic downgrade invocation. Migration revisions
  contain normal downgrade operations, but no remaining test harness routes
  them at the API integration database.

## Corrected isolation design

The normal API integration fixture now performs a read-only check of the
current Alembic revision. It never runs `alembic upgrade` or `downgrade` on the
integration/browser database. The roundtrip test requires
`SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS=1` and an explicit
`SHANAYA_MIGRATION_TEST_ADMIN_URL`; missing configuration fails closed (the
test is reported skipped when the explicit opt-in is absent).

The fixture creates a cryptographically random, per-run database name on an
explicit loopback PostgreSQL endpoint. It refuses port 5432, the maintenance
database, existing names, the protected integration DB, and any target not
created during the current fixture. A PostgreSQL database comment contains a
unique run marker. Before every Alembic operation and cleanup, the fixture
rechecks the connection endpoint, database name, database OID, marker, and
protected database identities. Alembic receives a generated environment
whose DB host, port, name, application role, and bootstrap role/password are
explicitly pinned to that one target. A failed command is surfaced once; no
retry or alternate endpoint is attempted. Cleanup drops only the still-marked
database created by the active fixture, without `IF EXISTS` or `FORCE`.

The API integration/browser service is a separate database and is never
selected for downgrade. The live preservation test snapshots its user,
conversation, message, and generation row counts, runs the fresh database
roundtrip, and confirms those counts are unchanged. Knowledge row counts are
not required for the guard test and remain inaccessible to the app role.

Verification used a fresh separate Compose project and project-scoped
PostgreSQL volume configured by [`compose.migration-safety.yaml`](../compose.migration-safety.yaml).
Its PostgreSQL, Redis, SMTP, and Mailpit ports were bound only to loopback.
The destructive migration test used one unique marked database within that
server; the API integration/browser database was a distinct database and was
not selected for downgrade. Before and after an additional roundtrip against
the populated protected API test database, the counts were unchanged: users
151, conversations 119, messages 227, and generations 96. The run-specific
migration database was removed by marker-verified cleanup. The separate API
test database, synthetic rows, Redis data, and Mailpit messages remain in the
new project volume and were not cleaned up.

For a repeatable local run, prepare a private environment file (outside Git)
with the Compose settings, API test settings, and
`SHANAYA_MIGRATION_TEST_ADMIN_URL` pointing at the loopback `postgres`
maintenance database on the dedicated service. Use a unique Compose project
name and start it with:

```sh
docker compose --project-name shanaya-migration-safety-<run-id> \
  -f compose.migration-safety.yaml --env-file <private-env-file> up -d --wait
```

On the fresh API database, run the one non-destructive initial migration:

```sh
SHANAYA_ENV_FILE=<private-env-file> uv run --project apps/api --locked \
  alembic -c apps/api/alembic.ini upgrade head
```

Then run tests through `apps/api/scripts/run_isolated_tests.py`. The runner
reads the admin URL from the private file, clears ambient `SHANAYA_*` database
overrides from the child environment, and does not print credentials:

```sh
SHANAYA_TEST_ENV_FILE=<private-env-file> \
SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS=1 \
uv run --project apps/api --locked python apps/api/scripts/run_isolated_tests.py \
  tests/integration/test_disposable_migration_database.py
```

Use the same command with no path to run the full API suite. Without opt-in,
the destructive case reports an explicit skip. The API database must be
pre-migrated; normal API suite setup only inspects its current head.

## Backup procedure for future schema experiments

1. Inventory the database endpoint, name, OID, revision, table counts, and
   owning service/project using read-only queries. Record the inventory before
   the experiment.
2. Create a `pg_dump --format=custom` artifact to a new owner-only path. Record
   source endpoint/name/OID, revision, timestamp, dump size, and SHA-256 digest
   in a separate manifest. Do not overwrite an existing dump.
3. Restore that artifact only into a new disposable database and verify its
   revision, expected schema, and selected table counts. This is a restoration
   rehearsal, not a restore over the source.
4. Any restore over an existing database requires explicit owner approval,
   a separately verified backup, a maintenance window, and a post-restore
   comparison. No implicit restore is allowed.
5. Assign an owner and retention date to backup artifacts; keep secrets,
   dumps, and credentials outside Git with restricted permissions. Retain
   audit metadata after expiry without retaining expired data.

## Verification status

The report at Task 006.4 B1.1 closeout records the isolated migration
roundtrip, protected counts, API/worker/frontend/browser checks, and any
remaining infrastructure skips. No Task 006.4 Phase B2, RAG promotion, or
Task 007 work is part of this corrective task.
