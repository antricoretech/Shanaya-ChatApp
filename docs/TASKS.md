# Shanaya App Tasks

## Task 006.4 Phase B1.1 — migration-test safety (engineering complete; owner review pending)

- [x] Trace the destructive roundtrip to the shared integration/browser
  database and record confirmed impact, unknown knowledge-table counts, and
  recovery limits without exposing credential paths or values.
- [x] Move downgrade/upgrade roundtrip to a new per-run DB with explicit
  opt-in, endpoint/identity checks, database OID, and a verified owner marker.
- [x] Make the ordinary API suite migration preflight read-only and test that
  migration commands do not touch protected API database rows.
- [x] Add negative guard tests, no-retry checks, an isolated loopback Compose
  stack, and a reusable backup/snapshot procedure.
- [x] Verify migration roundtrip on a fresh DB; preserve a separate populated
  DB during the direct roundtrip at users 151, conversations 119, messages
  227, generations 96; final isolated regression DB counts are documented in
  the completion report.
- [x] Run 983 API tests (1 explicit live-model skip), 17 worker tests, 32
  frontend tests, TypeScript, OpenAPI drift, production build, and six browser
  tests; record results in `docs/TASK_006_4_B1_1_COMPLETION.md`.
- [ ] Owner review and acknowledgment of the unrecoverable pre-incident test
  rows before final B1 sign-off.
- [ ] Do not begin Phase B2 or Task 007 without separate authorization.

## Task 006.4 Phase B1 — reliability and qualification preparation

- [x] Reproduce and fix late admission-lease leakage on waiting cancellation,
  timeout, and disconnect without changing the physical lock design.
- [x] Verify cross-process exclusion, expired-lease replacement/fencing,
  supervised timeout restart, process death, cancellation, and idempotent
  persistence with deterministic synthetic tests.
- [x] Prepare a 30-topic synthetic-only development/calibration fixture
  (21/9), with multilingual, cross-language, negative, and unavailable-source
  controls; compare lexical, exact-vector, and hybrid ranking exploratorily.
- [x] Prepare a fresh blinded two-pair synthetic review packet with blank
  score rows; keep owner mapping private and do not contact or share with
  reviewers.
- [x] Add fail-closed loopback/test-environment checks for authenticated
  browser-test services and document the 200-pair study protocol.
- [x] Run scoped regression gates and record exact results in
  `docs/TASK_006_4_PHASE_B1_EVIDENCE.md`: 970 API passed/1 opt-in skipped, 17
  worker passed, 32 frontend passed, TypeScript/OpenAPI/build passed, and one
  isolated browser layout smoke passed.
- [ ] Obtain owner review before any broader sealed qualification, reviewer
  recruitment/sharing, RAG promotion, or Task 007.
- [ ] Keep Task 005 defaults and ordinary-user RAG default-off.

## Task 006.4 Phase A — reliability and review-key safeguards (approved)

- [x] Create the approved isolated branch from the Task 006.3 baseline and
  preserve the original checkout and user-owned generated/staged files.
- [x] Secure the Task 006.3 reviewer key, remove the inherited Task 005.1 key
  from the active tree in a dedicated commit, and leave history unchanged.
- [x] Move review-key creation to private owner-only storage and reblind the
  synthetic pilot without sharing it or fabricating scores.
- [x] Add one local embedding service, bounded queue, host execution lock,
  fail-stop cancellation, bounded process supervision, and resource monitor.
- [x] Prepare the development-corpus and sealed-study templates only; no corpus
  content, external recruitment, or full qualification run was created.
- [x] Run backend database/integration and embedding-worker regressions; finish
  frontend, browser, contract, build and type checks and record limitations in
  `docs/TASK_006_4_PHASE_A_EVIDENCE.md`.
- [ ] Obtain owner review of Phase A evidence before any later phase.
- [ ] Keep ordinary-user RAG disabled; do not start Task 007 without approval.

## Task 001 — Frontend Foundation

