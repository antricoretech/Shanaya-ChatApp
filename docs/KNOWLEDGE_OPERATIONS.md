# Task 006 — Ingestion, Operations, and Database Rollback

## Operator workflow

The local operator workflow is: source registration → separate evidence-backed
review of commercial use, embedding, retrieval, and translation/derivative
rights → local acquisition → extraction → encoding/language validation →
checksum/deduplication → deterministic chunking → embedding → retrieval
evaluation → editorial approval → explicit publication. CLI operations are
private and local. There is no web crawler or admin UI. Registration manifests
cannot approve rights. A proposed, incomplete, or revoked source cannot be
embedded or published. Legacy aggregate approvals are not grandfathered into
the new per-right review ledger.

Jobs use stable source/document/revision checksums and a unique idempotency key.
Each completed stage is durable. Failures store a bounded safe error code,
increment a capped retry counter, and may resume only after validating that the
source checksum and pipeline version are unchanged. Logs include job IDs and
safe status/timing metadata, never document text, prompts, conversation text,
credentials, or raw database errors.

Updates create immutable revisions containing their own editorial metadata.
The prior active revision remains published while a replacement is prepared.
Publication is a separate explicit action after rights and editorial approval;
the metadata and active-revision pointer switch together. Depublication blocks
retrieval in both lexical and vector queries immediately. Removal transactionally deletes
content, chunks, and embeddings while preserving only the minimal audit event.
Embedding replacement writes a new version and switches the active version
only after evaluation.

## Local development and explicit migration

PostgreSQL stays on the exact existing 17.11 image digest. The multi-stage image
build adds pgvector v0.8.7 from pinned source commit
`f37c13f68b57d2c3472b2214fbcff699d6d34876`; the extension is compiled against
the same PostgreSQL image and only its extension files enter the runtime stage.
Its host port remains bound to loopback. Redis is unchanged. The extension is
created only by an explicit reviewed migration. API startup never migrates.

The normal API user remains the existing non-superuser application role. The
explicit migration reads bootstrap credentials and a random
`SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD` from the private local `.env`. Knowledge
tables belong to a NOLOGIN owner role; the application role has SELECT only on
the security-barrier published-content view. Operator scripts use the
restricted login role and switch to the no-login owner role for approved
operations. The CLI refuses the production environment. Never pass a
bootstrap/operator password on a command line or commit environment files.

The read-only status commands expose bounded source rights state, editorial
publication state, and job status/error codes. They intentionally omit source
body text, evidence URIs, lease tokens, prompt content, and credentials:

```bash
KNOWLEDGE_ADMIN=apps/api/scripts/knowledge_admin.py
KNOWLEDGE_ENV="$HOME/Library/Application Support/Shanaya/local-product/.env"
uv run --project apps/api --locked python "$KNOWLEDGE_ADMIN" \
  --env-file "$KNOWLEDGE_ENV" list-sources --limit 50
uv run --project apps/api --locked python "$KNOWLEDGE_ADMIN" \
  --env-file "$KNOWLEDGE_ENV" list-documents --limit 50
uv run --project apps/api --locked python "$KNOWLEDGE_ADMIN" \
  --env-file "$KNOWLEDGE_ENV" list-jobs --status failed --limit 50
```

Review the rights evidence outside the listing before any decision. Commands
that approve rights/editorial review, publish, de-publish, remove, retry, or
cancel still require explicit source/document/job identifiers and reviewer
note codes. A retry is allowed only for an eligible failed job with unchanged
source and pipeline inputs and remaining attempts. The tool is a private local
operator interface, not a web admin API.

## Backup, restore, and rollback before image changes

Before switching the development PostgreSQL image, first inspect `docker
compose ps`, the Compose project, and the named volume. Do not use `down -v`,
`volume rm`, prune, or replace the volume. Create a protected backup directory
outside the repository with mode 0700. While the current database is healthy,
write a custom-format database dump and a globals/roles dump to mode-0600 files;
record `pg_dump --version`, `pg_restore --version`, server version, Compose
project, volume name, current migration head, and file SHA-256. Confirm the dump
is non-empty and `pg_restore --list` can read it. Keep a second verified copy
before any image transition.

