# Changelog

## 2026-11-15 — Restricted local membership plan configuration

- Added owner-only local configuration for price examples and usage limits
  across the existing three plans. Codes, names, feature set, and approved
  defaults are retained; quota descriptions follow configured limits. No
  current runtime override was created.
- Added `npm run local:plans` show/set/reset controls, limited to development
  and the private application-support path. Unsafe permissions, symlinks,
  invalid plans, and out-of-range values fail closed.
- Routed plan display, quota accounting, simulated switching, and media
  entitlement checks through the same loaded catalog. No migration or payment
  behavior changed.
- Focused configuration/operator tests passed: 16/16, including a check that
  production and test application factories ignore local overrides.
- Full isolated backend suite passed: **1,055 passed, 2 explicit skips**;
  frontend **50/50**, TypeScript, OpenAPI contract drift, and the isolated
  Next.js production build passed. The local API reloaded without a migration;
  health, accepted-model identity, six route smoke checks, and the unchanged
  default plan API response passed.
- Repeated the isolated account/profile browser suite (**8/8**) and mock AI
  lifecycle suite (**5/5**) after the API/catalog refactor; both used fresh
  marker/OID-owned databases and dropped only their own databases.
- Added and passed an isolated synthetic browser journey for manual private
  memory (**1/1**): account opt-in, note creation/edit, data export, and
  consent withdrawal/deletion. The test API generated a one-run encryption
  key; semantic processing and AI inference stayed off. The local product
  privacy gate and database were untouched.

## 2026-11-15 — Isolated browser database drift protection

- The shared `shanaya_test` database reported Alembic revision 0012 while its
  schema lacked the semantic preference columns. Preserved it and its synthetic
  rows without migration or cleanup.
- Added a runner that creates a fresh per-run test database through the existing
  ownership-marker/OID harness, applies migrations to head, runs Playwright,
  then drops only that verified database. Direct browser startup now refuses
  schema drift.
- Fresh-schema browser verification passed: account/profile **8/8** and
  deterministic AI lifecycle **5/5**. Both per-run databases were removed
  after ownership re-verification.
- Fresh-schema backend verification passed: **1,039 passed, 2 explicit skips**
  (disposable migration roundtrip and live-model evaluation). The runner
  verified and removed only its own marked database.

## 2026-11-15 — Local product migration and registration race verification

- Applied the owner-approved additive migration to the dedicated local product
  database only after creating and verifying a private backup and accepting the
  guarded migration prompts. Current head is `0012_private_memory_semantic`;
  database OID `16385` and prior account data remain in place.
- Confirmed zero private-memory notes, embeddings, and consent rows. Manual
  memory, semantic memory, and ordinary-user RAG remain disabled. The pinned
  CPU Qwen embedding model is approved for synthetic evaluation only.
- Fixed a frontend auth transport race where the initial guest `/me` 401 could
  invalidate concurrent registration CSRF loading. Added a deterministic
  Vitest regression test.
- Updated the local browser journey's email wait bound for the delivery
  worker; the full authenticated Chromium journey passed 1/1, with synthetic
  account deletion at completion.
- Frontend: 50 tests passed; TypeScript, OpenAPI drift, local doctor, smoke,
  and the isolated production build passed.

## 2026-11-14 — Discover PUT proxy regression

- Exported the Next.js API proxy's `PUT` handler, restoring account-backed
  Discover interest saves.
- Added a Vitest regression test for request path, body, cookie, CSRF token,
  and method forwarding.
- Verified a synthetic authenticated Discover browser journey, reminder save,
  and 390px no-overflow layout using local headless Chromium. The live product
  database and external email were not used; the reminder was stored in the
  isolated synthetic database and no worker delivered it.

## 2026-11-14 — Authenticated Home chat starters

- Connected the four authenticated Home mood tiles to one-time account Chat
  starters with fixed prompts and explicit conversation modes.
- Added frontend coverage for all starter mappings, Home destinations, invalid
  starter IDs, and the no-auto-send composer state.
- Verified the signed-in browser flow and 390px viewport with an isolated
  synthetic account; chat text remained a user-controlled draft.
- Featured Moment cards now open their matching account-backed detail modal
  from Moments instead of dropping the selected item.
- Current regression checks: 48 frontend tests passed, TypeScript and the
  production build passed, generated API contract drift passed, and local
  doctor/smoke confirmed all six routes and the accepted model are ready.

## 2026-11-14 — Private-memory restore guidance

- Documented that the separate field-encryption key is excluded from database
  backups and must be restored from an owner-controlled encrypted recovery
  source before starting an API against restored private-memory rows.
- Clarified that replacing or losing the key cannot decrypt previously saved
  notes; the feature remains disabled pending the owner privacy/security gate.
- Added a review packet separating the implemented manual vault from semantic
  retrieval and listing the precise owner decisions required for activation.
- Rechecked the live local database read-only (zero memory rows, zero opt-ins)
  and ran the focused backend security file (14 passed); integration tests were
  not run against the live product database.
- Ran 31 focused knowledge-foundation, retrieval-evaluation, and multilingual
  evaluation unit tests. This does not satisfy source-rights, human-review, or
  performance qualification gates and does not enable ordinary-user RAG.
- Recorded the exact internal-only CPU embedding candidate and the separate
  owner decision needed before it can process private-memory notes.

## Local product follow-up — 2026-11-14 (operator visibility)

- Added bounded read-only knowledge source, document, and ingestion-job
  listings to the private operator CLI. Output includes rights/publication
  state and safe job status codes, while omitting evidence URIs, document
  bodies, vectors, prompts, and lease tokens. Knowledge operator commands now
  refuse production configuration.