- [x] Preserve the existing Modern Romantic Noir design and prototype content.
- [x] Split the application into six dedicated App Router routes.
- [x] Redirect `/` to `/home` and retain desktop and mobile navigation.
- [x] Extract reusable shell, navigation, chat, gallery, release, membership, usage, modal, and toast components.
- [x] Define domain types and validate browser persistence, including migration from the first prototype shape.
- [x] Define a typed API client interface without connecting a backend.
- [x] Improve modal focus behavior, Escape handling, and media card Space-key support.
- [x] Add Vitest and React Testing Library coverage for requested behavior.
- [x] Run tests, TypeScript checks, and the production build.
- [x] Complete manual responsive visual QA (all eight checks confirmed passed by the user during Task 001 approval).
- [x] Document the frontend structure and next milestones.

## Task 002 — Backend Foundation (approved)

- [x] Approve the foundation plan and preserve the approved frontend in a selective checkpoint.
- [x] Create `feature/backend-foundation` from checkpoint `9403e2bc604bf8acc5502c7a8cf1c764e8fe4f46`.
- [x] Add Python 3.12, FastAPI/Pydantic v2, async SQLAlchemy/asyncpg, Alembic, Redis asyncio, and locked uv dependencies.
- [x] Implement `/v1/health` and `/v1/ready`, JSON errors, request IDs, safe logging, explicit CORS, and session/resource lifecycle.
- [x] Add an empty Alembic baseline and digest-pinned, loopback-bound PostgreSQL 17/Redis Compose services.
- [x] Generate OpenAPI and TypeScript transport contracts; verify drift detection.
- [x] Pass all 51 backend tests (39 unit, 12 integration), zero skipped.
- [x] Pass all 10 frontend regression tests, TypeScript, and production build in an isolated source copy.
- [x] Verify live HTTP health/readiness, migration gating, service versions, and non-superuser database access.
- [x] Update development, architecture, Git preservation, and verification documentation.

## Task 003 — Authentication & Conversation Persistence (approved)

- [x] Branch from approved Task 002 without altering staged/user-generated files.
- [x] Separate reviewed schema, authentication, conversation and frontend commits.
- [x] Email-first verification, Argon2id, opaque digest-only sessions, CSRF/Origin, expiry and revocation.
- [x] Single-use recovery/reactivation, encrypted mail outbox, Mailpit and retry/cleanup worker.
- [x] Separate adult eligibility self-attestation and versioned development acknowledgements.
- [x] Deactivate/delete with immediate access revocation and idempotent primary-data cleanup.
- [x] Owner-scoped conversations, Auto/manual modes, stable bounded history, ordered deduplicated user messages.
- [x] Same-origin fixed proxy, authenticated Chat/Profile, preserved guest demos and six approved routes.
- [x] Account-switch cache invalidation, aborted stale requests, no auth credentials in localStorage.
- [x] Expanded backend/frontend tests and real-browser cookie/proxy/mail recovery checks.
- [x] Documentation, OpenAPI transport generation, drift/build/type verification.
- [x] User review and approval of Task 003 completion report.

## Task 004 — Persona Engine (approved)

- [x] Create `feature/persona-engine` from the approved Task 003 commit; preserve staged/generated files.
- [x] Add immutable, validated, model-independent persona/prompt/policy versions.
- [x] Retain four selectable modes and persisted manual precedence; transient Auto and internal balanced fallback.
- [x] Add conservative multilingual cues, quotation/negation handling, boundaries and bounded continuity.
- [x] Build owner-scoped chronological context with current-turn deduplication, budgets and generation reserves.
- [x] Define unconnected knowledge/memory extension contracts.
- [x] Define provider-neutral capabilities, generation/events/cancellation/timeouts and a disabled adapter.
- [x] Add private read-only persona-state metadata, regenerated contracts and clearly labelled UI previews.
- [x] Add the 120-case synthetic evaluation fixture and new unit/API/frontend/browser coverage.
- [x] Run existing regression tests, TypeScript, production build, contract drift and package-asset verification.
- [x] Update architecture/setup/task documentation and correct milestone numbering.
- [x] User review and approval of Task 004 completion report at `55a95220d0c600d5bcd37d4668e51e9319e8be9c`.

## Task 005 — Live AI chat (technical implementation accepted; quality remediation in 005.1)

