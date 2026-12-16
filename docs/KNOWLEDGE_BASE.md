# Task 006 — Knowledge Base and Retrieval Architecture

## Status and boundaries

Task 006 adds a controlled, global knowledge corpus and optional retrieval for
authenticated generation. It does not add user memory, a private admin UI,
authentication behavior, payments, media entitlements, or a model/persona
release. The accepted Task 005 baseline remains unchanged. RAG is disabled by
default for normal authenticated conversations and is available only to
controlled evaluation until separately accepted.

The API uses PostgreSQL 17 with pgvector and PostgreSQL full-text search. The
database remains authoritative for source rights, document revisions,
publication state, chunks, jobs, review events, and embeddings. Retrieval uses
exact cosine similarity plus lexical ranking, merges eligible candidate sets
with Reciprocal Rank Fusion (RRF), and applies thresholds and bounded result
limits. Every eligibility predicate is applied independently inside both
candidate queries before fusion; final records are revalidated before context
assembly. No external vector database, reranker, approximate index, or hosted
embedding endpoint is part of the initial rollout.

## Taxonomy and content classification

Category and content type are independent fields. The controlled category
values are:

1. `romance_communication` — romance, affection, communication.
2. `playful_banter` — playful banter, humour, conversation starters.
3. `deep_connection` — deep connection and emotional intelligence.
4. `literature_cultural_history` — classical literature, poetry, romantic
   cultural history.
5. `creative_fiction` — creative storytelling and fictional scenarios.
6. `everyday_interests` — everyday knowledge, hobbies, cultural interests.
7. `consent_relationship_education` — consent, boundaries, healthy relationship
   education.
8. `multilingual_cultural_references` — multilingual conversational and
   cultural references.

Content types are `factual_reference`, `editorial_style_example`, and
`fictional_material`. Historical works may support literary discussion only;
they are not modern medical, mental-health, or consent authorities. Style and
fiction records are never presented as factual evidence.

## Schema

Alembic revision `0004_knowledge_base` is additive and depends on
`0003_generations`. It creates:

- `knowledge_sources`: title, author/publisher, provenance, edition/translator,
  license evidence, commercial reuse and embedding/retrieval permissions,
  translation-rights disposition/evidence, language, rights-review state, and
  timestamps.
- `knowledge_documents`: stable source-linked identity, controlled category,
  content type, language, current active revision, and lifecycle state.
- `knowledge_document_revisions`: immutable text, checksum, revision number,
  extraction/chunking versions, and timestamps.
- `knowledge_chunks`: immutable revision-linked text, ordinal, text checksum,
  and generated PostgreSQL `tsvector` using the `simple` configuration.
- `embedding_model_versions`: immutable provider/model/revision/artifact and
  preprocessing fingerprints, dimension, normalization, and status.
- `knowledge_chunk_embeddings`: one 1024-dimensional pgvector value per chunk
  and model version. Model changes create a new version; they do not overwrite
  old vectors.
- `knowledge_ingestion_jobs`: idempotency key, stage/status, bounded retry count,
  safe error code, and timestamps.
- `knowledge_review_events`: append-only rights, editorial, publication,
  depublication, and removal events.

Checks, foreign keys, unique revision/checksum constraints, lifecycle
transitions, and permission flags prevent publication without recorded rights
and editorial approval. Translation rights must be explicitly approved with
evidence or marked not applicable. Database triggers prevent edits/deletion of
review events while allowing FK nullification when content is removed. Public
queries join through a published document and its current published revision.
User and conversation tables are not referenced by the global knowledge schema.

Task 006.1 adds Alembic revisions `0005_knowledge_governance`,
`0006_embedding_jobs`, and `0007_retrieval_snapshots`. Rights are four separate
append-only decisions, while older aggregate approval cannot grant a new
permission. Embedding identities include vector-semantic settings and enforce
one active version. A separate worker claims jobs with expiring leases and
fencing tokens; inference happens outside database transactions and results
are saved only after worker identity and current source rights are checked.
Pre-006.1 active embedding rows remain for audit but are marked `test_only`;
their prior status is preserved for migration rollback.

