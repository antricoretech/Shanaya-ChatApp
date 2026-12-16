# Local product Stage 5 — gated private memory

## Implementation

Stage 5 adds a separately reviewable, owner-scoped private-memory vault. It is
not a chat feature. No conversation history is mined, and no saved memory is
inserted into prompts or retrieval. The accepted Task 005 model and persona
remain unchanged; ordinary-account RAG remains disabled.

Migration `0011_private_memory_vault` adds only three consent fields to
`user_preferences` and an owner-scoped `private_memories` table. The table
contains encrypted title/content, an allowlisted category, a fixed
`user_authored` origin, timestamps, a user foreign key with cascade deletion,
and owner indexes. No embedding, conversation relation, speculative search
schema, or new global RAG source was added.

The API supports:

- `GET /v1/private-memory/status`
- `PUT /v1/private-memory/consent`
- `GET` and `POST /v1/private-memory`
- `PATCH` and `DELETE /v1/private-memory/{memory_id}`

Opt-in requires a recent password reauthentication, the current policy version,
the server owner gate, and a separate Fernet key. Notes are manually entered,
trimmed and bounded. Owners can read, correct, edit, delete, and export notes.
Turning consent off clears primary account rows. Account deletion cascades to
the notes; the normal account export includes consent state and decrypted
notes. Operator backup files remain independent and are not changed by these
actions. A missing or mismatched decryption key fails closed with a sanitized
error.

## Gate status

The local private environment contains an owner-only generated key, but the
runtime flags remain false:

- `SHANAYA_PRIVATE_MEMORY_ENABLED=false`
- `SHANAYA_PRIVATE_MEMORY_PRIVACY_GATE_APPROVED=false`
- `SHANAYA_KNOWLEDGE_RAG_ENABLED=false`

No local account has opted in and the new memory UI reports the owner gate as
pending. Do not enable either private-memory flag until the owner completes the
separate privacy/security review. Key provisioning does not activate memory.

## Verification

- Integration database backup before migration:
  `~/Library/Application Support/Shanaya/stage2-integration/backups/stage5-pre-migration-20261114T124127Z/database.dump`
  (mode `0600`, SHA-256
  `e073b39c17c51fca3c8a201e2e8c1bdbba82dcbf787fc376547e650bb65a9f1b`).
- Local product database backup before migration:
  `~/Library/Application Support/Shanaya/local-product/backups/shanaya-20261114T124224Z-b6a1b749ccbf`
  (owner-only manifest and dump, source OID `16385`, revision `0010`).
- Both databases were explicitly upgraded to `0011_private_memory_vault`.
- Backend suite: 1,007 passed; 2 explicit skips. The skipped cases require
  destructive migration opt-in and live-model qualification opt-in.
- Dedicated private-memory API tests: 2 passed. They verify consent,
  reauthentication, field encryption, export, edit, consent withdrawal,
  cross-owner denial, and validation.
- Frontend: 40 passed. TypeScript, generated OpenAPI drift check, and Next.js
  production build passed.

Browser and full-local acceptance is tracked in the Stage 6 work. The
owner-gated memory opt-in journey remains intentionally unavailable until the
separate review is approved.
