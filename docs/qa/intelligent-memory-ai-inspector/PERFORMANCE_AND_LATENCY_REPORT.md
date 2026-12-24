# Performance, Concurrency & Fault-Recovery Report

## 1. Concurrency Benchmark (`1, 5, 10, 20` Concurrent Chats)
Measured in `apps/api/tests/unit/test_qa_detector_export_security_perf.py` comparing `private_memory_enabled=False` vs. `private_memory_enabled=True` **with a transient DB failure injected** (`RuntimeError("transient_db_blip")`):

| Concurrency | Memory OFF (ms) | Memory ON + DB Fault (ms) | Delta (ms) | Chat Failures |
|---|---|---|---|---|
| 1 | `4.02` | `0.54` | `-3.48` | `0 / 1` |
| 5 | `0.60` | `1.24` | `+0.65` | `0 / 5` |
| 10 | `1.14` | `2.23` | `+1.09` | `0 / 10` |
| 20 | `2.42` | `4.42` | `+2.00` | `0 / 20` |

## 2. Live-Model Latency Subset (`qwen/qwen3.8-27b` via Groq)
- **LIVE-EN:** `TTFT=195.4ms | Total=243.1ms`
- **LIVE-HINGLISH:** `TTFT=199.5ms | Total=324.8ms`

## 3. Fault Tolerance & Queue Invariants
- Transient DB failure during memory retrieval degrades gracefully without terminating or blocking chat completion (`0` failures across all `36` concurrent runs).
- Redis queue (`shanaya:queue:automatic_memory`, `MAX_ATTEMPTS = 3`) and `record_response_issues_async` execute asynchronously post-response.
