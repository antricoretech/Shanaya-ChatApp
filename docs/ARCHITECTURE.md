# Shanaya App — System Architecture & Technical Specifications

**Architecture Version:** v0.1.0  
**Design System:** Modern Romantic Noir  
**Security Model:** Zero-Knowledge Client Privacy & Loopback Administration

---

## 1. High-Level Architectural Topology

```
                  ┌─────────────────────────────────────────┐
                  │          Browser / Consumer Client       │
                  │        (Next.js 15.5 React Frontend)     │
                  └────────────────────┬────────────────────┘
                                       │
                      HTTP / Next.js Server-Side Proxy
                                       │
                                       ▼
                  ┌─────────────────────────────────────────┐
                  │            FastAPI Gateway              │
                  │   - Session Auth & Reauthentication     │
                  │   - Mode Pacing & Persona Context       │
                  │   - Generation Streaming (SSE)          │
                  │   - Admin REST API with TOTP MFA        │
                  └──────┬─────────────┬─────────────┬──────┘
                         │             │             │
       PostgreSQL 17 ◄───┘             │             └───► Redis 8 Alpine
       - pgvector 1024d                │                   - Queue: automatic_memory
       - Encrypted Private Memory      │                   - Session Tokens
       - Full Text Search (FTS)        ▼
       - Admin Audit Ledger      LM Studio Engine
                                 (Port 1234 Loopback)
                                 - Qwen3-14B Q4_K_M
                                 - 8,192 Context Tokens
                                 - Non-thinking Enforced
```

---

## 2. Core Subsystems

### A. Persona & Conversation Engine
- **Active Release:** `all-modes` (`apps/api/src/shanaya_api/persona/assets/shanaya.v1.8-all-modes.json`).
- **Context Budgets:**
  - Pinned Context: 8,192 tokens.
  - History Messages: 40 turns.
  - Output Allowance: 512 tokens.
  - Safety Reserve: 256 tokens.
- **Dynamic Pacing Modes:**
  1. `auto`: Context-sensitive emotional classification.
  2. `romantic`: Poetic, warm, emotionally present.
  3. `playful`: Witty, teasing, intellectual sparring.
  4. `deep_connection`: Philosophical vulnerability and reflection.
  5. `sensual_romance`: Evocative, sensory prose with strict boundary respect.
  6. `adult_intimacy`: Mature romantic dialogue, requires explicit opt-in confirmation.

### B. Curated Knowledge RAG (Hybrid Retrieval)
- **Corpus:** 45 in-house original essays on relationship psychology, emotional attunement, and cultural traditions.
- **Retrieval Pipeline:**
  1. Lexical candidate search using PostgreSQL English/Simple `tsvector` with GIN indexing.
  2. Semantic candidate search using `pgvector` HNSW cosine similarity against 1024-dimensional normalized embeddings (`qwen3-embedding-0.6b-97b0c614-cpu`).
  3. Reciprocal Rank Fusion (RRF) algorithm merges lexical and semantic rankings.
  4. Top passages are injected into generation context with `[K#]` citation requirements.

### C. Zero-Knowledge Private Memory Vault
- **Client Encryption-at-Rest:**
  - Encryption Algorithm: Fernet symmetric encryption (AES-128-CBC + HMAC-SHA256).
  - Memory titles, contents, and 1024-dimensional vector arrays are stored exclusively as ciphertexts in PostgreSQL.
- **Two-Step Candidate Scan:**
  - In-process evaluation of up to 1,000 compact vector ciphertexts avoids database entity loading bottlenecks.
  - Recalls top similar memories in <300 ms on Apple Silicon reference hardware.
- **Durable Redis Queue:**
  - Conversational extraction candidates are encrypted and pushed to Redis list `shanaya:queue:automatic_memory`.
  - Worker processes jobs with exponential backoff and validates user consent at execution time.

### D. Secure Operator Console (Admin V1)
- **Zero-Knowledge Privacy:** The Admin API and UI provide **zero** capability to query, inspect, or export consumer conversations or decrypted memories.
- **2-Step Authentication & TOTP:** Mandatory RFC 6238 TOTP verification following password authentication.
- **Role-Based Access Control (RBAC):**
  - `super_admin`: Full system control.
  - `content_editor`: Reviews knowledge rights and manages catalog media.
  - `support_operator`: Manages user account lifecycle.
  - `auditor`: Read-only access to audit logs and health probes.
- **Immutable Audit Trail:** All administrative operations are logged to `admin_audit_logs`.
