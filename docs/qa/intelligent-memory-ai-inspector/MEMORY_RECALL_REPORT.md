# Memory Recall Report (Post-Remediation)

## 1. Long-Conversation Budget Retention (`BUG-002` Fixed)
- **Root Cause:** `add_memory_context` (`private_memory/context.py`) and `generations/runner.py` evicted `selected_memories` before trimming older conversation history turns when approaching the model context budget (`8192` tokens).
- **Remediation:** Updated `add_memory_context` to trim oldest history turns (`history.pop(0)`) first while keeping the system/persona prompt, consented memories (bounded by `max_memory_bytes=2048`), and the current user message; updated `runner.py` to trim `snapshot.messages` down to the 4 most recent messages before evicting `selected_memories`.
- **Verification Results:**
  - `test_bug002_memory_retention_at_20_30_50_100_turns` (**20, 30, 50, 100 turns** under `8192` token budget): **4/4 passed** (`private_memory_count >= 1`, `Mode.ROMANTIC` preserved).
  - Live Groq `qwen/qwen3.8-27b` 30-turn check: `memories_kept=1 | TTFT=202.2ms | Total=221.2ms | Reply=Your favorite drink is iced espresso.`
- **Long-Term Memory Matrix (`MEM-L01`..`MEM-L15`):** All passed (encryption at rest, cross-user isolation, dedup, update, delete, consent revocation).
