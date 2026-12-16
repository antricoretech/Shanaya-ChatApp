# Shanaya App Project Plan

## Task 006.4 Phase B1.1 — migration-test incident closure

The unsafe downgrade fixture has been removed from the shared integration
database path. Normal API test setup now verifies the current migration head
read-only. Destructive roundtrip tests require explicit opt-in and create a
unique loopback database with a run marker, OID and protected-database checks.
A separate populated API database passed a preservation comparison before and
after the destructive roundtrip. The previous test records lost during B1
remain unrecoverable from evidence available in the inspected locations; no
restore was attempted. See the [B1.1 completion report](TASK_006_4_B1_1_COMPLETION.md)
and [incident report](TASK_006_4_B1_1_INCIDENT_AND_SAFETY.md).

At the B1.1 checkpoint, the corrective branch was based on approved B1 commit
`dfc204e372ccad95c1325f504c475009edf34f76`. Owner acknowledgment of the
irrecoverable test-data loss remained necessary for final B1 sign-off. Phase B2,
RAG rollout, and Task 007 had not started at that checkpoint.

## Task 006.4 Phase B1 — reliability and exploratory qualification fixture

Phase B1 isolates a confirmed late-acquisition lease leak when a waiting
embedding request is cancelled, times out, or disconnects. The bounded fix
releases late leases without changing the OS lock. Additional synthetic
cross-process tests verify physical inference exclusion, expired-lease fencing,
fail-stop recovery, and one fenced persistence result. A 30-topic synthetic
retrieval fixture and small exploratory lexical/exact-vector/hybrid comparison
are recorded in [B1 evidence](TASK_006_4_PHASE_B1_EVIDENCE.md). No rights,
editorial, language-quality, or production claims are made.

At the B1 checkpoint, the browser harness failed closed unless database, Redis, SMTP, and
Mailpit are explicitly isolated and loopback-bound. The 200-pair matched
browser study is prepared but not run. Human packet scores remain blank and
the blind mapping stays private. Task 005 defaults and ordinary-user RAG
default-off behavior remained unchanged. Task 007 was not authorized at that
checkpoint; the later full local product request separately authorized gated
Stage 5 implementation.

## Task 006.4 Phase A — reliability and qualification preparation

The approved Phase A work secures reviewer assignment mappings outside the
checkout, removes the inherited compromised Task 005.1 mapping from the active
branch without rewriting history, and reblinds the local Task 006.3 synthetic
review packet. It adds one host-local embedding model service with bounded
admission, physical-inference locking, fail-stop cancellation, bounded
supervision, and resource monitoring. The CPU model identity and Task 005
chat/persona defaults remain unchanged. See
[`TASK_006_4_PHASE_A_EVIDENCE.md`](TASK_006_4_PHASE_A_EVIDENCE.md).

At its approval checkpoint, Phase A prepared blank templates and a 30-topic development-corpus plan only.
It does not create corpus content, claim source rights, contact reviewers,
execute the full held-out qualification study, enable ordinary-user RAG, or
authorize Task 007. Commercial embedding rights and owner/editorial/reviewer
decisions remain open.

## Approved baseline: frontend foundation

Task 001 keeps the project on Next.js 15, React 19, TypeScript, and Tailwind CSS. It establishes route-level screens, reusable UI modules, validated browser-local state, and a typed API boundary. The local deterministic chat, mock membership controls, sample releases, and gallery entitlements remain prototype behavior.

Task 001 is approved following 10 passing frontend tests, TypeScript and production build checks, and eight passing manual visual QA checks confirmed by the user.

## Task 002: backend foundation

Keep Next.js at the repository root. Add the Python 3.12 FastAPI package under `apps/api/`, with locked uv dependencies, async SQLAlchemy/asyncpg, Alembic, and Redis asyncio. Local PostgreSQL 17 and Redis run through digest-pinned Compose services bound to loopback host ports.

Task 002 included only operational routes: `/v1/health` and `/v1/ready`. Readiness requires PostgreSQL and the correct Alembic revision. Optional Redis outages report a degraded state; required Redis outages return 503. The initial migration creates no business tables or extensions.

The application factory owns resource lifecycle; request dependencies own sessions; callers explicitly commit transactions. Shared error schemas, request IDs, sanitized structured logs, and explicit CORS origins form the API boundary. FastAPI OpenAPI generates committed TypeScript transport types, with an automated drift check.

