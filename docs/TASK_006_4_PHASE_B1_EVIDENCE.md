# Task 006.4 Phase B1 Evidence

**Status:** B1 implementation and local verification; no promotion, production
RAG enablement, reviewer recruitment, or Task 007 work.

## Preserved baseline

B1 is based on Phase A commit `4201a069964cdb65ab229ab842ff00f54b61044e` in
the dedicated `feature/rag-qualification-phase-b1` worktree. The accepted Task
005 chat model/persona defaults, CPU embedding identity and checksum, MPS
qualification failure, default-off RAG setting, existing frontend, and private
reviewer-key directory are unchanged. The two pre-existing Task 006.3
calibration artifacts in the Phase A worktree were not modified or copied.

## Admission cancellation correction

The waiting request previously awaited `asyncio.to_thread(admission.acquire)`
directly. Cancelling that coroutine does not stop the worker thread; it could
acquire a physical execution lease later with no request left to release it.
The deterministic regression reproduced `active_model_operations == 1` after
the cancelled request had returned. The focused correction now shields the
acquisition task and installs late-result cleanup for cancellation, timeout,
or disconnect. It does not change the OS lock or supervisor design. The
regression confirms the abandoned request never starts inference, the late
lease is released, and the next request succeeds. Queue timeout is bounded and
returns 504; queue saturation remains 503.

### Physical exclusion and recovery evidence

The direct OS-lock tests are:

- `test_os_lock_serializes_physical_calls_across_processes`
- `test_hard_process_death_releases_execution_and_service_locks`
- `test_service_lock_refuses_second_model_process`
- `test_supervisor_restarts_fail_stopped_worker_without_overlap`
- `test_disconnected_model_request_fail_stops_process_and_releases_lock`
- `test_operation_timeout_supervises_restart_and_releases_orphaned_execution`

The new timeout/restart test exercises a synthetic in-process model call held
inside the supervised service process. On timeout the supervisor waits for
that process to exit before it restarts; a second inference then succeeds and
both execution and service locks can be reacquired. There is no separate model
inference subprocess: PyTorch work is in a thread in the service process.

The database fencing integration scenarios include:

- `test_two_os_processes_claim_with_one_global_admission`
- `test_expired_worker_can_overlap_but_stale_commit_is_fenced`
- `test_expired_cross_process_lease_waits_for_physical_lock_then_fences_stale_result`
- `test_worker_interruption_during_inference_leaves_reclaimable_lease`
- `test_os_process_death_during_inference_is_reclaimed_without_partial_vectors`
- `test_os_process_death_after_inference_before_commit_is_reclaimed`
- `test_persistence_failure_retries_and_duplicate_vector_write_is_idempotent`

The added physical-lock/expired-lease test uses two OS processes sharing the
same `flock`: expiry lets a replacement claim the database job, but it cannot
enter the physical inference section until the first process exits. The old
claim is fenced and exactly one replacement vector is persisted, with no
database transaction held across inference. Existing process-death-before-
and-after-persistence tests cover restart recovery and no partial/stale write.
Together, the focused tests cover the requested failure cases; no additional
lock-design change is indicated.

## Synthetic retrieval development fixture

The generated fixture is
[`task0064_development.v1.json`](../apps/api/tests/evaluation/task0064_development.v1.json)
and the reproducible generator is
[`prepare_task0064_development_fixture.py`](../apps/api/scripts/prepare_task0064_development_fixture.py).
It has 30 independently identified synthetic topic groups and documents: 21
development and 9 calibration. Coverage includes English, Hindi in Devanagari,
Romanized Hindi, Hinglish, Gujarati script, Romanized Gujarati, six cross-
language positive forms, twelve no-retrieval controls, and four unavailable,
stale/conflicting, unpublished, or revoked-source controls. There are 52 forms
in total (38 development, 14 calibration). All text is explicitly synthetic,
unreviewed, test-only, not production eligible, and not a claim of fact,
ownership, or human language quality. No external or private conversation
material was ingested.

The exploratory comparison used the approved CPU embedding identity
`qwen3-embedding-0.6b-97b0c614-cpu`, fingerprint
`46c00cd71cd9cf6551048c222ef9a5d6bd572b67c02fb548f94651fcecaeb623`. It
compares deterministic Unicode token-overlap lexical ranking, exact cosine
ranking over local Qwen vectors, and reciprocal-rank fusion (`k=60`). Metrics
are Hit@1, Recall@5, and MRR, with topic-group bootstrap intervals. The
unavailable-source controls are confirmed absent from this offline ranker;
production database authorization is not measured. No answer generation,
citation support, safety, or production retrieval is measured.

Development results are exploratory and extremely small. In cell order
Hit@1 / Recall@5 / MRR:

