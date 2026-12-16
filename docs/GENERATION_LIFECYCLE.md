# Generation lifecycle and authenticated SSE

## Modules and data

- `inference/contracts.py`: retained transport-neutral immutable contracts.
- `inference/openai_compatible.py`, `profile.py`, `sse.py`: verified local capabilities, strict private Chat Completions parsing and bounded UTF-8 SSE.
- `generations/service.py`: short owner-scoped transactions, reservation, global admission, fences, cancellation, atomic completion and bounded stale-attempt cleanup.
- `generations/runner.py`: existing Persona Engine assembly, private generation, complete-output gate, authorization revalidation, persistence, then approved-text delivery.
- `generations/safety.py`: versioned-config-based structural/literal checks. These checks do **not** guarantee semantic safety or detect all multilingual jailbreaks.
- `api/v1/generations.py`, `schemas/generations.py`: authenticated/CSRF-protected API and generated discriminated event contracts.
- `lib/api/generation-stream.ts`, `account-client.ts`: bounded framing, ordering/duplicate/terminal checks, account-epoch cancellation across every asynchronous boundary.
- `app/api/v1/[...path]/route.ts`: fixed upstream, cookie/CSRF/request-ID forwarding, configurable streaming timeout, response cancellation and no buffering/cache transforms.
- `AccountChat.tsx`: genuine persisted assistant messages, composing state, Stop, explicit retry, mode changes, status recovery, near-bottom scrolling and responsive composer. Guest simulation remains separate.

Migration `0003_generations` adds one durable attempts table, nullable generated-message linkage, scoped composite ownership/target FKs, unique owner/client retry key, unique active attempt per conversation, unique completed target and unique assistant per generation. No business/memory/retrieval/payment tables were added. Session deletion uses SET NULL; authorization still requires the captured live session. Existing messages remain untouched.

## State and transactions

`pending → running → completed | failed | cancelled`; running cancellation passes through `cancelling` until the execution is stopped/reaped. Terminal states are durable. New retries use a **new** client UUID and an explicit failed/cancelled prior ID for the same latest unanswered user message.

1. Save the user message using its existing idempotent message UUID.
2. Reserve an attempt against the latest user message and conversation version. Reject archived, stale, already answered or concurrently active targets. Existing retry keys are recoverable during model/Redis outages; mismatched reuse is a conflict. Starting a pending attempt also checks Redis availability without charging the quota twice. New reservations require the verified model and functioning Redis abuse controls (5 per account/minute by default, plus IP bound).
3. Claim in a short PostgreSQL transaction. A transaction-scoped advisory admission lock serializes the global active-lease check across API workers. The runtime itself is loaded parallel=1. Capture a bounded owner-scoped snapshot and immutable persona/profile/parameter versions. Commit before contacting inference.
4. Heartbeat the 20 s lease every ≤1 s with a unique fencing token; recheck session, active user, conversation/version, cancellation and 120 s deadline. No SQL transaction or session is held while awaiting provider output.
5. Generate privately, checking correlation/sequence, final-only format, limits and safety. Revalidate user/session/conversation/version/lease/fence under locks. Insert the server-authored assistant and increment message sequence/conversation version **in the same transaction** that marks completion. Unique constraints prevent duplicates.
6. Only after that commit, deliver approved text in bounded SSE chunks and a completed event. Recheck captured session authority before each batch. A disconnect after commit does not undo a valid saved answer; recover it by status.

Mode/archive changes invalidate active attempts. A new user message is rejected while active work exists; its already-saved UUID replay remains idempotent. Deletion cascades attempts/messages. Logout, deactivation, account deletion, idle/absolute expiry and lease loss prevent stale persistence. Cleanup never recreates deleted rows.

Disconnect/shutdown cleanup is bounded and shielded from Starlette's level-triggered cancellation. If cleanup cannot reach PostgreSQL, the worker reaps expired leases in batches of at most 100. No automatic model replay occurs. Lost commit acknowledgements are reconciled from durable state; `commit_unknown` instructs status recovery, not blind retry. Completed replies can be read after reconnect even when the model is offline.