See [backend setup](BACKEND_FOUNDATION.md) and [Git preservation record](GIT_SAFETY.md). API settings intentionally accept loopback database/cache hosts for this local foundation; remote TLS deployment needs a later review.

## Frontend structure

- `app/components/` contains the shared shell, navigation and screen components used by each route.
- `app/home`, `app/chat`, `app/moments`, `app/discover`, `app/membership`, and `app/profile` contain the six dedicated App Router screens.
- `app/layout.tsx` provides the global state provider, app shell, metadata, and global stylesheet.
- `lib/types.ts`, `lib/state.ts`, and `lib/data.ts` define domain types, persistence validation and prototype catalog values.
- `lib/api/client.ts` retains the future catalog/domain interface; `account-client.ts` consumes generated account/conversation/persona transport types.
- `tests/` covers frontend interaction and persistence behavior using Vitest and React Testing Library.

## Milestones

1. **Task 001 — frontend foundation:** approved; six routes and validated local demonstrations.
2. **Task 002 — backend foundation:** approved; FastAPI/PostgreSQL/Redis infrastructure.
3. **Task 003 — authentication and conversation persistence:** approved at `181f9d9cdc879be1ba7e703b0731b6e0d691520a`.
4. **Task 004 — Persona Engine:** approved at `55a95220`; versioned identity, deterministic modes, private context, disabled inference contracts and preview metadata.
5. **Task 005 — live inference:** implementation approved; verified local LM Studio adapter, durable attempts, gated SSE and real assistant persistence. Completion/quality review pending.
6. **Task 006 — knowledge retrieval/RAG:** implementation approved on `feature/knowledge-rag`; RAG disabled by default; approved source corpus, embedding model, and quality acceptance remain gated.
7. **Task 006.1 — real embedding/RAG qualification foundation:** engineering work on `feature/rag-qualification` is complete pending review; mock-only worker, versioning, snapshots, citation structure, and a small inconclusive evaluation fixture are in place. Model download, external corpus, and rollout remain separately gated.
8. **Task 006.2 — controlled local embedding and RAG qualification:** completed engineering implementation on `feature/rag-live-evaluation`; CPU passed vector correctness, MPS failed the frozen CPU-cosine tolerance, and the small synthetic retrieval pilot remains inconclusive. The prose metric correction is recorded in [Task 006.2 metric correction](TASK_006_2_METRIC_CORRECTION.md).
9. **Task 006.3 — RAG qualification closure:** authorized on `feature/rag-qualification-closure`; clean Task 006.2 application changes were reconstructed from the approved Task 006.1 base without user-owned staged paths. CPU batch calibration, query-level metric recomputation, worker lease/fencing fault tests, and a two-pair isolated RAG-on/off pilot are recorded. Multilingual quality and false-positive cells remain underpowered; qualified human review and browser latency acceptance are pending. Ordinary-user RAG remains off; final rollout has not been approved. See [Task 006.3 evidence](TASK_006_3_EVIDENCE.md).
10. **Private memory local track:** separately authorized under local product Stage 5 and implemented behind default-off consent/security gates. Activation and any chat retrieval require separate explicit owner approval.

Server-enforced local media entitlements and release scheduling were completed
in local-product Stages 2–3; the local billing simulator is available without
processing payments. Production payment processing, authorized non-synthetic
catalog content, and public deployment remain separately scoped future work.

Subscription prices, quotas, and included feature definitions remain the existing illustrative prototype values until separately approved.

## Task 006: knowledge base and RAG foundation

Task 006 is based on approved Task 005.3 commit `06b4e4f668368c608b4af1dacfa89d87891471c4`, on branch `feature/knowledge-rag`. It preserves the accepted Task 005 inference/persona release and all existing routes, authentication, guest-demo behavior, local chat interactions, and subscription tiers. See [knowledge architecture](KNOWLEDGE_BASE.md), [source governance](KNOWLEDGE_SOURCES.md), [embedding gate](KNOWLEDGE_EMBEDDINGS.md), [operator and rollback procedure](KNOWLEDGE_OPERATIONS.md), and [synthetic evaluation limits](KNOWLEDGE_EVALUATION.md).

The FastAPI knowledge module is isolated under `apps/api/src/shanaya_api/knowledge/`; migration `0004_knowledge_base` adds rights-tracked source records, immutable revisions/chunks, embedding versions, ingestion jobs, and review events. PostgreSQL 17.11 is built from the existing pinned image with pgvector 0.8.7. The app role can read only a publication-filtered view; a restricted local operator CLI owns source registration, rights checks, ingestion, review, publication, depublication, and removal. Global knowledge has no relation to user memory.