- Documented local catalog, knowledge workflow, health, and immutable
  membership-plan operator boundaries. No source content, subscription tier,
  schema, RAG flag, local application data, or model setting changed.
- Focused CLI tests verify bounded status output, sensitive-field omission, and
  refusal of production mode. Browser RAG-on acceptance remains outstanding;
  ordinary-user RAG stays disabled.

## Local recovery rehearsal — 2026-11-14

- Created a verified owner-only backup and restored it to a new disposable
  database. The Alembic revision and per-table counts matched the source
  (29 public tables, 73 rows); the media archive restored separately. No
  source database or volume was removed.
- Tightened PostgreSQL dump permissions to mode `0600` at creation and added a
  regression test. See `docs/LOCAL_PRODUCT_STAGE6.md` for the rehearsal record.

## Local catalog operator guard — 2026-11-14

- Catalog CLI now refuses production configuration and limits publish/archive
  mutations to records explicitly marked as original synthetic local content.
- Added tests for environment and provenance checks. The six synthetic media
  records and three fictional releases were listed without modification.
- Added reminder status listing without account/recipient fields and guarded
  retry for failed synthetic release reminders through loopback SMTP only.
- Added validated synthetic media/release manifest authoring. The CLI creates
  private SVG assets and draft records, then uses the existing provenance and
  asset checks before publication. Existing membership plan names are fixed.
- Verified create/publish of one synthetic media item and release against the
  retained restore database; the live local-product database was untouched.
- Verified the disposable release list and SVG hero asset through the isolated
  FastAPI/Next.js proxy path; the temporary processes were stopped afterward.

## Local RAG browser smoke — 2026-11-14 (isolated; not qualification)

- Ran the accepted Task 005 model through one real-browser synthetic RAG case
  in a separate marked test database. The initial run correctly failed closed
  because the generated embedding-version label did not match the qualified
  CPU worker's version. The resulting no-passage, unsupported model answer is
  preserved as a failed exploratory run.
- Corrected the local environment generator and owner-only local settings to
  use `qwen3-embedding-0.6b-97b0c614-cpu`; retained mode-0600 pre-change
  backups. No model identity, MPS qualification, thresholds, prompt defaults,
  local-product RAG flag, or memory gate changed.
- The isolated retest selected one synthetic passage, produced a supported
  `[K1]` answer, and passed browser persistence after reload: 1 Playwright test
  passed. This does not establish RAG quality, source-rights, multilingual, or
  latency qualification. Ordinary-user RAG remains disabled. See
  [`LOCAL_RAG_BROWSER_EVALUATION.md`](LOCAL_RAG_BROWSER_EVALUATION.md).

## Task 006.4 Phase B1.1 — 2026-11-14 (corrective implementation complete; owner review pending)

- Traced the B1 loss to `test_migration_upgrade_downgrade_upgrade` using the
  shared integration/browser test environment. Recorded affected DB identity,
  recreated tables, accessible current row counts, inaccessible knowledge
  row counts, and the lack of an available backup without exposing the private
  environment file path.
- Removed Alembic migration execution from the regular API test preflight; it
  is now read-only. The downgrade test requires explicit opt-in and uses a
  unique loopback database guarded by endpoint, name, OID, protected-database
  identity, and database-comment marker checks. Failures do not retry or
  redirect. Added an isolated Compose stack and backup/restore rehearsal plan.
- Verified upgrade/downgrade/upgrade on a fresh marked DB. In a separate direct
  preservation run, a populated API DB remained unchanged (users 151,
  conversations 119, messages 227, generations 96); the full-suite final
  synthetic API DB counts are recorded in the completion report. Verification: 983 API passed/1 explicit live-model
  skip, 17 worker, 32 frontend, TypeScript, OpenAPI drift, build, and six
  browser tests passed. See the [B1.1 report](TASK_006_4_B1_1_COMPLETION.md).
- Pre-incident synthetic rows remain unrecoverable from currently available
  evidence. No restore, Phase B2, RAG promotion, or Task 007 work occurred.

## Task 006.4 Phase B1 — 2026-11-14 (implementation and scoped verification complete; awaiting owner review)

- Created a bounded cancellation/timeout/disconnect cleanup path after a
  reproduced late embedding-admission lease leak; the lock design and approved
  model identities remain unchanged.
- Added process-level physical-lock/recovery and expired-lease fencing
  scenarios, plus a 30-topic synthetic retrieval fixture split 21/9 and an
  exploratory lexical/exact-vector/hybrid report. Romanized Gujarati ranking
  and two no-retrieval policy triggers are recorded as calibration signals;
  no policy threshold was changed.
- Prepared a newly blinded synthetic pilot score sheet with no human ratings;
  private owner mapping remains outside Git. Added strict browser test
  environment checks and documented the unrun 200-pair performance study.
- Verification: 970 backend passed/1 explicit live-model skip, 17 embedding
  worker passed, 32 frontend passed, TypeScript/OpenAPI drift/build passed,
  and one mobile/desktop browser layout smoke passed. Detailed evidence,
  fixture metrics, privacy boundaries, and limitations are in
  [`TASK_006_4_PHASE_B1_EVIDENCE.md`](TASK_006_4_PHASE_B1_EVIDENCE.md). No
  Task 007 work, RAG promotion, or reviewer sharing.
- The API suite's existing migration roundtrip test downgraded the isolated
  shared test database to `base` and removed its pre-existing synthetic rows
  before recreating the schema. This violated the preservation requirement;
  the prior rows were not recoverable from this worktree. The incident and
  prevention recommendation are recorded in the evidence report.