- [x] Branch from approved Task 004; preserve staged/generated user files.
- [x] Durable attempts, scoped assistant linkage and additive `0003_generations`.
- [x] Verified primary Qwen artifact and loopback LM Studio non-thinking profile.
- [x] Provider-independent Chat Completions adapter, strict private parsing and deadlines.
- [x] Database admission, idempotency, leases/fencing and atomic assistant persistence.
- [x] Authenticated POST SSE, complete-response gating, safe cancellation and status recovery.
- [x] Genuine account replies, composing/Stop/retry, preserved guest UI and modes.
- [x] Versioned live synthetic fixtures and recorded model observations.
- [x] Final regression/build/contract/browser verification and completion report (307 backend, 32 frontend, six baseline + five mock + one live Chromium; zero skipped).
- [ ] Independent human/native-speaker persona and safety evaluation; quality approval.
- [x] User technical review of Task 005 implementation; conversation-quality approval remains pending.

Task 006 was approved and is being implemented on `feature/knowledge-rag`.

## Task 006 — Knowledge Base & RAG Foundation (implementation complete; awaiting user review)

- [x] Branch from approved Task 005.3 commit `06b4e4f668368c608b4af1dacfa89d87891471c4`; preserve staged instructions, ignore file, and generated/dependency changes.
- [x] Pin PostgreSQL 17.11 base image and pgvector 0.8.7 source; keep explicit migrations outside API startup.
- [x] Add rights-governed knowledge schema, taxonomy, revision/checksum tracking, embedding versioning, ingestion jobs, and review events.
- [x] Restrict app reads to the security-barrier published-chunks view; enforce rights/publication filters before fusion and revalidate before context assembly.
- [x] Add local-only operator commands and require explicit translation-rights disposition, commercial, embedding, and retrieval approval.
- [x] Integrate optional bounded untrusted references after authorized context selection; keep server RAG flag off by default and preserve complete response gating.
- [x] Record the Qwen3-Embedding-0.6B revision/license mismatch and artifact hash; do not download weights pending separate approval.
- [x] Add a versioned 26-case synthetic retrieval-decision set covering scripts, Romanized Hindi/Gujarati, and cross-language turns; ranking, citation, model quality, and provider latency remain unqualified.
- [x] Verify migration roundtrip, rights workflow, publication/depublication, app-role isolation, and append-only review events against isolated PostgreSQL/pgvector.
- [x] Verify a custom-format backup and restore into a separate PostgreSQL 17.11 volume with matching synthetic account/conversation/generation counts and pgvector extension.
- [x] Preserve frontend tests/typecheck/build and OpenAPI contracts; do not modify the approved Task 005 model/persona default or subscription tiers.
- [x] Complete backend/frontend/type/contract/build verification, documentation, and incremental commits; report browser tests as not rerun.
- [ ] User review and approval of the Task 006 completion report.

Task 007 remains unauthorized and has not begun.

## Task 006.1 — Real embedding and RAG qualification foundation (approved with conditions)

- [x] Branch from approved Task 006 commit `0e891395c1dac3f064eaf98549e3c98d29ab33fc`; preserve staged instructions/ignore files, generated artifacts, dependency changes, and prior evidence.
- [x] Replace aggregate source approval with auditable default-deny decisions for commercial use, embedding, retrieval, and translation/derivative rights; preserve the active published revision during replacement.
- [x] Add immutable embedding identities, one-active-version guard, version-aware idempotency, staged backfill/activation/rollback/retirement, and loopback worker readiness checks.
- [x] Add durable queue leases/fencing, stale-claim recovery, cancellation/retry behavior, bounded inference outside DB transactions, vector validation, and safe telemetry.
- [x] Add migration 0007 retrieval snapshots with policy/version/fingerprint and immutable selected chunk/revision/source hashes; reuse snapshots on retries and fail closed on authorization changes.
- [x] Add structural `[K1]` citation validation against selected passages; do not infer factual entailment from identifier validity.
- [x] Add synthetic-only lexical, hashed mock-vector, and hybrid evaluation tooling with separate source-level development/acceptance splits, metric denominators, confidence intervals, negative examples, and an inconclusive status for inadequate samples.
- [x] Record the pinned Qwen provenance conflict and Python lock/candidate dependency-license inventory; prepare a verification-only download procedure.
- [x] Verify migration upgrade/downgrade roundtrip, mock worker and retrieval integration, and existing generation behavior without downloading model weights or ingesting external sources.
- [x] Run 950 backend tests, 32 frontend tests, TypeScript, OpenAPI drift, production build, and six Playwright account/mobile browser tests; report service patch-version differences.
- [x] User approved the Task 006.1 implementation with conditions; the separate Task 006.2 authorization controls pinned-model download and internal evaluation.
- [x] Do not start Task 007; it remains unauthorized.