Retrieval runs only after owner-authorized conversation context selection. It filters publication, active revision, source rights, embedding version, language, and category inside both exact vector and lexical candidate queries before RRF, then revalidates final rows. Retrieved excerpts are bounded and labeled untrusted. The feature flag defaults off and no browser route can enable it. The Task 005 model/persona configuration has not changed.

At the close of initial Task 006 implementation there were no approved source documents and the embedding weights had not been downloaded; that status was superseded only for the internal evaluation authorized in Task 006.2. The model-card/license wording remains unresolved. The original 26 synthetic retrieval-decision examples do not measure ranking or model quality. Do not enable RAG for normal users or promote any model/persona candidate without explicit review.

## Task 006.1: real embedding and RAG qualification foundation

Task 006.1 branches from approved Task 006 commit `0e891395c1dac3f064eaf98549e3c98d29ab33fc` on `feature/rag-qualification`. Selective commits preserve staged `AGENTS.md`/`.gitignore`, tracked `.next` files, dependency artifacts, and prior evaluation evidence. See [retrieval evaluation](KNOWLEDGE_EVALUATION.md), [embedding configuration](KNOWLEDGE_EMBEDDINGS.md), [source provenance](KNOWLEDGE_SOURCES.md), and [dependency inventory](KNOWLEDGE_DEPENDENCY_LICENSES.md).

The knowledge pipeline now records four granular source rights, durable embedding-version identities and fenced jobs, retrieval snapshots bound to immutable passage/revision/checksum references, and structural citations bound to the selected set. Embedding inference uses a separate loopback worker interface; no model-serving code or weights are present. The small 14-document/15-query synthetic evaluation fixture compares lexical, hashed mock-vector, and hybrid rankings and is explicitly inconclusive. Human semantic support review and real-model behavior have not occurred.

The pinned Qwen candidate remains gated: Hub metadata and the publisher announcement state Apache-2.0, while the pinned model card also describes the model as proprietary and the pinned repository listing has no standalone `LICENSE`. This is a documented provenance concern, not legal certification. No Qwen model or runtime dependency was downloaded or added. No external source was crawled, ingested, or published. Task 007 remains unauthorized.

Task 006.2 supersedes the Task 006.1 “not downloaded” status only for the narrowly approved internal evaluation. The exact pinned artifacts and isolated locked worker are documented in [Task 006.2 evidence](TASK_006_2_EVIDENCE.md); no external content or ordinary-user RAG access is enabled.

## Task 003: accounts and conversation persistence

Task 002 was approved at `b7d0ba352838eec53c7fde8ac472773730072aac`. Task 003 implementation was explicitly approved with email-first verification, opaque PostgreSQL sessions, Redis abuse controls, a fixed same-origin proxy, encrypted transactional mail and private user-message persistence. See [full architecture and contracts](AUTH_CONVERSATIONS.md).

The root Next.js application now adds `lib/auth-context.tsx`, `lib/api/account-client.ts`, six account-flow routes, `app/components/account/` and the fixed `/api/v1` proxy. The original domain and guest persistence modules remain unchanged. Account caches live in memory, are invalidated across logout/expiry/account switching, and never import demo history.

FastAPI adds modular `auth/`, account/conversation routers, reviewed ORM models and migration `0002_accounts_conversations`, plus an explicit email/deletion worker. Auto is only a stored default mode; no inference or automatic tone logic exists. Mailpit supports local delivery. Deletion/retention and provisional policy limitations are documented explicitly. Production readiness remains a later review.

Task 003 completion is officially approved. Task 004 implementation was approved with mandatory refinements.

## Task 004: Persona Engine

Keep the existing schema and authentication behavior. Add immutable Pydantic-validated persona assets, a conservative deterministic Auto selector with manual precedence, owner-scoped bounded context assembly, model-independent generation/event contracts and a disabled runtime adapter. A read-only persona-state endpoint returns only versioned preview metadata. The Chat UI labels previews explicitly while saving only genuine user messages.

Effective Auto styles are transient; `balanced` is internal, not a fifth user mode. Context extensions for knowledge/memory are contracts only. The 120-case synthetic fixture and regression checks validate structure and rules; real language quality, inference safety, latency and model compatibility require Task 005 evaluations. See [Persona Engine architecture](PERSONA_ENGINE.md).

Task 004 was approved at `55a95220d0c600d5bcd37d4668e51e9319e8be9c` with its 258 backend, 22 frontend and six Chromium baseline preserved for Task 005.

