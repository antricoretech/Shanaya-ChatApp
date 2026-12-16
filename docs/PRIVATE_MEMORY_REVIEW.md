# Private memory local review packet

**Status: manual-only notice approved; activation is not approved or active.**
On 2026-11-15 the owner approved the proposed manual-notes notice and asked to
prepare the vault for activation review. This is not permission to enable the
feature. Key recovery and backup-retention choices below remain open. Semantic
retrieval and ordinary-user RAG are not approved.

## Current local state

- A read-only check of the private local environment and product database
  confirmed the local file is mode `0600`; manual-memory, privacy-gate,
  semantic-memory, and RAG flags resolve to `false`. The manual-memory consent
  notice is owner-approved policy `private-memory-local-v2`.
- The dedicated product database is at migration
  `0012_private_memory_semantic`. The owner approved the guarded additive
  migration after a verified owner-only backup. A fresh read-only query
  confirmed zero private-memory notes, embeddings, base-memory consents, or
  semantic-processing consents.
- The local Fernet key is present in the private environment, but neither the
  key nor a key fingerprint is included in Git or in a database backup.
- The feature is unavailable in Profile. Existing chat does not read or write
  memory.

## Implemented scope and controls

The implemented feature is limited to notes a user authors manually. The API
requires account authentication and CSRF protection for writes, recent
password reauthentication for opt-in, a matching consent-policy version,
owner-scoped reads and mutations, bounded title/content fields, encrypted
title and content fields, and a separate configured Fernet key. Users can
view, edit, delete, export, and withdraw consent; withdrawal deletes primary
database rows, and account deletion cascades those rows. The Profile notice
warns users not to store passwords, payment details, or information they do
not want retained.

The table contains no embedding, conversation linkage, or retrieval fields.
No memory is sent to the chat model or the global knowledge/RAG pipeline.
Category and origin metadata remain plaintext; title and note content are
encrypted. Owner-only backups can retain ciphertext after deletion and are
outside account deletion. The matching key must be restored separately to
read any backed-up notes; see [local key recovery](LOCAL_DEVELOPMENT.md).

Relevant evidence is in `apps/api/tests/integration/test_private_memory.py`
(three integration scenarios for owner isolation, consent/policy validation,
export and deletion) and `apps/api/tests/unit/test_security.py` (default gate,
separate-key and invalid-key configuration). The local account browser suite
checks that Profile keeps the controls hidden while the gate is closed.
The focused unit file passed 14 tests on this checkpoint. Integration tests
were not run against the live product database. These are engineering evidence,
not an independent privacy review.

## Approved manual-only user notice — policy v2, 2026-11-15

> Private memory is optional and stores only notes you enter yourself. Note
> titles and contents are encrypted in the local Shanaya database on this Mac.
> Category and origin metadata are not encrypted. Notes are not created from
> conversations and are not used in Shanaya's AI responses, chat, or retrieval.
> You can review, edit, export, or delete notes and turn off private memory.
> Turning it off deletes notes from the active account database; separate
> local backups are not changed and may retain encrypted copies under the
> owner's backup-retention policy. The encryption key is stored separately;
> notes in a restored backup cannot be read without its recovery copy. Do not
> save passwords, payment details, or information you do not want retained.

The owner approved this text as written, and it is displayed in Profile under
policy v2. It describes the manual-only implementation and does not authorize
activation. When a backup-retention period is selected, finalize that sentence
and update the policy version if the user-facing copy changes.

## Manual-only activation runbook — prepared, not executed

After the pending owner decisions are recorded:

1. Establish the chosen owner-controlled key-recovery copy and verify a
   restore/round-trip without printing or committing the key. The current
   encryption key remains only in the mode-0600 private environment; no
   recovery location has been selected or verified.
2. The Profile notice is approved and recorded as policy v2. Do not change any
   subscription, chat, persona, or RAG defaults.