## Task 006.2 — Controlled local embedding and RAG qualification (implementation evidence ready; user review pending)

- [x] Create `feature/rag-live-evaluation` from approved Task 006.1 commit `c0eca897a92c262fedef4a1c885b85199f6aa6b6`; preserve staged `AGENTS.md`/`.gitignore`, `.next`, dependencies, and prior evidence.
- [x] Record pinned Qwen3-Embedding-0.6B revision, artifact hashes, license/provenance discrepancy, Python 3.12 lock, and dependency-license inventory. Keep weights outside Git.
- [x] Implement a standalone CPU/MPS worker, immutable embedding identity, verified local-only loading, query/document encoding, EOS pooling, normalization, and bounded loopback HTTP API.
- [x] CPU golden-vector checks passed. MPS vectors were valid but CPU cosine comparison failed the preregistered 0.9999 threshold; MPS configuration was rejected without parameter changes.
- [x] Run a real CPU embedding pilot against the existing synthetic fixture using PostgreSQL full-text, pgvector exact, and hybrid RRF; preserve per-cell metrics and explicitly inconclusive sample status.
- [x] Verify worker HTTP contract; test one queued job claimed by exactly one of two OS processes; run existing rights/publication/retrieval/depublication integration tests.
- [x] Align ORM index metadata with existing migrations and verify Alembic roundtrip/current/drift check.
- [x] Run API, worker, frontend, TypeScript, OpenAPI, production build, and available browser regressions; record remaining limitations in `docs/TASK_006_2_EVIDENCE.md`.
- [ ] Dedicated tests for process termination at each persistence boundary, lease renewal near expiry, database outage during renewal/completion, and full vector idempotency retry matrix.
- [ ] Sufficiently sized sealed retrieval corpus, qualified editorial/source-support review, RAG-on/off grounded generation and end-to-end latency acceptance.
- [ ] Legal/commercial sign-off, any external source-specific approval, and explicit user approval before any ordinary-user RAG activation. Task 007 remains unauthorized.
- [ ] User review and approval of the Task 006.2 completion report.

## Later tasks

- [x] Account and user-message persistence (Task 003).
- [x] Task 005 implementation approved; completion review remains pending.
- [x] Local owner-scoped private-memory vault, manual consent controls, and
  encrypted CRUD were implemented behind the Stage 5 default-off gate; chat
  retrieval and activation remain pending explicit owner privacy/security
  approval.
- [x] Server-enforced media entitlements and release scheduling were
  implemented in local-product Stages 2–3; production payment integration is
  not part of that completion.
- [ ] Production deployment, monitoring, privacy, and retention controls.


## Task 005.1 — Multilingual quality (technical candidate; acceptance pending)

- [x] Branch from approved Task 005; preserve staged/generated user changes.
- [x] Preserve original 19 observations and unchanged persona baseline.
- [x] Add 96 balanced synthetic multi-turn conversations, 64/32 partition, generated assistant continuity and recorded failures/denominators.
- [x] Add bounded language/script/address resolution with quotation/ambiguity handling and no permanent preference storage.
- [x] Add versioned feminine-voice and language guidance; keep safety/selector versions unchanged.
- [x] Compare instructions, examples and one sampling alternative; freeze a provisional candidate before acceptance evaluation.
- [x] Prepare blinded reviewer packets and empty scoring templates; report zero qualified reviews.
- [x] Retain accepted default while candidate language/performance acceptance remains unresolved.
- [x] Final verification/evidence report: core regressions passed; candidate qualification failures and pending human scores reported separately.
- [ ] Qualified human/native-speaker review and >=4/5 per language/mode cell.
- [ ] Resolve language/voice/continuity weaknesses and performance guardrail breaches before default promotion.
- [ ] User Task 005.1 review. Task 006 planning was authorized later without candidate promotion.


## Task 005.2 — Multilingual qualification and runtime stabilization (technical evaluation complete; review pending)