## RAG qualification closure — 2026-11-14 (engineering evidence complete; rollout not approved)

- Reconstructed the approved Task 006.2 tree on `feature/rag-qualification-closure` from the Task 006.1 baseline, excluding user-owned `AGENTS.md` and `.gitignore`; retained the original dirty checkout and tracked generated artifacts.
- Corrected two prose Recall@5 errors using query-level ranked-ID recomputation. The pilot remains inconclusive, with small per-cell denominators and wide Wilson intervals.
- Calibrated length-stratified CPU embedding batch sizes. Batch 1 measured 0.9409 vectors/s versus 0.367 for batch 4 on the same four inputs; retained batch 1 and all accepted model identity/settings.
- Added worker failure injection for real process death, lease renewal/reclaim, stale-worker fencing, persistence retry/idempotency, renewal failure, and version/fingerprint mismatch. Expired workers can overlap in inference; lease fencing protects committed vectors.
- Ran a four-completion synthetic RAG-off/on pilot on two matched prompt pairs. One evidence prompt retrieved one passage with a structurally valid citation; the greeting avoided retrieval. Sample size is insufficient for quality or p95 performance acceptance. Human review is pending; no packet was shared.
- Kept ordinary-user RAG disabled, Task 005 model/persona defaults unchanged, and Task 007 unauthorized. No source rights or human quality approval is implied.
- Full regression results and limitations are recorded in [`TASK_006_3_EVIDENCE.md`](TASK_006_3_EVIDENCE.md).

## Controlled local embedding and RAG qualification — 2026-11-14 (Task 006.2 review pending)

- Created `feature/rag-live-evaluation` from approved Task 006.1 base `c0eca897a92c262fedef4a1c885b85199f6aa6b6`; retained pre-existing staged repository files and generated/dependency/evaluation artifacts.
- Downloaded only the authorized immutable Qwen3-Embedding-0.6B revision outside Git after recording the Apache-2.0 metadata/publisher claim, conflicting proprietary wording, missing standalone license, exact artifact hashes, dependency pins, and internal-evaluation-only rights scope.
- Added a locked Python 3.12 worker with local artifact verification, CPU/MPS support, explicit query/document formats, pooling/EOS checks, normalized 1024-dimensional vectors, frozen device identity, and loopback HTTP transport.
- CPU correctness and golden vectors passed. MPS completed without OOM but failed the pre-registered per-vector CPU cosine minimum of 0.9999; its identity is not accepted. No precision/runtime defaults were changed.
- Evaluated the frozen synthetic 14-document/15-query corpus with PostgreSQL full text, exact pgvector, and RRF using CPU embeddings. Results remain inconclusive; 13 database queries had 1.84 ms p50 / 2.96 ms p95, and the three negative cases included one retrieval-policy false positive.
- Added a separate-process global-claim integration test and aligned ORM index metadata with existing migrations. Full API, worker, frontend, TypeScript, OpenAPI, isolated production build, and six browser scenarios passed after correcting isolated test-service configuration.
- No RAG-on generated answers, semantic citation review, human ratings, external-source ingestion, commercial clearance, ordinary-user activation, Task 007 work, or Task 005 default changes.

## Real embedding and RAG qualification foundation — 2026-11-14 (approved with conditions)

- Created `feature/rag-qualification` from the approved Task 006 baseline and preserved pre-existing staged files, `.next`, dependencies, and prior evaluation records. Selective implementation commits: governance `de338ded`, durable embedding lifecycle `4b025fca`, retrieval snapshots/citations `4f1064d3`, worker identity/telemetry `693a5e20`, and evaluation/docs in the final Task 006.1 commit.
- Added granular default-deny source-right decisions, safe published-revision replacement, immutable vector identity fields, one-active-version enforcement, version-aware queueing, lease/fence recovery, retry/cancel commands, and a separate loopback-only worker boundary. No weight loader or model download was added.
- Added generation retrieval snapshots without raw prompts/passages, retry replay against immutable references, current rights/publication revalidation before assistant commit, and structural `[K1]` citation checks. Semantic support is still a human/editorial judgment.
- Added a 14-document/15-query synthetic evaluation fixture and deterministic lexical, hashed mock-vector, and hybrid RRF evaluator. It enforces split/source separation and reports metric denominators and confidence intervals; the result is explicitly inconclusive and does not qualify a model.
- Documented the pinned Qwen repository/revision/hash, the Apache-2.0 metadata versus “proprietary” model-card wording, missing standalone license file, local download verification procedure, and backend/candidate dependency license inventory. No external corpus content was fetched or published.
- Final verification: 950 backend tests (zero skipped), 32 frontend tests, TypeScript, OpenAPI drift, production build, and six Playwright account/mobile browser tests passed. Alembic downgrade/upgrade roundtrips returned to `0007_retrieval_snapshots`; isolated PostgreSQL 17.12/pgvector 0.8.7, Redis, and Mailpit were healthy. PostgreSQL 17.12 is a patch-version difference from the pinned 17.11 baseline.
- Preserved the accepted Task 005 model/persona defaults, all existing UI/chat routes, guest demo, subscription tiers, and privacy/safety boundaries. Task 007 remains unauthorized.

## Knowledge Base & RAG Foundation — 2026-11-13 (implementation complete; awaiting user review)