3. Only after explicit activation approval, set
   `SHANAYA_PRIVATE_MEMORY_ENABLED=true` and
   `SHANAYA_PRIVATE_MEMORY_PRIVACY_GATE_APPROVED=true` in the private local
   environment. Keep `SHANAYA_PRIVATE_MEMORY_SEMANTIC_ENABLED=false`, leave
   the embedding-worker URL unset, and keep `SHANAYA_KNOWLEDGE_RAG_ENABLED=false`.
4. Restart only the tracked local app processes. Verify doctor/smoke, then
   confirm a synthetic account sees manual-note controls while semantic search
   remains unavailable. Account-level opt-in still requires the user's own
   recent-password confirmation; the owner gate does not opt anyone in.
5. For rollback, set the two manual-memory flags false and restart. New note
   writes/edits are rejected; existing consented users can still review or
   delete their notes. Do not rotate or remove the encryption key while any
   encrypted notes or retained backups may exist.

No activation, key copy, or account opt-in has occurred. The approved notice
is displayed while the manual-memory feature gate remains closed.

## Owner decisions before making the manual vault available

1. Approved: the proposed notice and manual-only scope are recorded as policy
   v2. The notice alone does not activate the gate or opt any account in.
2. Name the owner-controlled encrypted recovery location for the Fernet key,
   authorize creating the recovery copy, and verify it is usable. The API
   cannot restore encrypted notes if the key is lost or replaced.
3. Decide whether owner-only backups may retain encrypted notes after account
   deletion. If yes, specify a retention period and deletion process; if no,
   specify how existing and future backup copies will be removed.

Until those decisions and the separate activation approval are recorded, keep
both memory flags off. Do not copy the key into this repository or into the
backup manifest.

## Separate approval required for semantic memory

The local branch contains an optional semantic-search path for manually saved
notes. It is separately consented and disconnected from Chat and RAG. Before
any private-note processing is approved, decide embedding/version storage and
deletion behavior, retrieval ranking and limits, prompt-injection treatment,
and how user opt-out affects existing vectors.

The existing technical candidate is Qwen3-Embedding-0.6B at pinned revision
`97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`, producing 1024-dimensional
vectors through the CPU worker `qwen3-embedding-0.6b-97b0c614-cpu`. MPS is
disqualified. The publisher license/provenance conflict remains unresolved
for commercial use and redistribution.

**Owner decisions, 2026-11-14 and 2026-11-15:** local CPU evaluation using the
exact pinned Qwen3-Embedding-0.6B identity is approved for synthetic material
only. Processing private user notes or searches is not approved, even with
per-account consent. The completed pilot used only synthetic note-like
material; no account note was processed. This does not enable semantic search,
chat retrieval, or ordinary-user RAG. The live product database has no
consented memory accounts.

The next review must cover vector confidentiality, owner scoping,
retention/deletion, consent withdrawal, retrieval bounds, and prompt-injection
handling before an implementation is connected to chat. Broader commercial
rights and redistribution remain unresolved. Ordinary-user RAG must not read
private memories.

## Implementation update — 2026-11-15

An optional semantic-search implementation has since been added in the local
product branch. It uses the separate pinned CPU worker, recent-password
reauthentication, per-account semantic consent, encrypted owner-scoped vectors,
and deletion on semantic opt-out. It remains disconnected from chat and RAG.
Migration `0012_private_memory_semantic` has since been applied to the local
product database after a verified owner-only backup and explicit guarded
approval. The API semantic flag and base-memory privacy gate remain off. No
private user note has been embedded. The owner approved only synthetic local
CPU evaluation, not application of the model to private notes.

Before activation, still resolve the owner decisions above. The current model
authorization is synthetic evaluation only; processing private notes and
searches is not approved. See
[`TASK_007_LOCAL_SEMANTIC_MEMORY.md`](TASK_007_LOCAL_SEMANTIC_MEMORY.md) for
the current implementation boundary and test evidence.
