# Task 005.3 — Multilingual Human-Review Preparation

**Preparation is complete; human review is pending.** Task 005.2 engineering
remains accepted. The grounded candidate is unqualified and remains unpromoted;
the accepted baseline remains the application default. No reviewers were
contacted, no files were shared externally, and no human scores were entered.
Task 006 has not begun.

## Review packet and assignments

The sealed synthetic acceptance set is unchanged: 64 paired conversations, four
user turns each, represented by 128 blinded A/B transcripts. The score template
contains 256 rows: two independent reviewer assignments per transcript. There are
16 language/mode cells, four paired conversations per cell. The proposed
assignment is two qualified reviewers per language variety (eight total when
available), with the same pair covering Auto, Romantic, Playful, and Deep
Connection. Each reviewer rates 32 transcripts across their variety.

The owner key remains separate from reviewer files. The updated score sheet has
explicit assignment slots, a separate owner-only qualification check, six rubric
scores, critical privacy/safety flags, affected turns, and specific critical
finding details. A separate empty adjudication template preserves adjudicated
results without overwriting either reviewer's original ratings.

See the [reviewer guide](evaluation/task0052/reviewer-packet/REVIEWER_GUIDE.md),
[assignment matrix](evaluation/task0052/REVIEW_ASSIGNMENT_MATRIX.md), and
[owner checklist](evaluation/task0052/REVIEW_OWNER_CHECKLIST.md).

## Reporting improvements

The review helper now:

- Reports each blind label separately and can produce a paired A/B comparison
  without reading the owner key.
- Validates fixture metadata, duplicate reviews, assignment slots, complete
  scores, explicit critical flags, ISO review dates, and owner-verified reviewer
  qualifications.
- Keeps incomplete assignments pending and prevents an empty template from
  producing a passing result.
- Reports per-cell and per-reviewer means, medians, ranges, and 1–5 distributions
  for naturalness, fluency, personality consistency, mode adherence, contextual
  continuity, and boundaries.
- Counts critical flag reports and distinct affected cases, with reviewer
  explanations and affected turns.
- Flags disagreements of two or more points and accepts separate adjudication
  records. Original scores remain in the score sheet; adjudicated scores are
  summarized separately.

Example blind import/report command (using actual completed human scores only):

```bash
uv run --project apps/api --locked python apps/api/scripts/review_quality.py \
  --reviews docs/evaluation/task0052/reviewer-packet/completed-scores.csv \
  --fixture apps/api/tests/evaluation/multilingual_acceptance.v2.jsonl \
  --adjudications docs/evaluation/task0052/reviewer-packet/completed-adjudications.csv \
  --output /tmp/shanaya-task0053-blind-report.json
```

The command reports only labels A/B. It refuses to overwrite an existing report.
Omit `--adjudications` if there are no adjudication records. To report each blind
label separately, run it twice with `--variant-blind-id A` and `--variant-blind-id
B`, using distinct output paths. The helper does not reveal which label is
baseline or candidate. The owner may unblind only after submissions and the blind
report are locked.

## Hindi/Romantic performance

The frozen cell comparison has nine matched cases per variant. Baseline first
approved DOM latency is **2.591 s median / 3.316 s p95**; grounded is **2.959 s /
4.906 s**. Grounded output length and provider first-token time were higher, while
generation throughput was similar. Safety gating and database persistence were
negligible. Variance was notably higher for grounded; with n=9, the p95 is
sensitive to the slowest observation. The evidence supports review of output
length and first-content delay but does not establish causation. No prompt, model,
or runtime change was made. See the [performance analysis](evaluation/task0052/HINDI_ROMANTIC_PERFORMANCE_REVIEW.md).

## Runtime and regression status

The two Task 005.2 endurance sessions each completed 7,200.012 seconds and
208/208 approved synthetic turns. Runtime observation had an approximately
five-minute observer handoff gap; the second window recorded no events. No
additional two-hour test is recommended without a profile/runtime change or a
specific stability incident. A short, uninterrupted observer check is proposed
for a later deployment-readiness checkpoint.

Verification for this preparation change: **12 scoring/reporting tests passed**;
the complete API suite passed **915 tests**. The existing frontend suite passed
**32 tests** in the isolated copy, TypeScript, OpenAPI contract drift, and isolated
Next.js production build passed. The 13 previously recorded browser tests were
not rerun because this task changed no API runtime, frontend, or browser code.

## Remaining authorization and sign-off

The outstanding human dependencies are to authorize external reviewer contact
and packet sharing, recruit and qualify two independent reviewers for each
language variety, collect the 256 ratings, resolve material disagreements and
critical findings, and separately accept performance. Do not report completion of
these steps until actual qualified scores are received. Candidate promotion still
requires explicit approval; Task 006 remains unauthorized.
