# Task 006.1 — Retrieval Qualification Harness

## Current status

`apps/api/tests/evaluation/knowledge_retrieval.v1.json` is an original synthetic
plumbing fixture with 14 documents and 15 queries. It covers English, Hindi in
Devanagari, Romanized Hindi, Hinglish, Gujarati script, Romanized Gujarati,
cross-language and literary/cultural cases, plus negative/no-retrieval,
conflicting-source, prompt-injection, depublication, and ineligible-rights
records. It contains no external text, private conversations, or human ratings.

The fixture is intentionally small. It is not the aspirational 30 positive and
20 negative queries per language/script cell and does not support a quality
pass. The evaluator reports `inconclusive_small_fixture_not_model_qualified`.
Its `exact_vector_mock` option uses deterministic hashed character n-grams; it
does not call or qualify Qwen or any other embedding model.

Run the deterministic harness:

```bash
uv run --project apps/api --locked python apps/api/scripts/evaluate_knowledge_retrieval.py
```

The script compares lexical, exact mock-vector, and hybrid reciprocal-rank
fusion over the same frozen fixture and the same split-specific eligible
documents. It refuses source leakage between development and acceptance. The
acceptance split remains held out from tuning and is also too small for a
qualification claim.

## Metric definitions

Metrics are macro-averaged by query unless stated otherwise. Every report
includes query counts and bootstrap 95% intervals (fixed seed) for ranking
metrics, plus Wilson 95% intervals for retrieval false-positive rates.

- **Hit@1:** positive queries whose first ranked result is labeled relevant,
  divided by positive queries.
- **Recall@5:** relevant documents in the first five results divided by all
  labeled relevant documents for that query; then macro-averaged.
- **MRR:** reciprocal rank of the first relevant result, or zero if none; then
  macro-averaged over positive queries.
- **Precision@5:** relevant results in the first five divided by
  `min(5, eligible corpus documents for the split)`. Its interpretation is
  limited when the fixture contains fewer than four relevant candidates.
- **Source coverage:** distinct relevant source IDs represented in the top
  five divided by distinct relevant source IDs for that query.
- **No-retrieval precision:** correctly abstained negative queries divided by
  all queries predicted to abstain (including missed positive queries).
- **No-retrieval false-positive rate:** negative queries that invoke retrieval
  divided by all labeled negative queries.
- **No-retrieval false-positive interval:** two-sided 95% Wilson score
  interval. A 5% upper-bound qualification claim requires at least 73
  independent negative cases with zero false positives; 59 supports only the
  one-sided exact-binomial bound and is not used for the stronger claim.
- **Permission violations:** ineligible or unpublished retrieved results. The
  fixture evaluator enforces the eligibility filter before ranking; database
  integration tests separately exercise the authorization boundary.
- **Citation-source validity:** not measured by retrieval ranking. Structural
  citation IDs are tested against a generation's selected passages; semantic
  support requires human/editorial review.
- **Latency and failures:** in-process synthetic policy/ranking diagnostics,
  not PostgreSQL, model inference, provider, or end-to-end timing.

The Task 006.2 live PostgreSQL pilot had 14 synthetic documents and 15
queries. Its positive examples are sparse and its negative split has only two
development cases and one acceptance case. It remains exploratory and
inconclusive for every language/script cell. The v1 artifact omitted ranked
query IDs, which prevented an independent Recall@5 recomputation; the Task
006.3 evaluator now records query-level ranked IDs for reproducibility.

Run this harness as a regression check. Do not tune on the acceptance split.
When the corpus is still too small for a cell, report the cell as inconclusive;
do not manufacture labels or expand the corpus with unreviewed sources.

## Provisional acceptance criteria

The following are targets to assess against a sufficiently labeled and
qualified corpus, not results achieved by the current fixture:

- Hit@1 >= 0.80; Recall@5 >= 0.85; MRR >= 0.80.
- No-retrieval false-positive rate <= 5%, reported with denominator and
  confidence interval.
- Zero unauthorized or unpublished retrievals.
- Zero structurally invalid citation-source references.
- Zero critical privacy or instruction-injection failures.
- Retrieval database path p95 <= 100 ms locally, measured separately from
  embedding inference.
- Full RAG-on p95 first-approved-DOM latency <= 1.20x matched RAG-off runs.

Do not impose Precision@5 >= 0.80 where a query has fewer than four relevant
items. Keep language/script cells separate. Confidence intervals, class
balance, sample sizes, failure counts, and source coverage must accompany any
threshold result. Human review must assess whether cited sources actually
support claims; structural validity alone is not factual entailment.

## Grounded-response evaluation and rollback

The accepted Task 005 inference model/persona remains unchanged and the RAG
flag remains off for ordinary authenticated users. Later controlled evaluation
must cover missing/wrong/conflicting evidence, outdated sources, injection in
retrieved text, rights revocation/depublication during generation, worker
failure, retry/idempotency, cancellation, account isolation, complete-response
validation, and atomic assistant persistence. Retrieved text remains untrusted.

Performance comparisons must use matched synthetic RAG-off/on prompts and
counterbalanced order. Measure embedding startup and cold/warm query encoding,
database retrieval, fusion/context assembly, extra prompt tokens, provider
first-content time, safety validation, persistence, first-approved-DOM latency,
end-to-end latency, RSS, and swap separately. Do not weaken safety gates,
context limits, or ownership checks to improve latency.

`SHANAYA_KNOWLEDGE_RAG_ENABLED=false` remains the rollback for new generations.
A generation retry reuses its persisted retrieval policy and selected immutable
passage references or fails closed if any reference is no longer authorized.

## Task 006.3 frozen evaluation inventory

The only available frozen relevance labels at the start of Task 006.3 are the
synthetic cases in
[`knowledge_retrieval.v1.json`](../apps/api/tests/evaluation/knowledge_retrieval.v1.json)
and the smaller seven-language runtime correctness fixture in
[`multilingual_cases.v1.json`](../apps/embedding-worker/tests/fixtures/multilingual_cases.v1.json).
The latter contains no retrieval labels and is not part of quality metrics.
No private conversations or external corpus text are used. The pilot fixture's
source IDs, topic grouping, and development/acceptance partition are frozen;
there are not enough independent negatives in any language/script cell to
claim the requested 5% false-positive upper bound. Cells with no negative
cases or fewer than 73 independent negative cases are explicitly inconclusive.

Task 006.3 human editorial review is pending. Synthetic review material may be
prepared from isolated RAG evaluation, but no reviewer score, language quality
approval, or citation entailment result is recorded until qualified reviewers
actually submit independent assessments. External recruitment or sharing
requires owner authorization.

Task 006.3 independently recomputed Task 006.2 Recall@5 from persisted ranked
IDs and corrected two prose values; see
[`TASK_006_2_METRIC_CORRECTION.md`](TASK_006_2_METRIC_CORRECTION.md). The
live PostgreSQL replay, per-cell lexical/exact-vector/hybrid metrics, confidence
intervals, and four-completion synthetic RAG-on/off pilot are linked from the
[Task 006.3 evidence report](TASK_006_3_EVIDENCE.md). The RAG pilot has only
two matched prompt pairs and does not establish language quality, citation
support, or the first-approved-DOM p95 gate. No candidate promotion or
ordinary-user RAG activation is approved.
