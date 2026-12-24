# Bug Register — Access & Monetization Control Center

| ID | Area | Description | Severity | Status |
|---|---|---|---|---|
| ACCEPT-001 | `credits/service.py` (`finalize_turn_charge`) | Stray duplicate promotional check referencing undefined `is_image_request` caused `NameError` when falling back to `purchased_credits` after exhausting `limited_free` quota. | Critical | **Resolved & Verified** |
| ACCEPT-002 | `api/v1/catalog.py` (`media_asset`) | Missing `db.begin()` caused `check_or_grant_resource_access(..., consume_if_needed=True)` to roll back `MonetizationUsage` and `MonetizationAccessGrant` when serving `variant=full`. | Critical | **Resolved & Verified** |
| MON-ENV-001 | Host RAG Worker | `test_knowledge_rag_live_e2e.py::test_live_rag_full_pipeline_with_real_components` is blocked on this host due to missing local `Qwen3-Embedding-0.6B` weights (`SHANAYA_MODEL_DIR` / `model.safetensors`) for loopback port `19102`. | Pre-existing / Env Blocker | **Open (Host Environment)** — unrelated to Access & Monetization Control Center |

No open functional, security, concurrency, or UI defects remain in the Access & Monetization Control Center implementation.
