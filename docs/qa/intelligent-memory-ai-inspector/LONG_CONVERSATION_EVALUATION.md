# Long Conversation Evaluation Report

## 1. Synthetic 12-Scenario × 30-Turn Matrix (`LC-01` .. `LC-12`)
Evaluated 12 scenarios (`360` user turns total) across English, Hinglish, Hindi, Multilingual (Gujarati/Hinglish), and Adult Intimacy modes using `tests/unit/test_qa_long_conversations_and_memory.py` (`19 passed`).

| Metric | Observed Result | Denominator / Method |
|---|---|---|
| Account & conversation identity isolation | `12 / 12` (`100%`) | Deterministic snapshot/owner assertions across all 12 scenarios |
| Explicit factual recall probes (with `16384` context budget) | `12 / 12` (`100%`) | Turn 3 preference/fact recalled at Turn 25 |
| Explicit factual recall probes (with `8192` context budget) | **Degraded** (`BUG-002`) | At Turn 25 (`prompt_tokens=6969`), `add_memory_context` dropped `selected_memories` (`private_memory_count=0`) |
| Topic continuity & mode stability | `12 / 12` (`100%`) | Zero memory-induced mode switching (`Mode` unchanged) |
| Memory-subsystem termination rate | `0 / 360` (`0%`) | Zero chat terminations caused by memory operations |

## 2. Live-Model Evaluation Subset (`qwen/qwen3.8-27b` via Groq)
- **LIVE-EN:** Prompted recall of user preference (`iced espresso`) -> `TTFT=195.4ms`, `Total=243.1ms`, Reply: `"I remember you enjoying iced espresso."`
- **LIVE-HINGLISH:** Prompted recall of user identity & city (`Kabir`, `Pune`) -> `TTFT=199.5ms`, `Total=324.8ms`, Reply: `"Haan, Kabir. Tumhara naam aur Pune ki baat mujhe yaad hai."`

## 3. Findings
- Under `8192`-token context budgets (`BUG-002`), long 25+ turn histories consume the available prompt budget before `add_memory_context` runs, causing `selected_memories` to be dropped rather than trimming older conversation turns first.