- [x] Preserve the accepted baseline persona, existing Task 005.1 evidence, UI, API contracts, storage schema and runtime profile.
- [x] Add allowlisted generation timing spans, sanitized runtime diagnostics and a per-attempt execution ledger.
- [x] Add the opt-in v1.3 compact, v1.4 stabilization and v1.5 grounded persona candidates; add bounded opt-in natural-language corrections without changing baseline routing.
- [x] Compare targeted correction handling (16/48 to 48/48 expected language selection) and run balanced core/safety regressions for baseline and candidate.
- [x] Freeze source/profile before rendering a sealed 64-conversation/256-turn acceptance set; complete both variants with 256/256 approved turns.
- [x] Prepare a blind A/B review packet and 256 blank independent score rows; human-quality status remains pending (zero ratings).
- [x] Run three alternating 48-case browser blocks per variant: 144/144 complete cases per variant and complete timing capture; aggregate latency guardrails passed, while per-cell regressions are recorded.
- [x] Verify the real-browser gated answer on desktop/mobile and explicit unload/reload/manual-retry persistence recovery.
- [x] Complete the uninterrupted baseline endurance session: 7,200.012 seconds, 208/208 approved turns, zero retries/failures/safe stops.
- [x] Complete the uninterrupted grounded candidate endurance session: 7,200.012 seconds, 208/208 approved turns, zero retries/failures/safe stops and no unexpected unavailability; same profile was explicitly unloaded/reloaded between sessions.
- [x] Record runtime observer evidence and the approximately five-minute gap during handoff; aggregate all 2,616 attempt records across 28 runs without counting the interrupted pilot as a pass.
- [ ] Obtain qualified independent native-speaker reviews (two reviewers per language variety, covering all four modes; scores and critical-failure checks remain blank).
- [ ] Review and approve Task 005.2 completion. Keep baseline default; do not start Task 006 without separate approval.


## Task 005.3 — Multilingual human-review preparation (preparation complete; reviewers pending)

- [x] Preserve the 64-conversation sealed fixture, 128 blinded A/B transcripts, 256 blank review assignments, and separate owner key.
- [x] Prepare reviewer instructions, assignment matrix, owner checklist, critical-failure recording fields, and separate adjudication template.
- [x] Enhance score validation for missing/incomplete assignments, two reviewers per language, consistent reviewer pairs across modes, owner-verified qualification, critical flags, and dates.
- [x] Add per-cell/per-reviewer dimension distributions and summaries, paired blind-label comparisons, distinct critical-case counts, disagreement reporting, and separate adjudication summaries.
- [x] Analyze Hindi/Romantic latency using the frozen measurements; preserve settings and candidate version.
- [x] Document the observer handoff gap and minimal future monitoring verification; do not repeat endurance tests.
- [x] Run scoring/reporting unit tests and verify the empty score sheet returns pending for A and B.
- [ ] Obtain user authorization before reviewer recruitment/contact and external packet sharing.
- [ ] Receive and validate actual qualified human reviews; no reviewer work has occurred and the grounded candidate remains unqualified.
- [ ] Separate quality and performance acceptance, resolve findings, and await explicit approval before any promotion.
- [x] Task 006 planning/implementation was authorized later; the accepted default remains unchanged.

## Task 006.3 — RAG qualification closure (engineering evidence complete; rollout not approved)

- [x] Reconstruct a clean branch from approved Task 006.1 base, apply final-tree Task 006.2 changes excluding staged user-owned `AGENTS.md` and `.gitignore`, and preserve the original branch/worktree as audit record.
- [x] Reconcile the Task 006.2 prose metric mismatch; retain original artifacts, persist query-level ranked IDs in the replay, and independently recompute Recall@5 and two-sided Wilson intervals.
- [x] Update stale source-governance and embedding-operation docs to describe the authorized local internal evaluation and unresolved commercial/redistribution rights.
- [x] Run length-stratified CPU batch-1/batch-4 comparison with the pinned model identity; retain batch 1 as the qualification default.
- [x] Add isolated PostgreSQL tests for rollback lock release, separate-process claims, actual worker process termination during inference, worker interruption, lease reclaim/near-expiry renewal, overlapping inference, stale-commit fencing, no open transaction during inference, renewal/persistence failure injection, version/fingerprint fencing, retry, and duplicate vector-write idempotency.
- [x] Run an isolated synthetic RAG-off/on live pilot with the accepted Task 005 model/persona; produce a local blinded review packet and empty score sheet.
- [x] Freeze and inventory the existing synthetic multilingual labels; do not pad underpowered cells with fabricated examples.
- [x] Complete available service-boundary/version-fencing injections and final backend, worker, frontend, type, contract, build, migration, and browser regression runs; distinguish the opt-in live test from the default skip and record browser environment failures/results.
- [ ] Obtain owner authorization before reviewer recruitment or external sharing; collect two qualified independent reviews per claimed language variety and adjudicate disagreements.
- [ ] Expand sealed negatives to at least 73 independent cases per claimed cell for a two-sided 95% Wilson upper-bound claim at 5%; keep underpowered cells inconclusive.
- [ ] Complete browser first-approved-DOM performance qualification, source-rights/editorial review, and separate owner approval before any ordinary-user RAG rollout.
- [x] Document Task 006.3 findings, metrics correction, CPU batch calibration, worker guarantees, live pilot limits, and pending human/deployment gates in `docs/TASK_006_3_EVIDENCE.md`.
- [x] Task 007 was not started during Task 006.3. A later full local product
  request separately authorized the gated Stage 5 private-memory implementation;
  activation remains pending its explicit owner privacy/security approval.

