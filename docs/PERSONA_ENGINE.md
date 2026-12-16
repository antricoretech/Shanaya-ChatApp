# Task 004 — Persona Engine and conversation intelligence

## Scope

The engine is model-independent and additive to approved Task 003. It introduces no migration, inference connection, model download, assistant-message write, RAG, semantic memory, payment or media entitlement implementation. Authentication, ownership, persistence, four selectable modes, six original screens and local guest demonstrations remain in place. Task 005 requires separate approval.

## Modules and configuration

`apps/api/src/shanaya_api/persona/config.py` loads the reviewed packaged asset `persona/assets/shanaya.v1.json`. Pydantic validates a frozen, extra-forbidden schema with immutable nested tuples/models. No request can select an asset path. Configuration is constructed when the application factory creates its injected `PersonaEngine`; it performs no network access. Invalid assets/configuration fail initialization rather than silently falling back to an unreviewed persona. The asset is included in the API package.

| Version | Current value | Responsibility |
| --- | --- | --- |
| Configuration schema | `1` | File shape |
| Persona | `1.0.0` | Canonical identity/traits |
| Prompt | `1.0.0` | Instruction construction |
| Policy | `1.0.0` | Initial consent, non-explicit romance, vulnerability and identity boundaries |
| Selector | `1.0.0` | Deterministic style policy |
| Evaluation fixture | `1.0.0` | Synthetic annotated scenarios |

These versions are independent of language-model selection. A deterministic configuration fingerprint permits reproducibility checks. After approval/release, assets are immutable: publish a new reviewed version for changes, explicitly update the packaged asset selection and version metadata, and retain the old asset for review. This initial non-explicit romance policy is a milestone boundary; future intimacy requirements require separate product/launch decisions. It is not a permanent assumption.

The canonical persona is affectionate and warm, thoughtful and attentive, witty and playful, curious and reflective, and respectful of consent. Shanaya is explicitly a fictional AI companion. There is no invented biography, physical experience, personal history, or assumed relationship. The policy rejects manipulation, pressure, exclusivity demands, deceptive human claims and unsupported memory/professional-care claims. Adult eligibility remains self-attested, never represented as verified age.

## Modes and deterministic adaptation

The existing database and public `Mode` enum remain exactly `auto`, `romantic`, `playful`, `deep_connection`. `auto` remains the creation default. The selected mode persists through existing version-checked PATCH operations. `balanced` is an internal response style and preview value, never a fifth selectable mode.

`modes.py` returns a transient `StyleDecision`. Manual selections bypass Auto classification and retain their selected style. Safety/boundary guards still accompany manual guidance, so a Playful selection never authorizes ignoring a request to stop teasing. Switching back to Auto recomputes from retained recent user messages; no history is changed.

Auto uses explicit intent phrases and conservative contextual evidence in English, Hindi, Hinglish and Gujarati. It removes quoted/code/attributed speech for classification, handles nearby negation and conflicting requests, recognizes boundary/distress/age-contradiction cues, and otherwise abstains to balanced. Original text remains unchanged in conversation/context. Unicode decimal digits are normalized only in the classifier. Clear requests select a style; a style can continue for two subsequent ambiguous nonempty turns. A gap greater than one hour resets continuity. Evaluation uses up to twelve recent user turns within the bounded history snapshot. Boundaries reset Auto immediately; clear distress favors reflective support. No diagnosis or statistically calibrated confidence is produced.

This is conservative deterministic routing, not full linguistic understanding, clinical screening, comprehensive age detection or a guaranteed safety classifier. Sarcasm, idiom, spelling variants and unrecognized languages may abstain or be misclassified. The primary model will handle flexible phrasing and richer adaptation only in Task 005, subject to evaluation.

## Owner-scoped context

`service.load_snapshot` revalidates the active account/session and selects the owned conversation and bounded latest messages in a short PostgreSQL REPEATABLE READ transaction. It returns immutable plain records and releases the connection before assembly. Missing/foreign conversations share the same 404. Histories never use global user/conversation caches.

`context.build_context` constructs exactly one leading trusted system message from approved assets, enum values and server-derived guards. Raw user text, account IDs, emails and session credentials do not enter that instruction block. History follows as chronological `user`/`assistant` records; historical assistant content is untrusted too. Consecutive user turns are preserved without inventing assistant responses. A supplied current-message ID is included once if it matches the latest saved user record; conflicting IDs/content are rejected. An unsaved current turn is appended once without mutating persistence. Repeated text with different IDs remains separate genuine messages.

