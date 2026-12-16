# Task 006.4 Phase A Evidence

**Status:** implementation and local verification complete; awaiting owner
review. Phase A did not enable user-facing RAG, recruit reviewers, create a
large corpus, or start Task 007.

## Git and preserved work

- Branch: `feature/rag-reliability-phase-a`.
- Approved base: `f6d00f5853ab32297b6a070dbbde016accd29179`.
- Dedicated reviewer-key mitigation commit: `b9af2a8beeea69abe53cac80d42a5f001e5c7a06`.
- The remaining Phase A changes are recorded in the selective implementation
  commit listed in the completion report.
- The source checkout, its staged `AGENTS.md`/`.gitignore`, tracked `.next`,
  generated dependencies, Task 006.2/006.3 branches, Compose configuration,
  and model weights were not changed. Regression tests used the existing
  isolated Task 006 test services and may leave synthetic browser accounts and
  test mail in those services; no cleanup was run to avoid deleting data.
- Existing untracked Task 006.3 calibration artifacts remain preserved and are
  intentionally excluded from the Phase A commits.

## Reviewer-key protection

The untracked Task 006.3 assignment key was copied byte-for-byte into the
owner-only directory outside the repository, checked by digest, and assigned
mode `0600`; the directory is mode `0700`. Its active-tree copy was removed
only after verification. No key contents are included here. The inherited Task
005.1 mapping was copied and verified before a dedicated commit removed it from
the active branch tree. Git history was not rewritten; the historical mapping
is treated as compromised. The restricted local audit contains metadata only.

The quality-review preparation workflow now creates unpredictable mappings in
the private directory, refuses unsafe paths/overwrites/symlinks, and supports
deterministic assignments only in isolated tests. Task 006.3's historical v1
packet remains intact; a separately randomized v2 synthetic packet and blank
score sheet were prepared but not shared or rated. No reviewers were contacted.

## Embedding service reliability

The embedding service acquires one owner-only host singleton lock before model
loading and one shared `flock` for every physical query/document operation. A
bounded queue and a single execution slot cover all HTTP inference entry
points. Requests over the queue limit are rejected. If an uninterruptible
PyTorch call is cancelled or times out, the service exits while holding its
execution lock; the supervisor waits for process exit before restart. Kernel
lock release therefore follows thread/process termination. Restart attempts
are bounded. The service is a single-host local design, not a distributed
coordinator.

The API's PostgreSQL job lease and fencing remain separate from physical
inference exclusivity. Short claim/renewal/persistence transactions do not
span model calls. Lease loss or renewal failure prevents the current claim from
committing. Vector insertion and job completion are transactionally fenced and
use the unique `(chunk_id, embedding_version_id)` key. A crash may repeat model
computation; exactly-once computation is not claimed.

### Separate properties

1. **Exclusive job ownership:** PostgreSQL advisory admission and durable lease
   tests passed, including competing processes and stale completion fencing.
2. **Exclusive local physical inference:** cross-process OS-lock tests passed;
   the singleton rejects a second model service; hard process death releases
   both OS locks. A real pinned CPU service query completed successfully.
3. **Durable vector idempotency:** persistence failure left no partial vector
   rows, retry committed one row, duplicate insertion was ignored, and stale
   lease/fingerprint cases failed closed. This is idempotent fenced persistence,
   not exactly-once physical computation.

No separate model inference subprocess is created: PyTorch inference runs in a
thread in the supervised service process. The disconnect fault-injection test
verifies whole-process fail-stop and lock release instead of attempting unsafe
thread cancellation.

## Fault-injection coverage

- Bounded queue rejection, cross-route shared admission, and no early slot
  release after cancellation: passed.
- Two OS processes competing for one physical slot: passed.
- Service singleton conflict, normal/exception lock release, and hard process
  death during lock ownership: passed.
- Hung synthetic inference plus disconnected client: service exited with the
  expected fail-stop code and released admission; passed.
- Bounded supervisor restart and single signal forwarding: passed.
- Database process contention, expired/replaced leases, stale fencing,
  interruption/process death during inference, no partial vectors, duplicate
  vector idempotency, version/fingerprint mismatch, lease renewal failure, and
  persistence failure/retry: isolated integration tests passed.
- A separate child-process injection exited after successful embedding and
  immediately before the first vector write. PostgreSQL rolled back the
  in-flight transaction; recovery reclaimed the lease and committed one vector.

## Resource observation

One short local check used the approved pinned model on CPU and a single
synthetic query; no model/configuration changes were made. The query returned
1024 dimensions in about `0.162 s`. An 11-sample monitor window observed 62%
system free memory, `0.0 MiB` swap growth from a `2020.25 MiB` starting level,
and `1325.12 MiB` maximum reported process peak RSS (the health endpoint first
reported a lower peak before the query). No queue failures, restarts, or
safe-stop trigger occurred. These are a smoke observation, not an endurance
or capacity qualification. The monitor was stopped by operator interrupt.

## Corpus and qualification preparation

`docs/evaluation/task0064/development-corpus-plan.md` and blank source/topic/
review templates define an approximately 30-independent-topic development
framework using only authorized or explicitly synthetic content. No source
rights are asserted and no corpus content was created. The plan preserves
topic-group splits, historical pilot evidence, and the agreed acceptance
thresholds, sample-size requirements, and pooled 200-pair browser study design.
The full held-out qualification set remains subject to separate approval.

## Verification

- Backend: **965 passed, 1 skipped**. The skip is the explicit opt-in live
  Task 006.3 grounded-chat model evaluation; no live RAG run was made here.
- Reviewer-key/reblind focused tests: **16 passed**.
- Embedding worker suite: **14 passed**.
- Real CPU embedding smoke: **1 synthetic query passed**; not a qualification
  run.
- Frontend: **32 passed**; browser: **6 passed**; TypeScript passed; OpenAPI
  drift check passed; isolated production build passed.
- Alembic upgrade/downgrade/upgrade integration test passed; current database
  revision is `0007_retrieval_snapshots`.
- Frontend checks ran from a disposable source copy because generated `.next`
  and `node_modules` trees are tracked in the original checkout and must remain
  untouched. The first browser attempt queried the wrong Mailpit port and was
  interrupted; the corrected isolated run passed all six scenarios.

## Dependencies before wider evaluation

Owner approval is still required for original content authoring, commercial and
derivative rights decisions, qualified language/editorial reviewers,
recruitment/compensation and external packet sharing, and the scale of the full
qualification study. Commercial embedding rights remain unresolved. No human
ratings or editorial approval are claimed.