## Full local product completion (active; six staged checkpoints)

- [x] Stage 1: Add isolated loopback local startup, health/doctor/smoke,
  explicit migration guard, private backup, and restore-to-disposable tools;
  verified 900 backend unit tests, 32 frontend tests, TypeScript, build, local
  six-route smoke, and a disposable restore rehearsal. See
  `docs/LOCAL_DEVELOPMENT.md`.
- [x] Stage 2: Complete account-backed Home, Moments, and Discover workflows
  with synthetic local media, scoped favourites/interests, opt-in scheduled
  Mailpit reminders, and server-side full-media denial until Stage 3 added
  membership entitlements. (That denial was the Stage 2 checkpoint state.)
  Verified a real Chrome signup/verification, persistence, reminder flow, and
  390px mobile layouts; see `docs/LOCAL_DEVELOPMENT.md`.
- [x] Stage 3: Add durable membership/entitlements and a local-only billing
  simulator without changing approved tier definitions or charging money.
  Migration `0009_membership_entitlements`; backend 1,002 passed/2 explicitly
  skipped, frontend 37 passed, type/OpenAPI/build passed, browser regression
  6 passed plus focused local Chrome entitlement and responsive checks. See
  `docs/LOCAL_DEVELOPMENT.md` and `docs/CHANGELOG.md`.
- [x] Stage 4: Finish profile/privacy controls, export, and deletion status.
  Migration `0010_profile_privacy_controls`; preferences and new-conversation
  default mode persist; reauthenticated JSON export, scoped session controls,
  and worker-backed deletion status are implemented. Seven isolated browser
  tests passed, including export and deletion. Backend 1,004 passed/2 explicit
  opt-in skips; frontend 39 passed; TypeScript, contract and production build
  passed. See `docs/CHANGELOG.md` and `docs/LOCAL_DEVELOPMENT.md`.
- [x] Stage 5: Implement a separately gated owner-scoped private-memory vault,
  manual CRUD controls, encrypted text fields, consent withdrawal, export and
  deletion propagation. Keep the owner privacy/security gate and user-facing
  availability default off; keep chat retrieval and ordinary-user RAG off.
- [x] Exercise manual memory consent, note creation/editing/export/withdrawal,
  encryption-backed API behavior, and the responsive Profile UI using only a
  synthetic browser account in a disposable database. Keep semantic processing
  and AI inference off during this flow.
- [ ] Obtain the explicit owner privacy/security approval required to activate
  private memory. No account has opted in and no memory is used by chat.
- [x] Stage 6: Run the local accepted-model desktop/mobile browser journey,
  full-stack restart persistence, local Mailpit reminder delivery, isolated
  ownership/export/deletion checks, AI lifecycle/browser regression suites,
  outage checks, full backend/frontend/type/contract/build verification, and
  retain screenshots. See `docs/LOCAL_PRODUCT_STAGE6.md`.
- [ ] Keep private memory and ordinary-user RAG disabled until their separate
  owner/security and Task 006 qualification gates are approved.
- [ ] Preserve the approved Task 005 model/persona defaults, account security,
  migrations, local data, model weights, private review keys, staged owner
  files, and all existing worktrees.
- [x] Add bounded read-only knowledge source/document/job listings to the
  private local operator CLI; omit evidence URIs, document bodies, vectors,
  and lease tokens, and reject production configuration.
- [x] Guard catalog operations against production configuration and external
  records; add sanitized reminder job listing and loopback-only retry for
  failed synthetic releases.