## Task 005: live AI chat

Retain root Next.js and `apps/api`. Extend the existing provider contracts and Persona Engine rather than duplicating tone/context logic. Add one reviewed migration for durable generation attempts and scoped assistant linkage. PostgreSQL owns attempt state, admission leases/fences, retry IDs and atomic completed answers; Redis is only required for new-work abuse controls.

The API privately streams from verified Qwen3-14B Q4_K_M through OpenAI-compatible Chat Completions, then validates the entire reply and revalidates authority before committing and delivering approved text over authenticated POST SSE. This MVP does not promise immediate model-token delivery. Browser refresh recovers durable status rather than replaying inference.

See [runtime setup](LM_STUDIO_SETUP.md), [generation architecture/API/rollback](GENERATION_LIFECYCLE.md), [live evaluation](MODEL_EVALUATION.md) and [completion report](TASK_005_COMPLETION.md). Model quality and multilingual human acceptance remain separate from transport correctness. Task 006 was later separately approved; Task 007/private memory remains unauthorized.


## Task 005.1: multilingual quality remediation

Task 005 technical infrastructure is accepted at `e1779a4140d8045b39972034cde5ed74bd0ff8cf`. The multilingual branch adds deterministic, scoped language/script/address resolution, schema-2 persona candidates, a balanced 96-conversation generated-continuity evaluation and a separate multilingual safety supplement. It retains the existing model, non-thinking control, deadlines, ownership, generation lifecycle and root frontend.

The candidate is frozen for review, not promoted by default. Persona/prompt 1.1.0 adds feminine grammatical voice, respectful defaults and natural-language guidance; policy/selector stay 1.0.0. Prompt 1.2.0 examples are experimental only. See [quality architecture/workflow](MULTILINGUAL_QUALITY.md) and [completion report](TASK_005_1_COMPLETION.md).

Script adherence improved in observed cases, while language quality, factual continuity, voice and performance still have weaknesses/regressions. Qualified human review and performance sign-off remain pending. Task 006 planning began only after the later Task 005.3 review-preparation approval; no multilingual candidate was promoted.

## Task 005.2: multilingual qualification and runtime stabilization

This phase added privacy-safe generation spans, controlled browser timing comparisons, a typed execution ledger, strict candidate freeze and sealed acceptance workflow, and a versioned opt-in grounded persona/language-correction candidate. It preserved the exact local Qwen runtime/profile and accepted baseline default. Both uninterrupted endurance sessions completed for 7,200.012 seconds and 208/208 approved turns; the grounded window had no unexpected model-unavailability event. The observer handoff had a documented five-minute gap. The 64-conversation sealed set and counterbalanced browser comparison passed their aggregate technical guardrails, with localized latency regressions retained for review. Independent native-speaker reviews remain pending. **The candidate is not promoted.** Task 006 was subsequently approved without changing the Task 005 default. See [Task 005.2 report](TASK_005_2_COMPLETION.md) and [protocol/evidence](evaluation/task0052/PROTOCOL.md).

## Local product completion — active implementation

The owner has prioritized a complete application running on the existing Mac
before any public-deployment work. Implementation is taking place in the
isolated `feature/local-product-completion` worktree based on approved
migration-safety checkpoint `fa7bfdf30b9541f6c80a395bc7568f7beb130528`.
The original staged `AGENTS.md`/`.gitignore`, generated `.next` data, the
Phase B2A worktree, local model artifacts, review keys, databases, volumes,
and synthetic evaluation evidence remain preserved.

Work is checkpointed in six stages: (1) local startup, safety and backup;
(2) Home, Moments and Discover; (3) server membership and entitlements with
a clearly labeled local billing simulator; (4) profile and export; (5) private
memory and controlled knowledge workflows; and (6) browser acceptance. The
accepted Task 005 model/persona baseline remains in use. Ordinary-user RAG
stays disabled until its prior qualification gates pass. Private memory may
be implemented only after its privacy/security design receives owner review;
its existing chat fallback remains functional. No public services, real
payments, third-party outreach, or unapproved content are in scope.

Stage 1 local setup and operational commands are described in
[`LOCAL_DEVELOPMENT.md`](LOCAL_DEVELOPMENT.md). Checkpoint reports and exact
commit IDs are added here as each stage is completed.


### Stage 1 checkpoint — local startup and operations (complete)