- Started `feature/knowledge-rag` from approved Task 005.3 baseline `06b4e4f`; staged `AGENTS.md`/`.gitignore`, `.next`, and existing dependency changes remain untouched.
- Added a PostgreSQL 17.11 image build with pgvector 0.8.7, explicit `0004_knowledge_base`, role-separated schema ownership, a published-content-only app view, translation-rights recording, and append-only review-event enforcement.
- Added a restricted local operator workflow, idempotent text ingestion, revision/checksum tracking, review-before-publication, immediate depublication, exact lexical/vector candidates with pre-fusion eligibility, RRF, final revalidation, and bounded untrusted context assembly.
- Kept RAG disabled by default and left Task 005 model/persona defaults unchanged. No approved corpus text is stored; embedding model weights were not downloaded.
- Added 26 synthetic policy cases across English, Hindi/Gujarati scripts, Romanized Hindi/Gujarati, Hinglish, and cross-language queries: 26/26 deterministic retrieval decisions. This is not ranking, citation, or model-quality qualification. Qwen license wording and model runtime remain gated.
- Passed 935 backend tests against isolated services, 32 frontend tests, TypeScript, OpenAPI drift, Alembic roundtrip/check, and production build in a source copy that preserved the user's `.next` artifacts. Browser tests were not rerun.
- Tested custom-format and globals restoration in a separate PostgreSQL 17.11 volume with synthetic rows; verified Alembic head `0004_knowledge_base`, pgvector 0.8.7, the app-role published view, and the vector operator.
- The 26/26 retrieval-policy score is only a hand-authored smoke check. No approved corpus exists, no real embedding runtime was measured, and ranking/citations/grounding/multilingual quality remain unqualified. Task 007 remains unauthorized.

## Multilingual human-review preparation — 2026-11-13 (reviewers pending)

- Preserved the sealed Task 005.2 fixture and blinded A/B packet; expanded the blank score sheet with explicit assignment slots and owner-only qualification verification, and added a separate adjudication template.
- Enhanced the review helper with missing/incomplete assignment checks, per-cell/per-reviewer distributions, blind-label paired comparisons, critical flag case counts, two-reviewer coverage validation, and separate adjudication reporting. The empty 256-row sheet reports pending for both labels.
- Added reviewer instructions, assignment matrix, owner completion checklist, and a focused Hindi/Romantic latency review. No human scores were entered, no external sharing or recruitment occurred, and the grounded candidate remains unqualified.
- No model/runtime/prompt/default, UI, schema, or subscription changes; no Task 006 work.

## Multilingual qualification and runtime stabilization — 2026-11-13 (technical evaluation complete; human review pending)

- Created `feature/multilingual-stabilization` from the approved Task 005.1 baseline and kept the previously staged `AGENTS.md`/`.gitignore` patch and generated `.next` state intact.
- Added sanitized generation-phase measurements, privacy-safe runtime diagnostics, bounded endurance tooling, source/profile freezes, a sealed fresh acceptance workflow and append-only execution ledgers.
- Added opt-in persona releases through v1.5 and targeted short-form language corrections; the original baseline fingerprint/default remains unchanged.
- Completed baseline and grounded runs on the frozen 64-conversation acceptance fixture (256/256 approved turns each); no human-quality score is inferred from automated flags.
- Completed three counterbalanced real-browser blocks (144 matched cases each variant); aggregate latency guards passed, with a slower Hindi/romantic cell and other per-cell values retained for review.
- Verified live desktop/mobile response persistence and explicit model unload/reload recovery. Completed 905 backend tests, 32 frontend tests, TypeScript, OpenAPI drift and isolated production build checks.
- Prepared a blinded packet with 256 blank score rows. Human review remains pending. Baseline remains default and Task 006 has not begun.
- Both uninterrupted endurance sessions completed at 7,200.012 seconds and 208/208 approvals, with zero failures, retries, safe stops, or unexpected model unavailability. The exact same model profile was unloaded/reloaded between sessions. The earlier paused attempt remains non-qualifying.
- Runtime observation recorded 593 samples and no events during the second observer window; the handoff between observers had an approximately five-minute gap. Final evidence and aggregate execution ledger were written. Qualified human review remains pending; baseline stays default and Task 006 has not begun.

## Multilingual quality remediation — 2026-11-13

- Created `feature/multilingual-quality` from accepted Task 005 commit `e1779a41`, preserving staged instructions/ignore files and generated artifacts.
- Added bounded, typed language/script/address resolution with acknowledgement retention, ambiguity abstention, quotation/code resistance and owner-scoped context integration.
- Preserved v1 assets/fingerprint; added opt-in persona/prompt 1.1.0 guidance and experimental prompt 1.2.0 examples. Feminine voice and respectful familiarity defaults are explicit. Safety policy and Auto selector stay 1.0.0.
- Added a balanced 96-conversation generated-continuity fixture, a 16-case safety supplement, sequential controlled experiments, complete outcome denominators and frozen-candidate evidence.
- Added reviewer packets/templates and rating validation without fabricated native-speaker scores. Human review and quality sign-off remain pending.
- Recorded improvements and regressions, original-parameter rejections, one full-development timeout, two candidate browser failures/model unavailability, successful separate recovery and performance guardrail breaches. Candidate remains opt-in; no default promotion or deadline/safety relaxation.
- Preserved UI, authentication, database schema, chat persistence/cancellation/account isolation, guest demo and subscription tiers. Task 006 has not begun.

## Live AI Chat — 2026-11-13