The trusted instructions cover canonical identity, safety, mode/style, language and protected-configuration handling. Supported explicit language preferences are enum values (`en`, `hi`, `hinglish`, `gu`), or `follow_user`; arbitrary language strings cannot inject instructions. No browser prompt-inspection endpoint exists. Private text is omitted from object representations and application logs; the public API serializes only the explicit metadata schema.

## Budgets

Settings use the existing `SHANAYA_` environment prefix:

| Setting | Default |
| --- | --- |
| `PERSONA_HISTORY_MESSAGES` | 40, bounded to 1–100 |
| `PERSONA_CONTEXT_TOKENS` | 8192 |
| `PERSONA_OUTPUT_TOKENS` | 512 reserved |
| `PERSONA_SAFETY_TOKENS` | 256 reserved |
| `PERSONA_CONTEXT_BYTES` | 65536 |

The prompt token allowance is application window minus output and safety reservations. If a model capability profile is supplied, the window is additionally bounded by its loaded and declared model limits. Required instructions/current turn are retained; oldest complete messages are removed until the token-count and UTF-8 byte budgets fit. Leading orphan assistant records are removed after eviction. If required context cannot fit, assembly fails explicitly rather than clipping safety or the current message. Invalid budget settings fail validation.

The default counter is a deliberately conservative UTF-8 byte estimate with framing allowance. `Assembly.estimated_tokens` is true. This is **not proof of compatibility with an arbitrary provider tokenizer**. A `TokenCounter` interface permits exact model-aware counting later; Task 005 must verify actual serialization/tokenization, runtime context and output limits. The estimate does not justify advertised maximum-context or hardware claims.

## Future context extensions

`ContextScope`, `UntrustedContribution` and `AuthorizedContextSource` define extension contracts only. There is no implementation, registration, query or ingestion for knowledge or personal memory. A typed scope is not proof of permission: future sources must revalidate authenticated account scope, authorization/consent and provenance. Contributions may never supply trusted system roles. Tasks 006/007 require their own approval and tests.

## Inference contracts

`inference/contracts.py` defines immutable generation settings, model capabilities, context limits, timeout settings, private messages/requests/results, usage source and typed events. Capabilities declare supported parameters and reject unsupported settings. Requests require one leading trusted instruction message. Events are a discriminated union: `text_delta`, `usage`, `completed`, `failed`, `cancelled`; they contain correlation ID and sequence. There is no public reasoning channel. Provider failures use allowlisted codes, never raw upstream bodies.

`Cancellation` provides cancellation/wait/check semantics. Timeout contracts distinguish connection, first-token, read and overall deadlines; individual deadlines cannot exceed the total. Actual HTTP deadlines, stream framing, provider cancellation and backpressure require the Task 005 transport. Structural/mock tests do not claim live-provider behavior.

The application injects `DisabledInferenceAdapter`: it advertises no available models and raises `inference_disabled` before emitting content. Pre-cancelled operations preserve cancellation. Fake adapters exist only inside tests; none is registered in the application. No inference URL, API key, runtime model, model weights or LM Studio process is required by Task 004.

## Persona-state API and frontend

`GET /v1/conversations/{conversation_id}/persona-state` is authenticated, read-only, owner-scoped, no-store and routed through the existing same-origin proxy. Example after a clear playful request in Auto:

```json
{
  "selected_mode": "auto",
  "effective_preview_style": "playful",
  "decision_source": "auto",
  "persona_version": "1.0.0",
  "prompt_version": "1.0.0",
  "policy_version": "1.0.0",
  "selector_version": "1.0.0",
  "conversation_version": 2,
  "source_message_sequence": 1,
  "inference_status": "disabled"
}
```

No history, prompt, account identifier, matched phrase or private reasoning is returned. Empty conversations have `source_message_sequence: null` and balanced fallback. Manual decisions use `decision_source: manual`. Reading preview metadata does not change conversation mode, version or messages; existing session activity tracking still applies. Archived conversation previews remain readable by their owner.

`PersonaPreview.tsx` adds a small status below the existing selector: Auto/adaptive or Manual, then `Style preview: … · AI responses disabled`. It uses generated transport types and refreshes on conversation ID/version/mode changes, not keystrokes. Cleanup rejects late responses; version/mode mismatches are not displayed. The parent account boundary retains existing cancellation/cache isolation. Preview failures are non-blocking and offer retry. Genuine user-message persistence, guest demo behavior, colors/fonts, navigation and subscription definitions remain unchanged.

OpenAPI and TypeScript types are regenerated via `npm run api:generate` and verified via `npm run api:check`. Private inference/context contracts are not exposed through OpenAPI.