- [x] Run one synthetic RAG-on browser smoke in a separately marked test
  database, correct the worker-version label mismatch, and retain the initial
  failure and final output. RAG quality and latency qualification remain
  separate and inconclusive; ordinary-user RAG stays disabled.
- [x] Provide reviewable stage checkpoints with selective commits, including
  the manual-memory synthetic browser journey (`ba4c00db`), guarded live-local
  acceptance runner (`2966731a`), and failure cleanup (`b0ca653b`). Keep the
  full local-product goal active while privacy and RAG gates remain open; do
  not start public deployment work.
- [x] Add a restricted local operator workflow for displayed plan examples and
  quota configuration. Existing Free, Premium, and Premium Plus codes, names,
  feature set, and defaults remain unchanged; quota descriptions follow the
  owner-only local overrides, which affect the API only after restart.
- [x] Manage development test data with the isolated API/browser runners: each
  run gets a fresh migrated database with a marker/OID, and teardown drops
  only that verified database. Synthetic accounts use normal signup and
  account deletion flows; no admin account listing exposes personal fields.

### Stage 6 acceptance refresh — 2026-11-15

- [x] Rechecked local doctor and route/model smoke; all services reported
  healthy and all six product routes returned HTTP 200.
- [x] Reran the actual local Chromium product journey after fixing the auth
  request lifecycle and extending the synthetic email poll bound. Authenticated
  Home, registration, real model chat, persistence, server-backed media usage,
  simulator payment failure/recovery/cancellation, synthetic Moments/Discover,
  export, mobile checks, and synthetic account deletion passed 1/1.
- [x] Repeated the same synthetic browser journey against the guarded current
  local-product environment after migration `0012`; the reusable local-only
  Playwright config passed 1/1 and refuses enabled memory/RAG gates.
- [x] Verify one live approved-Qwen response in each of Auto, Romantic, Playful,
  and Deep Connection. All four were non-empty and passed output-gate checks;
  six authenticated routes passed 390px overflow assertions.
- [x] Completed the owner-approved guarded migration to
  `0012_private_memory_semantic` after a verified backup. Memory and RAG flags
  remain off, with zero private notes, embeddings, or consent rows. See
  `docs/LOCAL_PRODUCT_STAGE6.md`.
- [x] Detected that the shared `shanaya_test` database claimed revision 0012
  while missing its semantic-preference columns; preserved it unchanged.
  Added schema-drift refusal and a fresh marker/OID-guarded browser database
  runner. Fresh-schema backend: 1,039 passed, 2 explicitly skipped; account/
  profile Chromium: 8/8 passed; deterministic AI lifecycle: 5/5 passed. Each
  run dropped only its own verified database. The skips are opt-in migration
  roundtrip and live-model evaluation, not passes.
- [ ] Production-readiness follow-up: reproduce/fix the isolated Mailpit
  delivery flake and worker-restart subprocess timeout. The latest complete
  backend run had 1,053 passed, 2 failed, and 2 skipped. The local user journey
  passed; these failures remain open per owner direction.

## Task 007 local semantic-memory checkpoint — 2026-11-14

- [x] Implement a separate, default-off semantic-search path for manual private
  notes with its own recent-password-confirmed per-account processing consent.
- [x] Keep private embeddings encrypted, owner-scoped, bounded to 100 notes,
  deletable on semantic opt-out, and disconnected from Chat and ordinary-user
  RAG.
- [x] Add an additive `0012_private_memory_semantic` migration and verify it on
  an isolated semantic test database. After explicit owner approval and a
  verified owner-only backup, apply the guarded migration to the dedicated
  local product DB.
- [x] Evaluate the exact pinned CPU Qwen identity on 24 synthetic queries over
  six topics; retain the pilot as engineering evidence only.
- [x] Record model-use boundary: pinned CPU model evaluation is synthetic-only;
  processing private user notes/searches is not approved.
- [x] Approve and version the manual-only Profile notice as policy v2; no
  account is opted in and no capability flag was enabled.
- [ ] Establish key recovery and finalize backup retention, then obtain
  separate activation approval before enabling the capability for an account.
  Migration `0012` is applied; memory and RAG flags remain off.
- [ ] Keep Chat/RAG integration, public rollout, and Task 008 work gated and
  separately approved.