Test restore in a separate Task 006 Compose project with a new database and
new named volume; never restore over the development database. Restore globals
with the bootstrap superuser, create an empty database, restore the custom
dump, verify account/conversation/generation row counts and the Alembic head,
then apply the new migration in that isolated copy and verify vector operations
and existing API checks. Keep the old volume and old image available throughout.

Rollback before migration: stop only the Task 006 development Compose project,
point Compose back to the exact prior PostgreSQL image and retain the same
volume. Because both images use PostgreSQL 17, this is a same-major image
rollback; still confirm startup and migration head. If the new migration has
already run, do not drop the extension or knowledge tables blindly. Stop writes,
take another verified dump, switch back to the previous image only if it can
load the current data directory, and restore the pre-migration dump into a new
isolated volume. Reconcile or preserve new knowledge records separately before
any authorized rollback. No procedure deletes the source volume.

The Task 006 isolated restore used a separate PostgreSQL 17.11 Compose project
and new named volume. Mode-0600 custom-format and globals dumps were checked for
nonzero size and `pg_restore --list` readability. A synthetic account,
conversation, and failed-generation row were present before backup. The
restored database reported Alembic head `0004_knowledge_base`, counts of
1 user/1 conversation/1 generation, and pgvector 0.8.7. A migration
downgrade/upgrade roundtrip passed separately against the isolated test
service. No existing development or Task 002 volume/image was changed.

When restoring globals into a cluster initialized with a distinct temporary
superuser, PostgreSQL 17 may reject the dumped operator-membership grant unless
the restored `postgres` role has the grantor's admin option. In the isolated
restore, after global role definitions were loaded, the bootstrap superuser
granted `ADMIN OPTION` on `shanaya_knowledge_owner` to `postgres`, then replayed
the dumped membership grant. Review role attributes before doing this in any
real recovery; never grant extension or superuser privileges to the API role.

## Recovery and deletion

For failed ingestion, retry with the same idempotency key after confirming the
stage inputs. For a bad publication, de-publish first, confirm no retrieval
query returns the revision, then delete under the approved removal procedure.
For a faulty embedding release, switch back to the prior compatible active
embedding version; do not change source revisions or the chat model profile.

## Task 006.1 worker lifecycle and snapshot behavior

Migrations `0005_knowledge_governance`, `0006_embedding_jobs`, and
`0007_retrieval_snapshots` extend the reviewed Task 006 schema. Apply or roll
them back only through explicit Alembic commands after a verified backup; the
API never migrates on startup. Test upgrade/downgrade roundtrips on an isolated
database before considering a real environment.

The embedding job worker is a separate operator process and talks only to a
loopback HTTP service. Start one controlled job with:

```bash
uv run --project apps/api --locked python apps/api/scripts/knowledge_admin.py \
  --env-file apps/api/.env embedding-worker \
  --worker-url http://127.0.0.1:9100 --worker-id local-operator --once
```

Omit `--once` to drain currently queued work; the command exits when no job is
available. PostgreSQL claims and leases establish job ownership. The local
embedding service holds a process-lifetime singleton lock before model load and
a host-wide OS execution lock during every query/document inference request.
The bounded queue defaults to one waiting request and rejects excess work. If
the client disconnects during synchronous PyTorch inference, the service
fail-stops; its parent supervisor waits for process exit before restart, so the
kernel releases the physical execution lock only after the old operation has
terminated. The process reloads the same pinned model. This may repeat compute;
it does not promise exactly-once inference. A stale worker token cannot renew or
persist results after another worker reclaims the job, and the database unique
vector key prevents duplicate committed rows. `cancel-job` cancels a queued job
immediately and requests cancellation for an active job;
`retry-job` is available for an explicitly failed eligible job with attempts
remaining. Job output and logs avoid source text and vectors. Restart control
is owned by the embedding-service supervisor; API workers never load the model.

Every generation stores its retrieval policy/version and selected immutable
passage, revision, source, and content-hash references without the raw user
query or passage body. A retry rehydrates those exact references. Rights
revocation, depublication, revision replacement, or embedding-version change
causes final commit to fail closed if a selected reference is no longer
authorized. A new request can retrieve under current policy. Citation IDs such
as `[K1]` are checked against the exact selected passage list, but that structural
check does not evaluate factual entailment.