- Recorded Task 004 approval at `55a95220`; branched `feature/live-ai-chat` while preserving staged instructions/ignore rules and existing generated artifacts.
- Added `0003_generations`, durable idempotent attempts, scoped assistant linkage, global local-model admission, expiring leases/fencing and atomic backend-only assistant persistence.
- Implemented verified loopback Chat Completions inference, bounded cancellation/timeouts, strict reasoning/control-token rejection and sanitized errors. HTTPX is promoted to runtime and existing AnyIO explicitly declared for cancellation; no OpenAI SDK is required.
- Installed/verified official headless LM Studio and only the approved primary Qwen3-14B Q4_K_M artifact; recorded pinned hash/license/runtime/context and verified non-thinking control.
- Added authenticated POST SSE and generated transport contracts. Complete-response gating validates and commits before delivering approved text, with composing comments while generating privately.
- Added genuine account replies, Stop, explicit retry, refresh/status recovery, account-bound streaming cancellation, scroll handling and mobile composer preservation.
- Fixed disconnect cleanup for Starlette level-triggered cancellation and tested stale-work prevention across mode/deletion/session changes.
- Added synthetic live fixtures, real-provider observations and reproducible setup/evaluation documentation. Multilingual quality has known weaknesses; human acceptance remains pending.
- Retained guest simulations, six core routes, subscription tiers and design tokens. No RAG, personal memory, tools, payments or Task 006 work.

## FastAPI Backend Foundation — 2026-11-12

- Checkpointed the approved frontend as `9403e2bc604bf8acc5502c7a8cf1c764e8fe4f46` and created `feature/backend-foundation` from it. Preserved the user's pre-existing staged instructions/ignore file and generated working artifacts.
- Added the isolated Python 3.12 API package with uv lock, FastAPI/Pydantic v2, async SQLAlchemy/asyncpg, Alembic, and Redis asyncio.
- Implemented health/readiness, migration revision checks, consistent JSON errors, request IDs, structured sanitized logs, settings, and explicit CORS.
- Added PostgreSQL 17 and Redis Compose infrastructure with pinned image digests, loopback host ports, separate local credentials, and a non-superuser application database role.
- Established `0001_foundation` with no business tables or extensions and no automatic worker migrations.
- Added deterministic OpenAPI export, generated TypeScript transport types, and positive/negative drift-check verification.
- Passed 51 backend tests (39 unit, 12 real-service integration; zero skipped), plus all 10 frontend tests, TypeScript, and production build checks.
- Verified live health/readiness before and after explicit migration. Tested Docker Engine 29.5.2, PostgreSQL 17.11, Redis 8.10.3, and Python 3.12.16 on Apple Silicon.
- Kept frontend state/interactions local; no authentication, AI, persona, retrieval, memory, entitlement, payment, or admin features were added.

## Frontend Foundation — 2026-11-12

- Added dedicated routes for Home, Chat, Moments, Discover, Membership, and Profile, with `/` redirecting to `/home`.
- Split the single-page prototype into shared shell/navigation components and screen-specific components.
- Added typed domain models, validated localStorage state, and migration support for the original prototype data format.
- Added a typed API client interface without implementing network calls.
- Added accessible modal focus management, Escape handling, and Space-key activation for media cards.
- Added Vitest and React Testing Library interaction and persistence coverage.
- Updated the PostCSS dependency floor and override to retain patched PostCSS across Next.js dependencies without upgrading Next.js.
- Updated project planning and task documentation.
- Preserved Modern Romantic Noir styles, sample content, and existing subscription tier definitions.
- Task 001 approved by the user after all 10 automated tests, TypeScript and production build checks, and all eight manual visual QA checks passed.

## Authentication & Conversation Persistence — 2026-11-12

- Created `feature/auth-conversations` from approved Task 002 commit `b7d0ba352838eec53c7fde8ac472773730072aac`, retaining staged instructions/ignore files and generated artifacts.
- Added the reviewed eight-table account/session/token/outbox/conversation/message migration with ownership, retry, mode and ordering constraints.
- Added email-first verification, Argon2id, opaque digest-only PostgreSQL sessions, CSRF/Origin validation, rotation, expiry, revocation, password recovery and fail-closed Redis abuse limits.
- Added versioned provisional notices and a separate adult self-attestation, profile preferences, deactivation/reactivation and account deletion.
- Added encrypted transactional email, digest-pinned loopback Mailpit and bounded retry/cleanup worker processes.
- Added owner-scoped conversation APIs, manual modes/default Auto, stable bounded pagination, archival/deletion, concurrent ordering and retry deduplication; no assistant-message endpoint or AI inference.
- Added fixed same-origin Next.js proxy, account flows, API-backed Chat/Profile and in-memory account state with cross-tab invalidation and stale-response cancellation; preserved guest demos and six original routes.
- Passed 86 backend tests (51 unit/35 isolated-service integration), 16 Vitest tests (including the original ten), and five real Chromium integration tests; zero failures/skips in final runs.
- Passed frontend TypeScript, production build and OpenAPI contract drift checks. Reviewed desktop/mobile auth screenshots and automated mobile navigation/overflow checks.
- Documented setup, endpoints, database ownership, provisional policies, operational requirements, backup/deletion limits and remaining production/device QA. Task 004 had not begun at that checkpoint.

## Persona Engine & Conversation Intelligence — 2026-11-13