The new private local environment, digest-pinned PostgreSQL/pgvector, Redis,
Mailpit, API, maintenance worker, Next.js, and accepted Task 005 model now run
on loopback. Startup verifies ownership of the Compose project, migration
identity, application health, web routes, and model identity. Migrations run
only for a fresh empty database or through the explicit safeguarded command.
Backup and disposable restore were rehearsed without deleting a database or
volume. RAG remains off. See the Stage 1 verification in
[`LOCAL_DEVELOPMENT.md`](LOCAL_DEVELOPMENT.md).

### Stage 2 checkpoint — Home, Moments, and Discover (complete)

The dedicated local database now has migration `0008_local_catalog`, synthetic
media and release records, account-scoped favourites and interests, and
durable opt-in reminder scheduling through encrypted outbox delivery to
Mailpit. Authenticated screens read their account data from FastAPI; guest
prototype behavior remains local. SVG media is path-confined, authenticated
where private, and sandboxed. No external media was ingested, and no media
entitlement is represented as implemented: premium full-asset requests fail
closed pending Stage 3. Signed-in screens do not display demo membership or
quota values. Chrome verified registration/verification, dashboard separation,
favourite persistence, reminder subscription, and mobile layout. See
[`LOCAL_DEVELOPMENT.md`](LOCAL_DEVELOPMENT.md) for details and limits.

### Stage 3 checkpoint — membership and local entitlements (complete)

Migration `0009_membership_entitlements` adds account-scoped subscription,
event, and media-unlock records. API plans, usage, and unlock decisions are
server-backed. The existing three tier definitions remain unchanged. The
local-only simulator supports plan switching, simulated payment failure and
recovery, and period-end cancellation; it has no payment provider. Failure
blocks new unlocks while preserving prior unlocked access. Backend tests:
1,002 passed, 2 explicit opt-in skips; frontend tests: 37 passed; TypeScript,
OpenAPI drift, production build, all 6 browser regression tests, and focused
local Membership browser checks passed. See `LOCAL_DEVELOPMENT.md` and
`CHANGELOG.md`.

### Stage 4 checkpoint — profile, export, and account controls (complete)

Migration `0010_profile_privacy_controls` adds account-owned language/default
mode preferences and privacy-safe deletion status tracking. Profile edits,
preference persistence, session revocation, password recovery, reactivation,
and deactivation remain account-backed. New conversations use the saved
default mode; saved language is used only when conversation evidence is
unclear, while clear content and explicit user requests take precedence. JSON
export requires recent password reauthentication
and includes owned profile, acknowledgement, conversation/message, catalog,
reminder, membership, and unlock data while omitting credential/session
secrets. Account deletion revokes sessions immediately; the local worker
removes primary account records and a restricted HttpOnly status cookie lets
the signed-out Profile screen monitor completion. Operator backups are
separate files and are not pruned by deletion.

Verification: backend 1,004 passed and two explicit opt-in tests skipped
(disposable migration roundtrip and live-model Task 006.3 evaluation).
Frontend 39 passed; TypeScript, OpenAPI drift and production build passed.
Seven isolated Chromium tests passed, including preferences, export, and
deletion completion. Dedicated local database backup, migration, doctor, and
six-route smoke succeeded. See `LOCAL_DEVELOPMENT.md` and `CHANGELOG.md` for
the regression counts and skip descriptions.

The next phase requires review of the privacy/security gate before any private
memory activation. Ordinary-user RAG remains off.

### Stage 5 checkpoint — private memory and controlled knowledge workflows

Stage 5 implementation is complete as a separately reviewable, default-off
module. Migration `0011_private_memory_vault` adds only user consent metadata
and owner-scoped records; it creates no embedding table, chat relation, or
retrieval endpoint. User-entered titles and note text use a separate Fernet
key stored only in the owner-only local environment. Consent requires current
password reauthentication and the exact policy version. Owners can create,
view, edit, delete, export, and withdraw consent; withdrawal removes primary
account rows. Local backup files remain separate and are not changed by
account deletion or consent withdrawal.

The privacy/security owner gate and app flag remain false. The local encryption
key was provisioned, but no account has opted in and chat cannot access memory.
The accepted Task 005 model/persona defaults are unchanged. Ordinary-user RAG
is disabled. Backend verification: 1,007 passed, two opt-in tests skipped;
frontend: 40 passed; TypeScript, OpenAPI drift, and production build passed.
The integration database was backed up and explicitly migrated to `0011`;
the local product database was backed up and explicitly migrated from `0010`
to `0011`. See [`LOCAL_PRODUCT_STAGE5.md`](LOCAL_PRODUCT_STAGE5.md).

