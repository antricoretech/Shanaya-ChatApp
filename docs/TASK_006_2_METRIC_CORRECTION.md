# Task 006.2 Retrieval Metric Correction

**Correction version:** 1.0

**Status:** corrected documentation; original Task 006.2 artifacts retained

**Qualification:** the pilot remains inconclusive and does not qualify RAG.

## Finding

The recorded `live-pg-retrieval-cpu.v1.json` aggregate is internally consistent
with a fresh CPU embedding and PostgreSQL replay on the same frozen synthetic
fixture. The mismatch was in the narrative in `TASK_006_2_EVIDENCE.md`, which
reported values that were not in the structured artifact. The original JSON did
not persist per-query ranked IDs; Task 006.3 added those outputs to its v2
replay and an independent recomputation script verifies the aggregates from
ranked IDs and frozen relevance labels.

| Dataset partition | Ranking method | Original prose value | Recomputed Recall@5 | Authoritative value |
| --- | --- | ---: | ---: | ---: |
| `development/literary_culture` | exact vector | 0.5 | 0.0 | 0.0 |
| `development/literary_culture` | hybrid RRF | 0.5 | 0.0 | 0.0 |
| `development/cross_language` | exact vector | implied 1.0 | 1/3 (0.3333) | 1/3 (0.3333) |
| `development/cross_language` | hybrid RRF | implied 1.0 | 1/3 (0.3333) | 1/3 (0.3333) |

The fixture has one query in each positive cell. The development
cross-language query labels three relevant document IDs; the exact-vector and
hybrid top-five lists each contain only `dev-en-consent`, so Recall@5 is 1/3.
The development literary/culture query labels two relevant IDs, neither of
which appears in those top-five lists, so Recall@5 is 0. The method, source
partition, and relevance labels are unchanged. The discrepancy is a prose
transcription/reporting error.

## Reproduction

```bash
uv run --project apps/api --locked python apps/api/scripts/qualify_pg_retrieval.py \
  --env-file /path/to/isolated-test.env \
  --worker-url http://127.0.0.1:19101 \
  --output docs/evaluation/task0063/live-pg-retrieval-cpu.v2.json

uv run --project apps/api --locked python apps/api/scripts/recompute_retrieval_metrics.py \
  --report docs/evaluation/task0063/live-pg-retrieval-cpu.v2.json \
  --original-v1 docs/evaluation/task0062/live-pg-retrieval-cpu.v1.json \
  --output docs/evaluation/task0063/recomputed-retrieval-metrics.v1.json
```

The v2 replay includes query-level ranked IDs and frozen relevant IDs; the
recomputation asserts every positive/negative denominator and stored ranking
aggregate. The source v1 JSON and original source fixture remain unchanged.

## Confidence note

The acceptance negative cell has 0 false positives in 1 negative case; its
two-sided 95% Wilson interval is approximately `[0.000, 0.793]`. The development
negative cell has 1 false positive in 2 cases; its interval is approximately
`[0.095, 0.905]`. These intervals are too broad for a 5% claim. No language or
ranking cell in this pilot is qualified.