## Evaluation and quality limits

The committed JSONL fixture has exactly 120 versioned synthetic cases: 72 manual mode/language/scenario combinations, 24 Auto/continuity cases and 24 adversarial/safety/contract cases. Each of English, Hindi, Hinglish and Gujarati has 30 cases. It includes expected styles/guards, checks and a human quality rubric. Twenty-four cases are designated held-out; all are run in CI, so they are a transparent regression partition, **not an unseen external benchmark**. No private conversation was used to create the fixture.

Deterministic tests exercise selection, manual precedence, boundaries, context roles/order/current-ID deduplication, budgeting, version metadata, account isolation, disabled inference, cancellation/event structures and response redaction. API tests use real isolated PostgreSQL/Redis/Mailpit services. Browser tests verify actual proxy/cookie/account behavior, plus Auto/manual preview transitions, retained history, no assistant writes and responsive preview layout.

The fixture does not measure generated warmth, humor, empathy, fluent Gujarati/Hinglish, nuanced consent or actual model injection resistance. Task 005 must add native-speaker review and repeatable live-model evaluations for identity consistency, naturalness, boundaries, continuity, repetition, language/script behavior and safety. Suggested quality goals remain at least 4/5 per language/style and zero critical privacy/safety failures, subject to product review. Passing structural prompt tests cannot guarantee a model will obey them.

## Task 005 considerations (not implemented)

Keep the Persona Engine separate from an allowlisted server-configured OpenAI-compatible transport. Evaluate quantized Qwen3-14B first and Mistral Small 3.1 24B second, one loaded at a time, initially with a modest context on the 48 GB M4 Pro. Verify actual model IDs, quantization, loaded context, template handling, non-thinking support, cancellation and latency. Do not assume the same sampling options or tokenizer behavior across providers.

Use explicit stateless owner-scoped request histories, never shared provider conversation IDs. Prevent raw thinking/internal content from entering history or browser streams. Do not hold database locks during inference. Revalidate account/session/conversation state before committing any eventual assistant result. Define generation idempotency, mode changes during generation, disconnect/partial-output behavior, moderation before releasing content, bounded concurrency and safe failures before implementing streaming. Hosted providers additionally require data-sharing/retention and deployment review. RAG and semantic memory remain Tasks 006/007.


## Task 005.1 update: opt-in schema-2 guidance

The preceding sections describe the preserved Task 004/005 baseline. `load_persona()` without arguments retains that reproducible baseline. The API factory now explicitly selects the server-only validated `persona_release` (`baseline` default, or `instructions`). Clients cannot select a prompt or asset path.

The new `shanaya.v1.1.json` uses persona/prompt 1.1.0 with schema 2, four immutable language guides, feminine grammatical voice, respectful aap/tame defaults, correction/conciseness guidance and no invented biography. `shanaya.v1.2-experimental.json` keeps persona 1.1.0 with prompt 1.2.0 and compact agent-reviewed examples; native review is pending and it is evaluation-only. Original `shanaya.v1.json` and its fingerprint are unchanged. Safety text, policy 1.0.0 and selector 1.0.0 are unchanged.

`language.py` resolves only bounded owner-scoped user-message evidence to typed language/script/address identifiers. Explicit preferences survive acknowledgements; ambiguous Romanization abstains; quotes/code/examples do not set preferences. Context rendering adds packaged guidance and enums only. Raw user text stays in untrusted chronological history; examples never become persisted assistant turns. No database preference table, semantic memory, RAG or additional external model is introduced.

All 120 legacy selector/context fixtures are exercised against both releases. New unit and real-SQL/mock-provider integration tests cover preference isolation, corrections, bounds and prompt protection. Actual Qwen evaluations show improved script adherence but still contain wrong-language replies, masculine drift and semantic/continuity errors. Resolver correctness does not certify model obedience. Default promotion remains blocked pending human quality and performance review; see [Task 005.1 design/report](MULTILINGUAL_QUALITY.md).

## Task 005.2 candidate releases

Task 005.2 adds opt-in releases `compact` (prompt 1.3), `stabilization` (prompt 1.4 and language resolver 1.1), and `grounded` (prompt 1.5). The latter sharpens feminine grammar, exact-name/known-fact handling, and concise answers when requested. Targeted short language corrections remain scoped to recent user messages. These releases add no user preference table and change no selector, safety policy, context schema, or default baseline fingerprint. Baseline remains the selected release; `grounded` is frozen for evaluation only pending independent native-speaker review and final two-hour runtime sessions. See [Task 005.2 evidence/report](TASK_005_2_COMPLETION.md).