### Stage 6 checkpoint — integration acceptance (complete with owner gates)

The local Chromium product journey passed with Mailpit and a real response from
the accepted Qwen model. It covered registration/verification, profile
preferences, chat and saved history, Moments favourites/unlock, simulated
membership, Discover reminders, export, responsive layouts, and account
deletion. A synthetic account's preference and favourite survived a complete
local stack restart. The reminder worker delivered through real isolated SMTP
to Mailpit. The desktop and 390px mobile screenshots are in
[`LOCAL_PRODUCT_STAGE6.md`](LOCAL_PRODUCT_STAGE6.md).

Final regression: backend 1,036 passed/2 explicit opt-in skips; frontend 48
passed; TypeScript, OpenAPI drift, production build, 8 account/profile browser
tests, 5 AI lifecycle browser tests, and the local real-model browser journey
passed. `local:doctor` and `local:smoke` confirmed migration `0011`, all local
services and routes, and the accepted model. Exact browser journeys and
limitations are recorded in [`LOCAL_PRODUCT_STAGE6.md`](LOCAL_PRODUCT_STAGE6.md).

The local application is ready for owner review, with two gated capabilities
still explicitly unavailable: private-memory activation awaits its separate
privacy/security owner approval, and ordinary-user RAG remains off until the
existing rights, corpus, human-quality, and performance qualification gates
pass. The accepted Task 005 defaults remain active. No public deployment work
or Task 007 activation has occurred.

A supplementary one-case synthetic RAG browser smoke used a separate marked
test database. It discovered and corrected a generated CPU embedding-version
label mismatch; the corrected run retrieved one passage, generated a supported
`[K1]` answer, and passed persistence after reload. The initial failure is
retained; this is operational-path evidence only, not RAG qualification. The
local product flag remains false. See
[`LOCAL_RAG_BROWSER_EVALUATION.md`](LOCAL_RAG_BROWSER_EVALUATION.md).

The current local verification recreated an isolated, private test environment
on free loopback ports and reran the backend suite (1,036 passed, 2 explicit
opt-in skips), frontend suite (48 passed), type check, contract drift check,
and isolated-directory production build. A 24-query synthetic CPU embedding
pilot passed Hit@1/MRR on six topics in English, Hindi, Hinglish, and Gujarati;
it does not qualify semantic memory or RAG. The owner approved synthetic-only
CPU Qwen evaluation. No private account content may be processed by it.

## Local semantic-memory implementation checkpoint — 2026-11-14

An optional, default-off, owner-scoped semantic-search implementation now
exists for manually entered private notes. It requires a distinct semantic
processing consent and is not connected to Chat or RAG. The owner later
approved the guarded additive migration after the local database was backed up
and verified; the local product DB is now at revision
`0012_private_memory_semantic`. No private user notes have been embedded and
no user has opted in.

The owner-approved Qwen use is limited to synthetic local CPU evaluation of the
exact pinned identity. A 24-query synthetic pilot scored Hit@1/MRR 1.00 in
English, Hindi, Hinglish, and Gujarati slices; it is not qualification and does
not approve applying the model to private notes. The broader rights question
and private-memory notice/key/retention approval remain open. See
[`TASK_007_LOCAL_SEMANTIC_MEMORY.md`](TASK_007_LOCAL_SEMANTIC_MEMORY.md).

## Current local acceptance refresh — 2026-11-15

The running local product passed `local:doctor` and `local:smoke`, including
all six routes and accepted model identity. The real local Chromium journey
passed 1/1 after correcting the auth request lifecycle: an unauthenticated
initial `/me` response no longer invalidates a concurrent registration/CSRF
request. A focused Vitest regression covers that overlap. The journey completed
authenticated Home, registration, real model chat, local media unlock and
usage counters, simulated plan switch/failure/recovery/cancellation, Mailpit
reminder, export, mobile checks, and synthetic account deletion. The owner
approved and the local operator completed the guarded migration to `0012` after
a verified backup. Memory and RAG remain disabled; no private notes or vectors
were created. The shared browser test DB's claimed revision/schema mismatch is
now detected before direct test startup; reusable isolated runs instead use
fresh marked databases. The account/profile Chromium suite passed 8/8 and the
deterministic AI lifecycle suite passed 5/5 on fresh schemas. See
[`LOCAL_PRODUCT_STAGE6.md`](LOCAL_PRODUCT_STAGE6.md).