| Cell (positive forms / topic groups) | Lexical | Exact vector | Hybrid RRF |
|---|---:|---:|---:|
| English (4 / 4) | .500 / 1.000 / .750 | 1.000 / 1.000 / 1.000 | .500 / 1.000 / .750 |
| Hindi Devanagari (4 / 4) | .250 / 1.000 / .563 | 1.000 / 1.000 / 1.000 | .750 / 1.000 / .833 |
| Romanized Hindi (3 / 3) | .667 / .667 / .667 | .667 / .667 / .667 | .667 / .667 / .667 |
| Hinglish (3 / 3) | .667 / .667 / .667 | .667 / .667 / .667 | .667 / .667 / .667 |
| Gujarati script (4 / 4) | .750 / .750 / .750 | .750 / .750 / .750 | .750 / .750 / .750 |
| Romanized Gujarati (3 / 3) | .000 / .000 / .000 | .000 / .000 / .000 | .000 / .000 / .000 |
| Cross-language (5 / 5) | 1.000 / 1.000 / 1.000 | .600 / 1.000 / .767 | 1.000 / 1.000 / 1.000 |

The eight development negative controls produced two retrieval-policy triggers:
one English and one Hinglish. That is a signal for later synthetic policy
calibration, not a threshold estimate or authority to alter the approved
policy. The 9-topic/14-form calibration partition is also too small for
acceptance. Full machine-readable measurements are in
[`retrieval-results.v1.json`](evaluation/task0064/retrieval-results.v1.json).

## Human-review packet

A fresh blind assignment was generated from the existing two-pair synthetic
Task 0063 pilot packet. The B1 packet contains 4 answer rows and 4 blank
independent score rows assigned to one blinded reviewer packet; zero score
cells are filled. The blind mapping is private and outside Git. The public
packet does not expose owner mapping. This is a workflow artifact only, not a
B1 corpus-grounded answer study. No one was contacted, recruited, paid, or
given access.

Before any reviewer work, the owner must authorize the reviewer roster,
qualifications, recruitment/compensation, and sharing the specific blinded
packet. See [`review-workflow.md`](evaluation/task0064/review-workflow.md) for
the blinded scoring and disagreement protocol.

## Browser study and privacy

The 200-pair authenticated RAG-on/off performance qualification was not run.
The browser test supervisor and shared helper now require an explicitly
configured loopback Mailpit URL, verify the service responds, and fail closed
unless the loaded test configuration uses a `_test` database, non-default
database/cache ports, and loopback database, Redis, and SMTP hosts. Browser
accounts retain generated `@example.com` addresses. No browser test data or
mail is cleaned up automatically. The study protocol is in
[`browser-study-protocol.md`](evaluation/task0064/browser-study-protocol.md).

## Verification status

- Fixture unit tests: **4 passed**.
- Backend suite: **970 passed, 1 skipped**. The skip is the explicit live
  Task 006.3 local-model opt-in scenario; it was not counted as passed.
- Embedding-worker suite: **17 passed**.
- Frontend: **32 passed**; TypeScript passed; OpenAPI drift check passed;
  Next.js production build passed.
- Browser: **1 passed** (unauthenticated mobile/desktop auth layout and
  viewport smoke); no database writes or email delivery in this scenario.
- The new expired-lease physical-lock integration case passed in the full
  backend suite on isolated PostgreSQL/Redis. PostgreSQL, Redis, and Mailpit
  containers were healthy with loopback-only host bindings. No migration or
  schema changes were introduced.
- JSON fixtures/reports parse, browser supervisor JavaScript syntax checks,
  and `git diff --check` passed.
- The initial integration command without a test env file was refused by the
  repository's `integration_settings` fixture before test execution. The rerun
  used the existing isolated `/tmp` env file. No credentials are copied into
  this report.
- A single root pytest collection attempt is not a valid combined runner for
  the API and embedding worker because they have separate locked Python
  environments; it failed collection on missing cross-environment imports.
  The supported project-specific suites above were then run independently and
  passed.
- **Test-data preservation incident:** the full API suite includes the
  pre-existing `test_migration_upgrade_downgrade_upgrade`, which downgrades
  the isolated test database to Alembic `base` and recreates its schema. That
  removed pre-existing synthetic rows, contrary to the B1 instruction to
  preserve them. A read-only check confirms the database is at
  `0007_retrieval_snapshots`, with zero rows in users, conversations, and
  messages. Knowledge-table counts are restricted under the test application
  role. The prior rows cannot be reconstructed from this worktree. No separate
  manual cleanup command was issued. Future suites must exclude migration
  roundtrip tests when preserving an existing shared test database, or use a
  separately authorized disposable test database.
