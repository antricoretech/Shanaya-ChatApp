# Pre-Launch Defect Register

| ID | Severity | Area | Summary | Status | Notes |
|---|---|---|---|---|---|
| PRE-ENV-001 | **BLOCKED (Env)** | Knowledge RAG Live E2E (`test_knowledge_rag_live_e2e.py`) | `test_live_rag_full_pipeline_with_real_components` cannot run on this host because local `Qwen3-Embedding-0.6B` model weights (`SHANAYA_MODEL_DIR` / `model.safetensors`) for loopback port `19102` are not present. | Open (Host Env) | Non-blocking for chat/memory/monetization unless live local RAG embeddings are required on this host. |
| PRE-GAP-001 | **NOT EXECUTED** | Physical Mobile Devices | Real Android Chrome and iPhone Safari handset checks were not executed (Playwright viewport emulation `320px`–`1366px` passed 49/49 checks). | Open (Manual) | Recommended before opening public traffic. |
| PRE-GAP-002 | **Info / Release Delta** | Production Deployment Sync | Local release candidate (`62` uncommitted changes on `feature/shanaya-v2`, including OfferWall `/offers`, Popup Manager, and Monetization Control Center `0039`) is not yet committed/deployed to `https://shanaya.quietchat.in` (`/offers` returns `404` on prod). | Expected | Requires explicit commit, deploy, and `alembic upgrade head` when approved. |

- **P0 (Critical) Defects:** `0`
- **P1 (High) Defects:** `0`
- **P2/P3 (Medium/Low) Defects:** `0`
