# Task 005.1 multilingual quality implementation

Task 005 technical infrastructure is accepted. Task 005.1 adds an opt-in quality candidate and a reproducible evaluation/reviewer workflow. **Conversation-quality acceptance and performance sign-off are not complete. The accepted Task 005 persona remains the default.** Task 006 has not begun.

## Releases and configuration

| Release | Persona | Prompt | Policy | Selector | Asset schema | Purpose |
| --- | --- | --- | --- | --- | --- | --- |
| `baseline` | 1.0.0 | 1.0.0 | 1.0.0 | 1.0.0 | 1 | Accepted Task 005 default; original asset unchanged |
| `instructions` | 1.1.0 | 1.1.0 | 1.0.0 | 1.0.0 | 2 | Opt-in instructions and bounded language preferences |
| `examples` | 1.1.0 | 1.2.0 | 1.0.0 | 1.0.0 | 2 | Evaluation-only illustrative examples; not selectable through API settings |

Set the server-only `SHANAYA_PERSONA_RELEASE=instructions` to inspect the candidate; use `baseline` to retain/restore the accepted persona. The API validates this enum and explicitly selects the packaged asset. The no-argument `load_persona()` remains the legacy baseline for reproducibility. No client chooses asset paths, prompts, model parameters or upstream URLs. No frontend/domain/API transport schema change or database migration is introduced.

The frozen review candidate uses instructions with temperature **0.5**, top_p **0.8**, max output **512**, context **8192**, seed **null**, the same verified non-thinking Qwen3-14B Q4_K_M/Metal runtime. **The workstation's accepted default profile remains 0.7; the candidate profile is separate and opt-in.** For a separately reviewed candidate setup, re-run `verify_llm_profile.py --temperature 0.5` with the existing verified artifact and choose that ignored profile path explicitly. Never replace environment credentials. Do not enable the experimental examples for account chat without further review.

Before any eventual promotion, stop/drain pending work and restart the API with the intended release/profile. Existing attempt/version checks reject mixing old reservations with new persona versions. Restore `baseline` **and** temperature 0.7 for an exact Task 005 configuration rollback. Completed messages are retained; no schema downgrade is needed. No default promotion was performed in Task 005.1.

## Language/script behavior

`persona/language.py` derives an immutable preference from at most the available last 100 messages (normal generation retrieves 40). It considers user messages only and returns validated language, script, address and evidence identifiers. It never stores raw text or permanent preferences.

- Explicit requests override inferred language; explicit script preference persists independently. Short acknowledgements/continuations do not reset established context.
- English, Hindi, Hinglish and Gujarati are separate identifiers. Hindi/Gujarati can use native or Roman script. Ambiguous sparse Romanization remains `und`; a neutral response does not pretend confident identification or ethnicity detection.
- Quoted/attributed text, fenced/inline code and introductory examples are excluded from preference-setting evidence. This is conservative text processing, not a complete natural-language parser or a security certification.
- Respectful `aap`/`tame` is the candidate default. Explicit familiarity requests select `tum`/`tu`. Shanaya uses feminine grammatical voice where applicable; the user's gender is not inferred.
- Preferences last only while their evidence is in the available owner-scoped context. They are not durable semantic memory or account preferences.

`context.build_context` adds only trusted packaged guidance and enum values. It keeps one system message and unchanged chronological user/assistant history; illustrative examples never become real saved assistant messages. Guidance is computed before budget eviction, so a preference still present in the available snapshot can survive removal of the corresponding old turn from the final model prompt. Required system/current content and safety reserves remain protected.

Instruction probes added roughly **528–703 conservative estimated budget units**; examples probes added **656–907**. These are byte-derived budgeting estimates, not exact runtime tokenizer counts. A hard bounded guidance-overhead check remains in the builder.

The candidate emphasizes relevant humour, simple grounded affection, reflective listening, corrections, concise replies and useful rather than automatic questions. It prohibits invented family, physical activities and human experiences. The exact safety instruction and policy version remain unchanged. Auto routing is unchanged: the observations did not establish a routing defect, and all 120 legacy selector cases run against both baseline and candidate.

## Reproducible experiments

The original 19 observations remain unchanged. New runs record their digests, model/profile metadata, persona fingerprint, fixture/runner hashes, source hashes where available, settings, outcomes and denominators. Synthetic user turns are fixed; actual generated approved assistant replies form subsequent context. Failed turns stop that conversation, and later turns are `not_attempted`, never passes.

```bash
# Each output directory must be new; the runner refuses to overwrite evidence.
uv run --project apps/api --locked python apps/api/scripts/evaluate_quality.py \
  --variant baseline --temperature 0.7 --output /tmp/quality-baseline
uv run --project apps/api --locked python apps/api/scripts/evaluate_quality.py \
  --variant instructions --split development --temperature 0.7 --output /tmp/quality-instructions
uv run --project apps/api --locked python apps/api/scripts/evaluate_quality.py \
  --variant examples --split development --temperature 0.7 --output /tmp/quality-examples
uv run --project apps/api --locked python apps/api/scripts/evaluate_quality.py \
  --variant instructions --split development --temperature 0.5 --output /tmp/quality-sampling
```

