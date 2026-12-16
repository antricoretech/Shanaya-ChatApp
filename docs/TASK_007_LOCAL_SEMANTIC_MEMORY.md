# Local semantic memory checkpoint

## Scope and current state

This checkpoint adds an optional semantic-search path for manually entered
private notes. It is separate from ordinary-user RAG and from Chat: no memory
is supplied to prompts, and no automatic note extraction exists. The service
flags remain off. The local product database is at
`0012_private_memory_semantic` after the owner-approved guarded migration and
verified backup. No account has enabled either private memory or semantic
processing; a current read-only database check found zero notes, embeddings,
and consent rows.

The owner approved local CPU evaluation of the exact pinned
`qwen3-embedding-0.6b-97b0c614-cpu` identity for synthetic material only. This
does not establish broader model rights or authorize processing private user
notes. The owner requested preparation for manual-only activation review; this
is not activation approval. The manual vault, semantic feature, and RAG remain
disabled pending the separate privacy/key/retention decisions.

## Design

- A separate server-side feature flag, exact model revision/device/dimension
  checks, and a separate per-account semantic-processing consent all must be
  active before note text or search queries are sent to the local CPU worker.
- Enabling semantic processing requires recent password confirmation. Existing
  notes are indexed only after that action. Manual note CRUD remains independent
  while semantic processing is off.
- Embedding vectors are encrypted with the private-memory encryption key before
  storage. The schema associates each vector with both its note and owner, and
  deletion/withdrawal cascades are owner-scoped. No vector database or plaintext
  vector index is introduced.
- The candidate search is a bounded scan over at most 100 notes per account;
  ranking is computed locally. The `0.35` minimum cosine score is provisional,
  not a qualified relevance threshold. Similarity is displayed as a score, not
  as a probability.
- Turning semantic processing off deletes embeddings and keeps manually saved
  notes. Turning off private memory deletes its notes and associated embeddings.
- The additive migration adds semantic consent metadata and encrypted vector
  storage only; it creates no speculative business tables.

## Synthetic CPU pilot

Six independent synthetic topics were represented by six note-like documents.
Four query variants per topic produced 24 total queries: English, Hindi in
Devanagari, Hinglish, and Gujarati script. Hit@1 and MRR were 1.00 in each
six-query slice. Median expected-document minus best-negative cosine margins
were 0.330, 0.239, 0.211, and 0.152 respectively. The worker reported the pinned
CPU identity and 1024 dimensions.

This small pilot used synthetic content only. It did not read or embed account
notes, persist vectors, qualify multilingual retrieval, validate cultural
quality, or resolve licensing/provenance concerns.

## Verification

The implementation has integration coverage for separate consent, no model
call before consent, encrypted owner-scoped vectors, opt-out cleanup while
retaining manual notes, re-indexing, note update/delete behavior, and fail-closed
worker outage handling. Migration metadata is checked against the isolated
semantic test database; the populated local product database is now at revision
`0012` after the explicit guarded migration.

The new UI is available only when the server reports the semantic capability.
The existing manual memory and Chat defaults are preserved. Ordinary-user RAG,
AI prompt access to private memory, model/persona defaults, payments, and
external content are unchanged.

## Owner decisions still required

1. Private-note processing with the pinned CPU model is not approved; the
   current approval is synthetic evaluation only. Obtain a separate decision
   before changing this boundary.
2. The manual-memory notice is approved as policy v2. Decide key recovery and
   backup retention before considering manual-only activation. The live local
   API reports policy v2 while manual and semantic availability remain false.
3. Migration `0012` is complete on the local product DB after explicit
   approval and a verified owner-only backup; no repeat migration is needed.
4. Review semantic-search quality and the provisional threshold before any
   private-note processing. Chat/RAG integration would need its own design and
   approval.

No owner-only reviewer keys, credentials, or model weights belong in Git.