- Created `feature/persona-engine` from approved Task 003 `181f9d9cdc879be1ba7e703b0731b6e0d691520a`; preserved staged instructions/ignore files and generated frontend changes.
- Added immutable, validated, versioned fictional-AI persona and initial non-explicit safety policy, independently of any model/provider.
- Added conservative English/Hindi/Hinglish/Gujarati style rules, explicit manual precedence, transient Auto continuity and internal balanced fallback. Retained exactly four selectable modes.
- Added owner-scoped read-only database snapshots and bounded private context with chronological roles, current-ID deduplication, generation reserves and unconnected knowledge/memory contracts.
- Added model-neutral generation/settings/capability/event/cancellation/timeout contracts and a disabled runtime adapter. No model was downloaded or inference service contacted.
- Added private persona-state metadata, generated OpenAPI/TypeScript contracts and clearly labelled Chat previews with stale-response/version guards and non-blocking failures.
- Added 120 deterministic synthetic evaluation cases. Final backend suite: 258 passed (216 unit/42 real-service integration); frontend: 22 passed; browser regression: all six passed, including the original five. No failures/skips in final runs.
- Passed TypeScript, production build, contract drift, migration regression and wheel-asset inclusion checks; reviewed mobile preview layout. Documented quality dimensions requiring real model and native-speaker evaluation.
- Marked Task 003 approved and corrected the roadmap: Task 005 live inference, Task 006 RAG, Task 007 semantic memory. No Task 005 implementation began.
# Task 006.4 Phase A — 2026-11-14 (implementation complete; awaiting review)

- Secured reviewer assignment mappings outside the repository, removed the
  inherited Task 005.1 key from the active tree without rewriting history, and
  prepared a fresh blinded synthetic Task 006.3 packet without distribution.
- Added single-host embedding-service and physical-execution locks, bounded
  request admission, safe fail-stop/restart behavior, resource monitoring, and
  fault-injection coverage. CPU embedding and Task 005 chat/persona defaults
  remain unchanged.
- Added development corpus and qualification preparation templates only; no
  corpus generation, reviewer outreach, full qualification study, or
  user-facing RAG activation occurred.
- Evidence and verification: [`TASK_006_4_PHASE_A_EVIDENCE.md`](TASK_006_4_PHASE_A_EVIDENCE.md).

## Full local product completion — Stage 1 complete

- Opened isolated `feature/local-product-completion` from approved checkpoint
  `fa7bfdf30b9541f6c80a395bc7568f7beb130528`; preserved the original checkout,
  staged owner files, Phase B2A worktree, generated artifacts, local data and
  model/reviewer assets.
- Began Stage 1 with private local environment generation, isolated loopback
  Compose ports, accepted-model checks, guarded fresh-database bootstrap,
  tracked process lifecycle, doctor/smoke, and hash-verified backup plus
  restore to a new disposable database. RAG remains disabled.
- Added ten passing local-operation safety tests. Passed 900 backend unit
  tests, 32 frontend tests, TypeScript, and isolated production build. Verified
  health/readiness, all six routes, accepted model identity, private backup,
  and restore to an independently marked disposable database. Exact service
  status and limitations are in `docs/LOCAL_DEVELOPMENT.md`.

## Full local product completion — Stage 2

- Added migration `0008_local_catalog` for synthetic media catalog, owner-scoped
  favourites, releases/interests/reminders, durable reminder job state, and
  encrypted outbox linkage. Applied only after an explicit backup and typed
  migration confirmation in the dedicated local-product database; separately
  migrated the marked integration database.
- Added account-backed Home, Moments, and Discover data flows while preserving
  the original guest demo and all existing membership tier definitions.
  Authenticated views no longer present guest-local plan or quota state.
- Added six original local SVG preview assets and three fictional release
  announcements. The idempotent operator command refuses to overwrite changed
  assets and cannot ingest external content. Full media stays denied until
  server entitlements are implemented.
- Added opt-in release reminders, scheduled worker delivery to Mailpit,
  cancellation on unsubscribe/notification opt-out, and account-backed
  notification display. No push service or real email provider is connected.
- Updated the typed API contract, local catalog seed/inspect instructions,
  Stage 2 limitations, and runbook documentation.
- Real Chrome local journey passed: synthetic registration and Mailpit
  verification; authenticated dashboard without demo quotas; favorite persists
  after reload; saved release interests/reminder and account notification
  drawer; four signed-in routes checked at 390px without horizontal overflow.
- Backend: 995 passed, 2 skipped by explicit opt-in gates (destructive
  disposable migration roundtrip and live-model Task 006.3 evaluation); none
  of the skipped cases are counted as passes. Frontend: 35 passed. TypeScript,
  generated OpenAPI drift check, and isolated Next.js production build passed.
- Existing isolated Chromium regression suite: 6 passed. Focused local product
  Chrome journey also passed as described above. API readiness, migration head
  `0008_local_catalog`, accepted model identity, all six routes, and local
  service doctor/smoke checks passed.

## Full local product completion — Stage 3

- Backed up the dedicated local database and applied explicit migration
  `0009_membership_entitlements`; the migration adds subscription, event, and
  owner-scoped media-unlock records without speculative product tables.
- Added API-owned plan state, simulated 30-day usage periods, idempotent local
  plan/payment events, server-enforced photo/video unlock limits, payment
  failure/recovery simulation, period-end cancellation, and bounded expiry
  maintenance. Existing Free/Premium/Premium Plus definitions remain intact.
- Added a private-environment-only simulator enable command. The simulator is
  disabled by default, rejected in production, and never contacts a provider
  or charges money. Guest demo membership behavior is preserved.
- Authenticated Membership and Home now show API-backed account plan/usage;
  account media requires an owner-scoped unlock and previously unlocked access
  survives a simulated payment failure/downgrade. No real or exclusive media
  was added.
- Backend: 1,002 passed, 2 explicitly skipped (disposable migration roundtrip
  requires opt-in; live-model Task 006.3 evaluation requires separate opt-in).
  Frontend: 37 passed. TypeScript, OpenAPI drift, and production build passed.
- Existing isolated Chromium account regression: 6 passed. Focused local
  Chrome verified simulator upgrade, quotas, unlock, failure/recovery,
  preservation of a prior unlock, scheduled cancellation, and the 390px
  Membership layout. One first browser launch used no matching `.next` build
  and refused to start; rerunning against the isolated Stage 3 build passed.