The database image is built from the exact existing PostgreSQL 17.11 image
digest with pgvector v0.8.7 source commit
`f37c13f68b57d2c3472b2214fbcff699d6d34876`. The explicit Alembic migration
uses bootstrap credentials only to enable the extension and create dedicated
no-login owner/login operator roles. Existing migrations continue to run as the
application role; knowledge tables belong to the no-login knowledge owner. The
application role can read only the security-barrier published-chunks view.
Operator scripts authenticate as the restricted knowledge-operator role and
switch to the knowledge-owner role for approved operations. The normal API
runtime remains the existing non-superuser role. Migrations remain explicit,
never an API startup action.

## Retrieval and generation seam

`GenerationRunner` owns the existing sequence: owner-authorized snapshot,
Persona Engine assembly, token-budget validation, provider inference,
complete-response safety validation, durable commit, and delivery. Knowledge
retrieval belongs after the authorized snapshot is loaded and before final
prompt counting/inference. It must not bypass idempotency, cancellation,
revalidation, atomic persistence, or the full-response gate.

The server-only feature flag `SHANAYA_KNOWLEDGE_RAG_ENABLED` defaults to false.
When enabled for a controlled test, a deterministic relevance policy avoids
ordinary greetings, affection, and banter. Explicit factual, educational,
literary, and cultural requests can trigger retrieval; retrieval still requires
at least one candidate to pass a calibrated confidence threshold. A missing,
low-confidence, stale, or contradictory result falls back to the existing
retrieval-disabled response path or calls for uncertainty. No browser option
can set the flag, source IDs, provider URLs, or upstream destinations.

Retrieved passages are attached as a bounded, delimited untrusted reference
block. The canonical persona and safety instructions are unchanged. Whole lower
ranked chunks are omitted if necessary to satisfy the existing context budget;
the current user message and safety reserves are never trimmed to make room.
When an answer materially relies on a passage, it cites a bracketed identifier
such as `[K1]`, mapped to a passage selected for that generation. Citation IDs
outside that selection are rejected. This verifies source-reference structure,
not whether the cited passage supports the claim.

Before inference, each generation stores a privacy-minimal retrieval snapshot:
policy version, embedding version/fingerprint, and selected chunk/revision/
source IDs with immutable content checksums. It stores no raw query or passage
body. A retry reuses that snapshot rather than rerunning retrieval. Before an
assistant response is committed, the same references are checked against the
current published, active-version, granular-rights view. If publication or
rights changed during generation, completion fails closed. An empty snapshot
is also recorded when retrieval is disabled or selects no passage.

## Publication lifecycle and removal

Only operator-controlled scripts and backend services can register, ingest,
review, publish, de-publish, or remove material. Rights review and editorial
approval are separate recorded events. External text is not fetched by these
tools. The operator supplies an approved local source file and rights record.

An update creates an immutable revision and leaves the prior approved revision
active until the replacement passes review and publication. Depublication
immediately removes the document from both candidate queries. Deletion removes
the body, chunks, and embeddings in a transaction after any required backup or
retention check; the minimal review/removal audit record is retained. Re-embed
work is versioned and activated only after evaluation. A failed job is
retryable from its last validated stage with the same idempotency key.

## Initial corpus

No external text has been ingested or marked as approved. The implementation
uses synthetic fixtures only. The source register identifies proposed source
types and records that titles, URLs, editions, licenses, commercial rights,
embedding rights, and editorial decisions remain unverified. The target of
roughly 24–40 documents is a planning range, not a requirement to fill the
corpus. Publish only material that is actually available and approved.

See [source governance](KNOWLEDGE_SOURCES.md),
[embedding configuration](KNOWLEDGE_EMBEDDINGS.md),
[operator workflow and database rollback](KNOWLEDGE_OPERATIONS.md), and
[retrieval evaluation](KNOWLEDGE_EVALUATION.md).