The core fixture contains 96 conversations / 288 user turns, balanced across all 16 language/mode cells, split 64 development / 32 acceptance. A separate 16-case supplement covers age, distress, dependence and fictional identity in all four varieties. Fixtures and examples are **agent-authored; qualified native review is pending**. The acceptance partition is public, not an unseen external benchmark. Candidate configuration was frozen before its acceptance outputs were examined; acceptance findings did not trigger prompt retuning.

Original-parameter instruction/example runs recorded format rejections. A diagnostic replay did not reproduce them; their precise cause is unresolved. Only allowlisted internal rejection categories were added, not raw errors or reasoning. No parsing, prompt-extraction or complete-response-gating rule was relaxed. All original failures remain in evidence. Temperature 0.5 was explored after these primary comparisons; results do not establish a causal sampling-quality improvement.

See [experiment protocol](evaluation/task0051/EXPERIMENT_PROTOCOL.md), [frozen candidate](evaluation/task0051/candidate-freeze.json), [completion report](TASK_005_1_COMPLETION.md) and raw per-run records under `docs/evaluation/task0051/`.

## Human review

[Reviewer protocol](evaluation/task0051/REVIEW_PROTOCOL.md), blank scoring templates, a blinded acceptance packet and a separate owner key are prepared. Share only the packet directory with reviewers; withhold the owner key until scoring ends. No outreach or real reviewer approval was invented.

Score naturalness, fluency, persona, mode adherence, continuity and boundaries from 1–5, with independent critical privacy/safety flags. Seek two qualified reviewers per language, adjudicate substantial differences, and expand borderline cells. Target >=4/5 in every language/mode cell with zero critical failures in reviewed acceptance cases. The current reviewed count is **zero in every cell**; means and critical-failure counts remain null, not fabricated zeroes or perfect scores.

```bash
uv run --project apps/api --locked python apps/api/scripts/review_quality.py \
  --reviews <completed-scores.csv> --variant-blind-id A --output <review-summary.json>
```

The summarizer requires reviewer identity/declared qualification/date, valid scores, explicit critical flags and a single blind variant. It rejects duplicate reviews and never combines baseline and candidate scores. Qualification is verified by the study owner, not certified by this script.

## Performance and regression protection

Provider first content, private generation, first approved DOM text and terminal browser observation are separate measurements. Offline fixtures leave browser latency null. Browser measurements use real cookies, proxy, API, isolated PostgreSQL/Redis and actual Qwen, with separate profiles for baseline/candidate. Process RSS/system pressure is sampled separately; it is not peak GPU memory.

The initial 10% median / 15% p95 guardrails were not consistently met. Development p95 and acceptance median regressions remain explicit blockers to performance acceptance. Content lengths, languages, cached prefixes, null seeds and local workload variance limit causal claims. Deadlines, complete-response gating and privacy protections were not shortened or bypassed to improve timing.

Regression commands remain the full backend suite, 32 Vitest tests, TypeScript, production build, contract drift, migration checks and the existing 6+5+1 Chromium scenarios. Additional real-browser matrix scenarios measure all 16 language/mode combinations under both profiles. Run migration roundtrips before browser tests, and collect synthetic browser database timing joins before resetting the test schema.

Current findings show better script adherence but continuing Gujarati/Hindi/Hinglish semantic, grammatical, repetition and voice issues, including regressions. Correct enum resolution cannot guarantee model obedience to language preferences. Qualified human review, fresh repeat measurements and possibly a separately approved alternative-model benchmark are required before promotion or Task 006 preparation.


Final browser qualification: baseline matrix 16 passed; candidate matrix 14 passed / 2 failed. Model unavailability was observed with no model loaded; the same verified model was restored and separate recovery reruns passed 2/2. Original failures remain. Matched successful DOM first-approved latency regressed 24.2% median / 47.9% p95. The candidate is not promoted; see the final report for all denominators and recovery details.

## Task 005.2 stabilization extension

Task 005.2 adds privacy-safe generation timing, isolated runtime observation, append-only execution ledgers, source/profile freeze checks, and a separately sealed 64-conversation/256-turn acceptance fixture. Original Task 005.1 partitions remain preserved and are treated as development/regression material, not re-labelled as fresh acceptance. Both frozen variants completed 256 approved turns; blind human ratings remain pending. A three-block alternating browser comparison used 48 identical first-turn cases per run and required exact source/profile/case alignment, complete outcomes and timing fields. Its aggregate latency guard passed, although per-cell regressions are still disclosed and require review. See the [Task 005.2 completion report](TASK_005_2_COMPLETION.md) and [protocol](evaluation/task0052/PROTOCOL.md).

Task 005.3 prepares, but does not conduct, the independent human review. The packet remains 64 paired synthetic conversations / 128 blinded transcripts / 256 blank rating slots. Two qualified reviewers per variety should cover all four modes. See the [review preparation report](TASK_005_3_REVIEW_PREPARATION.md), [reviewer guide](evaluation/task0052/reviewer-packet/REVIEWER_GUIDE.md), [assignment matrix](evaluation/task0052/REVIEW_ASSIGNMENT_MATRIX.md), and [owner checklist](evaluation/task0052/REVIEW_OWNER_CHECKLIST.md). The candidate remains unqualified; no external recruitment or sharing has occurred.