- Updated the local runbook, README, roadmap, and task tracker. Account
  export/deletion remains Stage 4; private memory stays disabled, ordinary-user
  RAG remains off, and production payment processing is out of scope.

## Full local product completion — Stage 4

- Backed up the product database and explicitly migrated from
  `0009_membership_entitlements` to `0010_profile_privacy_controls`; the
  separate integration database was backed up and migrated independently.
- Added persisted account language and default conversation-mode preferences.
  Existing accounts receive Auto values; newly created conversations use the
  saved default mode. The preferred language is used only as a fallback when
  conversational evidence is unclear; explicit language requests and clear
  content take precedence. Accepted model/persona defaults remain unchanged.
- Added on-demand JSON export protected by recent password reauthentication.
  It includes profile/preferences, acknowledgement records, conversations and
  messages, generation status, favourites, Discover interests/reminders,
  membership events and unlock history. Password hashes, sessions, CSRF
  secrets, authentication tokens, and encrypted email payloads are excluded.
- Added account deletion status tracking with a random token stored only as a
  digest and delivered in a same-site HttpOnly cookie. Deletion revokes access
  immediately; the worker marks completion and then removes primary account
  records. The signed-out Profile screen polls locally without saving the
  status token to localStorage. Operator backup files remain separate and are
  not automatically pruned.
- Backend: 1,004 passed; 2 explicit skips (destructive disposable migration
  roundtrip and live-model Task 006.3 evaluation). Frontend: 39 passed.
  TypeScript, OpenAPI drift, and isolated production build passed.
- Seven isolated Chromium regression tests passed, including profile
  preference persistence, new-conversation default mode, password-confirmed
  download, and deletion status completion. Local-product doctor reported
  migration head `0010_profile_privacy_controls`, 28 application tables, a
  ready accepted model, and healthy local services; local smoke returned 200
  on all six product routes.
- No private memory was activated and ordinary-user RAG remains disabled.

## Full local product completion — Stage 5

- Added migration `0011_private_memory_vault` with consent version/timestamp
  fields and an owner-scoped `private_memories` table. Text fields are
  encrypted with a separate Fernet key stored only in the owner-only local
  environment. No embedding, conversation foreign key, or retrieval schema was
  added.
- Added an explicit default-off privacy/security gate, policy-versioned
  consent, recent password reauthentication for opt-in, manual create/view/
  edit/delete, consent withdrawal with primary-record deletion, ownership
  isolation, and account-export/deletion propagation. Private memory is not
  read by chat, and no automatic extraction exists.
- Profile explains gated status and presents controls only when the server
  reports availability. Browser and application flags remain off pending the
  separate owner privacy/security approval. Ordinary-user RAG remains off.
- Backed up both the isolated integration database and local product database
  before explicit migrations to `0011_private_memory_vault`. The product stack
  was restarted without removing volumes; model and accepted Task 005 defaults
  were preserved.
- Backend: 1,007 passed; 2 explicit opt-in skips (disposable migration
  roundtrip and live-model Task 006.3 evaluation). Frontend: 40 passed.
  TypeScript, OpenAPI drift, and production build passed.
- Stage 6 browser acceptance completed after this checkpoint. No
  private-memory activation or RAG promotion occurred.

## Full local product completion — Stage 6

- Actual local Chromium completed synthetic registration/verification,
  profile/preferences, a real accepted-Qwen AI answer, saved chat history,
  Moments favourite and unlock, simulated Premium change, Discover reminder,
  reauthenticated export, memory-gate view, mobile checks, and account
  deletion. A separate synthetic account's preference and favourite survived
  a full local stack restart and were then deleted.
- Eight isolated account/profile browser tests and five isolated AI lifecycle
  browser tests passed. The browser coverage includes cancel/retry, refresh
  recovery, rejected-output hiding, model outage, account switching, session
  revocation, export/deletion, and default-off memory UI.
- Added a real isolated SMTP-to-Mailpit scheduled-reminder integration test.
  Existing tests cover bounded database/Redis readiness and model, email, and
  worker failure paths.
- Backend: 1,009 passed, 2 explicit opt-in skips; frontend: 40 passed.
  TypeScript, OpenAPI drift, and Next production build passed. Local doctor and
  smoke passed at `0011_private_memory_vault`, with the accepted model and all
  six routes healthy.
- Retained desktop Chat and mobile Chat/Profile screenshots under
  `docs/evidence/local-product-stage6/` and documented remaining owner gates in
  `docs/LOCAL_PRODUCT_STAGE6.md`. Private memory was not activated; ordinary
  user RAG was not enabled or promoted.

## Local acceptance refresh — 2026-11-14

- Repeated `local:doctor`, `local:smoke`, and `local:up`; the dedicated stack
  is healthy at migration `0011_private_memory_vault`, and the accepted local
  Qwen model remains ready. LM Studio remains independently managed and bound
  to loopback.
- Added a local-only origin to `.env.test.example`; the CORS integration case
  had required one, but the prior empty template caused a test setup failure.
- Recreated a private isolated test environment on free loopback ports because
  the historical test ports were already occupied. Backend: 1,036 passed,
  2 explicit opt-in skips. Frontend: 48 passed. TypeScript, OpenAPI drift,
  and isolated-directory production build passed.
- A worker-restart integration case hit its 20-second subprocess timeout once
  under full-suite load, then passed both alone and in the full rerun.
- The owner approved local CPU evaluation of the pinned embedding model. A
  six-topic synthetic pilot scored Hit@1/MRR 1.00 across English, Hindi,
  Hinglish, and Gujarati query variants. This small pilot is not qualification;
  it processed no user notes, changed no memory/RAG gates, and does not resolve
  broader model rights.