Lock order: admission advisory lock (claim only), user, originating session (where required), conversation, generation. Heartbeat uses conditional updates rather than holding these locks. Lease fencing protects writes if a crashed process's provider request outlives its lease; LM Studio parallel=1 bounds local provider execution. This is not a general distributed inference scheduler.

## API inventory

All below require the account cookie; all POSTs also require exact allowed Origin and in-memory CSRF:

| Method | `/v1` path | Purpose |
| --- | --- | --- |
| GET | `/inference/status` | Disabled/ready/unavailable, public model label and delivery policy |
| POST | `/conversations/{id}/generations` | Reserve idempotent attempt |
| GET | `/conversations/{id}/generations?user_message_id={uuid}&limit=20` | Bounded recent attempts; max 50 |
| GET | `/conversations/{id}/generations/{generation_id}` | Recover durable state/approved saved assistant |
| POST | `/conversations/{id}/generations/{generation_id}/stream` | Claim once, privately generate, then gated SSE |
| POST | `/conversations/{id}/generations/{generation_id}/cancel` | Idempotent durable cancellation intent |

SSE types: `generation_started`, `text_delta`, `generation_completed`, `generation_failed`, `generation_cancelled`. Each has generation UUID, stream UUID, monotonic sequence and request ID. Only `text_delta` contains approved text; never provider reasoning. OpenAPI includes the discriminated union as `PublicGenerationEvent`; generation/drift scripts remain the contract source of truth.

Exact duplicate browser events are ignored; conflicting duplicates, mixed stream/generation IDs, ordering gaps, invalid UTF-8, oversized frames/output and events after a terminal state are rejected. A truncated stream requires GET status. Refresh never automatically replays inference. A pending, unexecuted reservation offers explicit Continue; running/cancelling attempts are polled; terminal failed/cancelled attempts offer explicit retry. No account conversation is written to localStorage.

Example (shell placeholders; do not commit cookie jars/tokens):

```bash
# Obtain cookies/CSRF through the established local account flow first.
curl -b "$COOKIE_JAR" http://localhost:3000/api/v1/inference/status
curl -b "$COOKIE_JAR" -H 'Origin: http://localhost:3000' -H "X-CSRF-Token: $CSRF" \
  -H 'Content-Type: application/json' -d '{"client_generation_id":"<new-uuid>","user_message_id":"<saved-user-message-uuid>","expected_conversation_version":2}' \
  "http://localhost:3000/api/v1/conversations/$CONVERSATION_ID/generations"
curl -N -X POST -b "$COOKIE_JAR" -H 'Origin: http://localhost:3000' -H "X-CSRF-Token: $CSRF" \
  -H 'Accept: text/event-stream' "http://localhost:3000/api/v1/conversations/$CONVERSATION_ID/generations/$GENERATION_ID/stream"
curl -b "$COOKIE_JAR" "http://localhost:3000/api/v1/conversations/$CONVERSATION_ID/generations/$GENERATION_ID"
curl -X POST -b "$COOKIE_JAR" -H 'Origin: http://localhost:3000' -H "X-CSRF-Token: $CSRF" \
  "http://localhost:3000/api/v1/conversations/$CONVERSATION_ID/generations/$GENERATION_ID/cancel"
```

## Rollback and operational limits

Disable inference and stop/drain generation work first. Prefer retaining the additive migration while rolling application code back to Task 004. A reviewed backup and stopped writers are required before `alembic downgrade 0002_accounts_conversations`: it drops attempt metadata and generated-message linkage. No automatic downgrade or production cleanup was performed. The isolated migration tests verify downgrade/upgrade independently.

API JSON error details remain sanitized; in-band failures expose allowlisted codes only. Runtime settings/asset changes invalidate preflight assumptions: stop work and reverify. Private prompts are processed transiently by the local model server. Disk encryption, backup retention, secure deployment, provider authentication, operational access control and independent safety/security evaluation remain future reviews.
