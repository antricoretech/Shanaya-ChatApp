# Task 006 — Embedding Configuration

## Candidate state

Qwen3-Embedding-0.6B is authorized only for internal local technical
evaluation. The pinned model and locked runtime have been downloaded to a
model cache outside Git and artifact checksums were verified. This does not
grant commercial use, redistribution, external corpus ingestion, or
ordinary-user RAG deployment. The observed Hugging Face repository is
[`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B);
the inspected current file view is mutable `main`, so it is not a safe
production pin. A refs-only query resolved the official repository `main` HEAD
to [`97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/tree/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3);
the pinned tree was used for authorized internal evaluation. Checksums and
the artifact inventory are recorded in
[Task 006.2 evidence](TASK_006_2_EVIDENCE.md).

The model page reports 0.6B parameters, 32K context, over 100 supported
languages, and 1024 maximum dimensions. It does not establish retrieval quality
for English, Hindi, Hinglish, Gujarati, Romanized forms, or local culture. The
visible safetensors artifact is 1.19 GB and its published SHA-256 is
`0437e45c94563b09e13cb7a64478fc406947a93cb34a7e05870fc8dcd48e23fd`. This is
upstream metadata. The local weight hash was verified against the pinned
manifest during the internal evaluation.

## License status and approval gate

At pinned revision, the [Hub model card metadata](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/blob/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3/README.md)
labels the model `apache-2.0`; the [official Qwen announcement](https://qwenlm.github.io/blog/qwen3-embedding/)
states the series was open-sourced under Apache 2.0. The same model card calls
it a “proprietary model of the Qwen family,” and the [pinned repository tree](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/tree/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3)
does not contain a standalone `LICENSE` file. This is recorded as conflicting
publisher wording plus Hub metadata, not as legal certification. The
[artifact page](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/blob/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3/model.safetensors)
lists `model.safetensors` at about 1.19 GB and upstream SHA-256
`0437e45c94563b09e13cb7a64478fc406947a93cb34a7e05870fc8dcd48e23fd`.

**Rights status remains unresolved for commercial use and redistribution.**
Internal evaluation does not resolve the publisher wording conflict or grant
additional rights. Keep this model restricted to the pinned local technical
evaluation; do not redistribute it or connect it to ordinary user traffic.

MPS was measured against frozen CPU vectors, but its minimum per-vector cosine
of 0.9995788865 fell below the preregistered 0.9999 threshold. MPS is
disqualified for this model/runtime identity. CPU is the only qualified
correctness device so far. CPU batch size 1 remains the qualification default;
the Task 006.3 length-stratified comparison found batch 4 slower for the same
four examples. See [Task 006.3 evidence](TASK_006_3_EVIDENCE.md). The embedding
process remains separate from LM Studio and no chat model/profile setting was
changed.

## Fixed initial conventions

The schema initially fixes dimensions at 1024. Query/document behavior follows
the official model recipe: use the same pinned tokenizer/revision, last-token
pooling, L2-normalize both query and document vectors, and use one fixed English
retrieval task instruction for queries while leaving documents unprompted.
Encoding uses deterministic evaluation mode, bounded batches, explicit
truncation, UTF-8 input, and a pinned Transformers/Sentence Transformers
environment. Persist a fingerprint covering model revision, tokenizer files,
task instruction, pooling, normalization, dtype, software version, and
preprocessing/chunking version. A changed fingerprint is a new immutable model
version; it requires fresh embeddings and evaluation before activation.

Use a small provider interface accepting batches of text and returning
normalized 1024-value vectors. The local adapter may use MPS with CPU fallback
only after measurement. A future hosted adapter may implement the same
interface, but its endpoint must be server-configured and allowlisted. The
browser never selects an endpoint or credential. Mock providers are test-only
and cannot publish content.

## Implemented worker boundary

FastAPI uses a loopback-only HTTP client; it never imports a model loader or
holds embedding weights. A separately managed `embedding-worker` command
claims queued jobs, verifies `/health` version, canonical full identity,
fingerprint and 1024-dimensional geometry, then sends bounded query/document
requests. Document batches remain capped at four, with batch size 1 the
qualification default. A mode-0700 host-local lock directory outside the
checkout holds a process-lifetime singleton lock before model loading and a
separate `flock` through each physical model operation. Uvicorn runs one
process. A bounded local queue rejects excess work; memory pressure below the
configured floor rejects new inference. Health telemetry reports active
operations, queue depth, failures/timeouts, process RSS, free-memory percentage,
and supervisor restart count. The monitor script records swap growth and stops
on configured pressure thresholds.

The loopback service watches request disconnects and operation timeouts. Since
the synchronous PyTorch call cannot be safely interrupted in a thread, the
service fails its entire process while inference is still active; the parent
supervisor waits for exit, then restarts it within a bounded restart budget.
Kernel lock release occurs only after process termination. Thus an expired API
job may have repeated computation after recovery, but a replacement process
cannot execute concurrently, and database lease/fingerprint fencing plus the
unique vector key guard committed results. This is a single-host local design,
not a distributed coordinator. The pinned runtime remains internal-evaluation
only and ordinary-user RAG remains disabled.

## Historical controlled download procedure

The following commands record the procedure used for the separately
authorized internal evaluation. They are not approval for a new revision,
deployment, or redistribution:

```bash
export SHANAYA_MODEL_DIR="/path/on/local/secure-storage/qwen3-embedding-0.6b-97b0c614"
hf download Qwen/Qwen3-Embedding-0.6B \
  --revision 97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3 \
  --local-dir "$SHANAYA_MODEL_DIR"
shasum -a 256 "$SHANAYA_MODEL_DIR/model.safetensors"
```

The local manifest, file list, hashes, source revision, and runtime lock are
recorded in Task 006.2 evidence. Keep the artifact out of Git. CPU repeatability
and memory were observed in the local runs; MPS correctness failed,
multilingual retrieval remains underpowered, and grounded-answer/human quality
review remains pending. No ordinary-user RAG flag is enabled.