## Local semantic-memory engineering checkpoint — 2026-11-14

- Added an optional separate semantic-search path for manually authored private
  notes, with fresh-password reauthentication, distinct per-account consent,
  encrypted vectors, owner-scoped search, bounded note count, and fail-closed
  embedding behavior.
- Added additive migration `0012_private_memory_semantic`; verified migration
  metadata against the isolated semantic test DB. The product DB stays at
  `0011_private_memory_vault`, and no account notes were embedded.
- Added Profile controls that are shown only when the server reports the
  semantic capability. Turning semantic search off deletes vectors while
  preserving manually saved notes. Chat and global RAG remain disconnected.
- Recorded owner authorization for synthetic-only evaluation of the exact
  pinned CPU Qwen embedding identity. The 24-query pilot scored Hit@1/MRR 1.00
  across English, Hindi, Hinglish, and Gujarati; it is not quality or rights
  qualification, and does not authorize processing private notes.
- See `docs/TASK_007_LOCAL_SEMANTIC_MEMORY.md` for current gates and verification.

## Local browser acceptance refresh — 2026-11-15

- `local:doctor` and `local:smoke` confirmed the existing product services,
  accepted model, and all six routes healthy; the database stayed at revision
  `0011_private_memory_vault`.
- A full actual Chromium product journey passed 1/1, covering local email
  verification, authenticated Home, accepted-model Chat and reload, synthetic
  media unlock and usage display, simulated plan switch/failure/recovery/
  cancellation, Discover reminders, export, responsive checks, and deletion of
  its synthetic account.
- The first browser attempt did not submit registration before the test timed
  out. Added a hydration readiness guard to the auth form submit button; the
  full journey then passed again. No API/server checks were loosened.
- At the time of this pre-migration browser refresh, private memory and
  ordinary-user RAG remained off and migration `0012` had not yet been applied
  to the product database. The later guarded migration is recorded below.

## Guarded local migration and model-use decision — 2026-11-15

- After explicit owner approval, created and verified the owner-only database
  backup, then applied additive migration `0012_private_memory_semantic` to
  the dedicated local product database (OID `16385`). The database now has 30
  tables at revision `0012`; the API does not run migrations automatically.
- Rechecked with `npm run local:doctor` and `npm run local:smoke`: PostgreSQL,
  Redis, Mailpit, API, web, and the accepted Qwen3-14B configuration were
  ready; all six product routes returned HTTP 200.
- The model-use approval is limited to synthetic evaluation with the pinned
  CPU Qwen embedding model. Private user notes/searches remain out of scope.
  Memory and RAG are disabled, no private notes, embeddings, or consent rows
  exist, and the embedding worker remains stopped by default.
- Reviewable source checkpoint: `ba4c00db8575b159dff489df848f66e96350d094`
  (`test(local): exercise manual memory in isolated browser`). Generated
  build/dependency artifacts remain outside that commit.

## Post-migration local browser acceptance — 2026-11-15

- Added `npm run test:browser:local-product`, a reusable Playwright journey
  that validates the private local environment file and service/database
  identity before touching the live local app. It follows persisted loopback
  ports and refuses enabled private memory or RAG.
- Against migration `0012_private_memory_semantic`, the complete synthetic
  account journey passed 1/1 using the approved Task 005 model. Registration,
  chat/reload, membership simulator transitions, Moments unlock, Discover
  reminder, export, mobile layout, and account deletion all passed.
- Follow-up local doctor and smoke passed: current migration remained `0012`,
  all six routes and the accepted model were healthy, and the embedding worker
  remained stopped. No real account or payment was used.
- The browser journey retries deletion through the normal Profile privacy flow
  during teardown if an assertion fails after account creation; teardown must
  confirm the guest state before the run can succeed.
- The final run also asserted no horizontal overflow on all six authenticated
  product routes at 390px; desktop and mobile Chat screenshots were captured.
- The guarded live-local acceptance runner and its failure cleanup are
  reviewable commits `2966731a9361775d254fa4e5e9216d71a319eb16` and
  `b0ca653b9c571a7e62db89b4e91920d731b6da2a` respectively.

## Manual-only private-memory activation preparation — 2026-11-15

- The owner requested preparation for manual-only activation review. This is
  not activation approval; the user-facing notice, encryption-key recovery
  location, and backup-retention policy remain undecided.
- Added the proposed notice and a guarded activation/rollback runbook to
  `docs/PRIVATE_MEMORY_REVIEW.md`. Semantic memory and RAG remain disabled;
  private-note processing with Qwen remains unapproved.
- A read-only query against the verified local product DB confirmed revision
  `0012`, OID `16385`, all four feature/gate flags false, and zero private
  notes, embeddings, manual consents, or semantic consents.
- The owner approved the proposed Profile notice. Implemented it as manual
  memory consent policy v2, including disclosure that category/origin metadata
  is unencrypted and that independent local backups may retain ciphertext.
  Key recovery and the backup-retention period remain undecided, so activation
  remains blocked.
- Restarted the tracked local stack without migrating or removing its volume.
  Doctor/smoke confirmed the accepted model, migration `0012`, and all six
  routes. The live Qwen browser journey produced approved responses in all
  four modes and observed policy v2 with both memory availability flags false.
  Frontend tests passed 50/50; TypeScript and API drift passed.
- Focused manual-memory and security API tests passed 20/20 on a fresh marked
  DB. A separate full backend run's SMTP flake and worker-restart timeout stay
  open for production readiness per owner direction.
