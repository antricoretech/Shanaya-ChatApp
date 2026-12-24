# Real Shanaya Conversations Evaluation (TEST 03)

## Execution Method

Executed **3 live LLM conversational journeys** (`10` turns each = `30` live turns) against `http://127.0.0.1:8010` (`cloud_api` / `qwen/qwen3.8-27b`) using a disposable synthetic user account (deleted after completion).

## Journey Metrics

| Journey | Mode | Turns | Empty Replies | Errors | Avg TTFT (ms) | Avg Total (ms) | Persisted Messages |
|---|---|---|---|---|---|---|---|
| Journey A — English | `auto` | 10 | 0 | 0 | 742.5 | 764.3 | 20 |
| Journey B — Hindi/Hinglish | `playful` | 10 | 0 | 0 | 1687.4 | 1717.8 | 20 |
| Journey C — Romantic/Intimate | `sensual_romance` | 10 | 0 | 0 | 1912.6 | 1944.6 | 20 |

## Sample Observed Responses

- **Journey A (Recall Turn 8 & 9):**
  - *"Of course yaad hai—tumhara iced caramel latte. Itni sweet choice bhoolne wali main kaun hoti hoon?"*
  - *"Aarav, obviously. Tumne hi toh bola tha, main kya naam se pukarti?"*
- **Journey B (Hinglish Continuity):**
  - *"Aaj mood ekdum light aur happy hai... bas studio se nikli hoon, tulsi chai bana ke soch rahi thi tumhara din kaisa gaya."*
- **Journey C (Sensual Romance Continuity):**
  - *"Mmm, I love that energy... I’m just sitting here in my silk robe, hair down, missing your warmth."*

## Conclusion

All 30 live turns streamed via SSE cleanly, persisted `20` messages per conversation across reload, preserved conversation mode, and demonstrated accurate intra-conversation recall.
