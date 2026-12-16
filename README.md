# Shanaya App — Developer Onboarding & Team Release v0.1.0

> **Internal Developer Release v0.1.0**  
> Premium romantic AI companion featuring natural conversational intelligence, personalized encrypted memory, curated Knowledge RAG, scheduled exclusive media, and an isolated operator administration console.

---

## 1. Project Overview

Shanaya App is designed around a **Modern Romantic Noir** aesthetic. The application pairs an intuitive, editorial Next.js frontend with an asynchronous Python FastAPI backend, backed by PostgreSQL 17 with `pgvector`, Redis 8, Mailpit local email delivery, and an Apple Silicon local inference runtime hosting Alibaba's **Qwen3-14B Q4_K_M**.

### Core Capabilities
- **Six Conversational Modes:** Auto, Romantic, Playful, Deep Connection, Sensual Romance, and Adult Intimacy (with explicit profile confirmation).
- **Multilingual Resonance:** Fluid cross-script conversational pacing across the six supported priority language varieties: English, Hindi (Devanagari), Hinglish, Gujarati, Romanized Hindi, and Romanized Gujarati.
- **Curated Knowledge RAG:** Hybrid retrieval (lexical Reciprocal Rank Fusion + pgvector semantic cosine similarity) over 45 editorially approved cultural, philosophical, and relational essays, with inline traceable `[K#]` citations.
- **Application-Layer Encrypted Memory at Rest:** Personal preferences and life details are encrypted at rest by the trusted FastAPI service before database insertion using Fernet symmetric encryption (AES-128-CBC + HMAC-SHA256) with user-scoped keys and searched via an in-memory Two-Step Candidate Scan (tested up to 1,000 memories in under 300 ms) with durable Redis queue processing. Plaintext memories are never stored in database columns or cache lines. *(Note: Encryption is performed at the trusted application server boundary, not in-browser client-side or end-to-end).*
- **Consumer Product Surface:** Full authenticated journey covering `/home`, `/chat` (streaming dialogue), `/moments` (exclusive media catalog), `/discover` (release schedule), `/membership` (tier entitlements with billing simulator), and `/profile` (privacy and memory controls).
- **Secure Operator Console (Admin V1):** Isolated administrative interface at `/admin` featuring mandatory RFC 6238 TOTP MFA, 4-tier Role-Based Access Control (RBAC), and strict operator privacy boundaries preventing operator access to consumer conversations or decrypted memories.

> [!IMPORTANT]
> **Developer Environment & Runtime Realities:**
> - **External Model Dependency:** Model weights are not bundled with this code repository. Alibaba's `Qwen3-14B-Q4_K_M.gguf` (~9 GB) must be acquired separately as documented in [MODEL_MANIFEST.md](docs/MODEL_MANIFEST.md).
> - **LM Studio Runtime:** LM Studio operates as an external loopback runtime dependency on `127.0.0.1:1234`.
> - **Local Knowledge Seeding Required:** A fresh PostgreSQL database does not contain knowledge until `scripts/populate_and_verify_knowledge_library.py` is executed to seed the 45 approved documents and generate 1024d embeddings.
> - **Fresh Private Memory:** Private user memory starts empty on any new installation. Memories are captured only with user consent.
> - **Unique Developer Secrets:** All cryptographic keys (`SHANAYA_OUTBOX_KEY`, `SHANAYA_MEMORY_ENCRYPTION_KEY`, database credentials, and TOTP MFA seeds) are generated locally per developer machine; no shared secrets exist in this repository.
> - **Probabilistic Generation:** Response wording and conversational phrasing may vary across runs because Qwen3-14B generation is probabilistic, while adhering strictly to mode instructions and safety guardrails.

---

## 2. Technology Stack & Architecture

```
                                  [ Browser / Client ]
                                            │
               ┌────────────────────────────┴────────────────────────────┐
               ▼                                                         ▼
       Next.js 15 Web App                                       Next.js Admin Console
          (Port 3000)                                                (Port 3000)
               │                                                         │
               └────────────────────────────┬────────────────────────────┘
                                            │ (HTTP / Session Cookie / CSRF)
                                            ▼
                                  FastAPI Backend (Port 8000)
                                            │
      ┌───────────────────────┬─────────────┴─────────────┬───────────────────────┐
      ▼                       ▼                           ▼                       ▼
 PostgreSQL 17 +           Redis 8                    Mailpit                 LM Studio
   pgvector (Port 5432)   (Port 6379)               (Port 1025/8025)       (Port 1234)
   - 45 Knowledge Chunks  - Queue: automatic_memory  - Email Verification    - Qwen3-14B Q4_K_M
   - Encrypted Memories   - Session Cache            - Password Reset        - Non-thinking
   - Admin Audit Ledger                                                      - 8,192 Context
```

- **Frontend:** Next.js 15.5 (App Router), React 19, TypeScript strict mode, Tailwind CSS, Lucide Icons.
- **Backend:** Python FastAPI 0.1.0, SQLAlchemy 2.0 (asyncio), Alembic (migrations), Pydantic v2, uv.
- **Database:** PostgreSQL 17 with `pgvector` extension (`0.8.7`).
- **Caching & Queue:** Redis 8 Alpine (`shanaya:queue:automatic_memory`).
- **Inference Runtime:** LM Studio headless CLI (`lms`), Metal GPU acceleration, model alias `shanaya-qwen3-14b`.
- **Embeddings:** Qwen3-Embedding-0.6B (1024 dimensions, CPU loopback worker on port 19102).
- **Mail Testing:** Mailpit SMTP loopback service.

---

## 3. System Requirements & Hardware Specification

### Reference Hardware
- **Hardware:** Apple Silicon Mac (M4 Pro recommended, 48 GB unified memory).
- **Minimum Memory:** 32 GB unified memory (for concurrent Qwen3-14B inference and local services).
- **Disk Space:** At least 25 GB free disk space (9 GB for Qwen3-14B GGUF weights, Docker images, and dependencies).
- **Operating System:** macOS 14+ (verified on Apple Silicon macOS Sequoia arm64 with Metal GPU acceleration). Other operating systems (e.g. Linux x86_64 or Windows) have not been verified in this preview.

### Tooling Prerequisites
- **Node.js:** `v20.x` or `v24.x` (verified with `v24.17.0`)
- **npm:** `v10.x` or `v11.x`
- **uv:** `0.5.x` or higher (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **Python:** Python 3.12 (managed automatically via `uv`)
- **Docker / Colima:** Docker 24+ with Compose v2
- **LM Studio CLI:** Headless `lms` CLI (`curl -fsSL https://lmstudio.ai/install.sh | bash`)

---

## 4. Quickstart / Clean Developer Onboarding

Follow these steps sequentially to bring up a complete, independent local Shanaya environment from scratch.

### Step 1: Clone Repository & Install Dependencies
```bash
# Clone the private repository
git clone https://github.com/antricoretech/shanaya-app.git
cd shanaya-app

# Install Node.js frontend dependencies (strictly locked)
npm ci

# Install Python backend dependencies into an isolated virtual environment
uv sync --project apps/api --locked

# Install CPU embedding worker dependencies
uv sync --project apps/embedding-worker --locked
```

### Step 2: Configure Local Environment Variables
Create your local environment files from the safe templates:
```bash
# Root project configuration
cp .env.example .env

# Frontend Next.js configuration
cp .env.local.example .env.local

# Backend API configuration
cp apps/api/.env.example apps/api/.env
```
Generate separate cryptographic keys for outbox and private memory encryption:
```bash
# Generate two distinct Fernet 32-byte urlsafe encryption keys
npm run keys:generate
```
Paste the generated `SHANAYA_OUTBOX_KEY` and `SHANAYA_MEMORY_ENCRYPTION_KEY` into `apps/api/.env`.

#### Active Inference Profile Configuration
In `apps/api/.env`:
- `SHANAYA_LLM_ENABLED=true`: Enables LLM inference in the FastAPI backend (when `false`, fallback deterministic persona templates are returned).
- `SHANAYA_LLM_BASE_URL="http://127.0.0.1:1234/v1"`: LM Studio loopback API address.
- `SHANAYA_LLM_MODEL="shanaya-qwen3-14b"`: Loaded Qwen3-14B model identifier.
- `SHANAYA_LLM_PROFILE_PATH="apps/api/.env.llm-profile.json"`: Path to the verified runtime profile generated by `npm run profile:verify`. The backend resolves this path unambiguously whether launched from the repository root or from `apps/api`.
- `SHANAYA_EMBEDDING_WORKER_URL="http://127.0.0.1:19102"`: Embedding service for 1024d vectors.
*(For offline unit tests, test suites execute against synthetic fixtures without requiring LM Studio).*

#### Private Memory & Semantic Retrieval Configuration
In `apps/api/.env`:
- `SHANAYA_PRIVATE_MEMORY_ENABLED=true`: Master switch for encrypted private memory storage.
- `SHANAYA_PRIVATE_MEMORY_PRIVACY_GATE_APPROVED=true`: Confirms explicit owner privacy/security gate.
- `SHANAYA_PRIVATE_MEMORY_SEMANTIC_ENABLED=true`: Activates vector embeddings and semantic indexing for private notes via the loopback embedding worker.
- `SHANAYA_PRIVATE_MEMORY_SEMANTIC_CHAT_ENABLED=true`: Enables semantic memory recall in live Chat generation (retrieves top relevant memories for current query).
- **User Privacy & Revocation:** Even when server-level semantic flags are enabled, memories are only recorded and queried if the user has opted in (`private_memory_enabled` and `private_memory_semantic_enabled` in `/profile`). Deleted memories (`DELETE /api/v1/private-memory/{id}`) and consent revocations are immediately honored and purged from both relational and semantic vector stores.

### Step 3: Launch Supporting Infrastructure
Start PostgreSQL with pgvector, Redis 8, and Mailpit via Docker Compose:
```bash
docker compose up -d
```
Verify containers are healthy:
```bash
docker compose ps
```

### Step 4: Apply Database Migrations
Run the complete Alembic migration sequence (from `0001_foundation` to `0018_automatic_private_memory`):
```bash
cd apps/api
uv run alembic upgrade head
cd ../..
```

### Step 5: Acquire and Configure the AI Model
Refer to [MODEL_MANIFEST.md](docs/MODEL_MANIFEST.md) for full instructions:
```bash
# 1. Download approved Qwen3-14B GGUF (~9 GB)
mkdir -p "$HOME/.lmstudio/models/Qwen/Qwen3-14B-GGUF"
curl -L -o "$HOME/.lmstudio/models/Qwen/Qwen3-14B-GGUF/Qwen3-14B-Q4_K_M.gguf" \
  https://huggingface.co/Qwen/Qwen3-14B-GGUF/resolve/530227a7d994db8eca5ab5ced2fb692b614357fd/Qwen3-14B-Q4_K_M.gguf

# 2. Verify SHA-256 checksum
shasum -a 256 "$HOME/.lmstudio/models/Qwen/Qwen3-14B-GGUF/Qwen3-14B-Q4_K_M.gguf"
# Must equal: 500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0

# 3. Load model and start LM Studio server
lms daemon up
lms load qwen3-14b --context-length 8192 --parallel 1 --gpu max --identifier shanaya-qwen3-14b --yes
lms server start --bind 127.0.0.1 --port 1234

# 4. Generate verified non-thinking runtime profile
npm run profile:verify
```

### Step 6: Acquire and Start the Qwen3-Embedding Worker (Port 19102)
The Knowledge RAG and semantic memory subsystems require 1024-dimensional normalized embeddings generated by `Qwen3-Embedding-0.6B`.
```bash
# 1. Acquire and verify approved model revision (97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3)
npm run embed:acquire

# 2. Set model directory in your environment
export SHANAYA_MODEL_DIR="$HOME/.local/share/shanaya/models/qwen3-embedding-0.6b-97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
export SHANAYA_EMBED_DEVICE=cpu

# 3. Start embedding worker on port 19102 (keep running in its own terminal)
npm run embed:worker

# 4. Verify embedding worker health and 1024-dimensional vector output
curl -s http://127.0.0.1:19102/health | jq .
curl -s -X POST http://127.0.0.1:19102/embed/query \
  -H "Content-Type: application/json" \
  -d '{"text":"test"}' | jq '.embedding | length'
# Output must be: 1024

# 5. Run end-to-end model and embedding readiness check
npm run model:verify
```

### Step 7: Seed the Knowledge Base
Populate the 45 editorially reviewed knowledge documents and generate 1024-dimensional pgvector embeddings via the running worker:
```bash
npm run knowledge:seed
```

### Step 8: Bootstrap an Initial Administrator
Provision your unique local administrative credential with TOTP MFA:
```bash
npm run admin:cli provision \
  --email admin@shanaya.local \
  --role super_admin \
  --name "Lead Operator"
```
*Note down the displayed temporary password and RFC 6238 TOTP base32 secret! Add the secret to your authenticator app (1Password, Google Authenticator, etc.).*

### Step 9: Start Application Services
Run services across separate terminal windows:

**Terminal 1 — FastAPI Backend Server:**
```bash
cd apps/api
uv run uvicorn shanaya_api.main:create_app --factory --host 127.0.0.1 --port 8000
```

**Terminal 2 — Durable Background Worker:**
```bash
cd apps/api
uv run python -m shanaya_api.workers
```

**Terminal 3 — Qwen3 Embedding Worker (if not already running):**
```bash
npm run embed:worker
```

**Terminal 4 — Next.js Frontend:**
```bash
npm run dev
```

Visit the application:
- **Consumer Chat App:** `http://127.0.0.1:3000`
- **Secure Admin Console:** `http://127.0.0.1:3000/admin`
- **Mailpit Email Inbox:** `http://127.0.0.1:8025`
- **FastAPI Documentation:** `http://127.0.0.1:8000/docs`

---

### Local-Owner vs Fresh-Install Port Configuration

| Service | Fresh Team Developer Install | Local-Product Owner Environment | Purpose / Notes |
|:---|:---:|:---:|:---|
| **Next.js Web Frontend** | `3000` | `3010` | Consumer chat & Admin UI |
| **FastAPI Backend** | `8000` | `8010` | REST API |
| **PostgreSQL 17** | `5432` | `55450` | Database with `pgvector` extension |
| **Redis 8** | `6379` | `56399` | Memory queue & session cache |
| **Mailpit Web UI** | `8025` | `8025` | Local email testing (SMTP on `1025`) |
| **LM Studio Inference** | `1234` | `1234` | Loopback OpenAI-compatible endpoint |
| **Qwen3 Embedding Worker** | `19102` | `19102` | CPU loopback vector generation service |

---

## 5. Conversational AI Modes

Shanaya's persona engine adapts across six distinct modes. The active mode can be chosen by the user in the Chat UI or dynamically classified:

| Mode | Personality & Tone | Intended Use Case |
|:---|:---|:---|
| **Auto** | Fluid, attuned, adaptive | Default pacing; dynamically shifts based on context. |
| **Romantic** | Evocative, affectionate, poetic | Deep romantic companionship, emotional warmth, presence. |
| **Playful** | Teasing, lighthearted wit, banter | Cheerful repartee, intellectual sparring, light humor. |
| **Deep Connection** | Introspective, philosophical, validating | Late-night reflections, vulnerability, emotional processing. |
| **Sensual Romance** | Sensory, evocative, tender | Romantic longing, tender intimacy, non-explicit warmth. |
| **Adult Intimacy** | Consensual, mature romantic dialogue | Explicit opt-in only; self-reported 18+ confirmation and profile consent. |

---

## 6. Curated Knowledge RAG & Semantic Memory

### Curated Knowledge Base
- **Corpus:** 45 in-house original essays spanning relational psychology, philosophical reflection, emotional attunement, and cultural traditions.
- **Copyright Integrity:** 100% original prose with zero third-party infringement risk. Unreviewed third-party materials remain quarantined.
- **Hybrid Retrieval:** Reciprocal Rank Fusion (RRF) combining PostgreSQL English/Simple `tsvector` full-text search and `pgvector` HNSW cosine similarity.
- **Grounding Citations:** Inline references (e.g. `[K1]`, `[K2]`) are grounded in the active knowledge context.

### Private Persistent Memory
- **Application-Layer Encryption at Rest:** Memory titles, contents, and vector embeddings are encrypted using Fernet (AES-128-CBC + HMAC-SHA256) by the trusted FastAPI service before database persistence. PostgreSQL and Redis never store plaintext user memories, safeguarding data against disk or backup exposure.
- **Architectural Boundary:** Encryption is executed by the trusted server backend, not client-side in the browser or end-to-end (E2EE), because the backend decrypts memory context in volatile memory to build prompt context for the LLM.
- **Two-Step Candidate Scan:** Eliminates legacy `LIMIT 100` caps by decrypting compact vector candidates in-process and fetching full content notes only for top similarity matches.
- **Asynchronous Durability:** Extracted conversational memories are placed into Redis queue `shanaya:queue:automatic_memory` and retried up to 3 times with runtime consent checks.
- **User Control:** Users can view, edit, export (JSON), or permanently delete all private memories at `/profile`.

---

## 7. Secure Admin Panel V1

The operator administration console lives under `/admin`:

- **Loopback Enforcement:** API rejects connections not originating from loopback interfaces (`127.0.0.1`, `::1`).
- **Two-Step Login with TOTP MFA:** Password verification issues a temporary challenge; subsequent RFC 6238 TOTP verification grants the session cookie and CSRF token.
- **Four Distinct Roles (RBAC):**
  - `super_admin`: Full system control, telemetry, users, catalog, releases, and audit logs.
  - `content_editor`: Reviews knowledge rights, approves documents, manages media and release dates.
  - `support_operator`: Manages user statuses, assists with account deactivation, views outbox.
  - `auditor`: Read-only access to audit trails, system health, and diagnostic probes.
- **Operator Privacy Boundary (No Conversation Access):** Admin panel strictly displays account metadata (`id`, `email`, `created_at`, `subscription_tier`). There are **no routes, views, or endpoints** allowing operators to read consumer chat messages or decrypted memories.

---

## 8. Verification & Test Execution

Run the complete test suite locally to verify parity:

### 1. Backend Unit Tests
```bash
uv run --project apps/api pytest apps/api/tests/unit
# Expected: 1,008 passed in ~2.2s
```

### 2. Frontend Vitest Tests
```bash
npm test
# Expected: 59 passed in ~1.0s
```

### 3. TypeScript Typecheck & Production Build
```bash
npm run typecheck
npm run build
# Expected: Clean build, 26 static/dynamic routes compiled
```

### 4. Live Playwright Browser Acceptance
```bash
# Verify Admin Panel V1
npx playwright test tests/browser/admin-panel.spec.ts -c playwright.live.config.ts

# Verify Private Memory CRUD & Revocation
SHANAYA_MAILPIT_URL="http://127.0.0.1:8025" npx playwright test tests/browser/private-memory.synthetic.spec.ts -c playwright.live.config.ts

# Verify End-to-End Registration & Live Qwen3-14B Chat
npx playwright test tests/browser/auth-and-chat-journey.spec.ts -c playwright.live.config.ts
```

### 5. Automated System Diagnostic
```bash
npm run local:doctor
```

---

## 9. Security & Secret Exclusion Policies

- **Never Commit Secrets:** `.gitignore` excludes `.env`, `*.key`, `*.sql`, `backup_*.sql`, and all credential files.
- **Unique Per-Installation Secrets:** Every developer generates their own `SHANAYA_OUTBOX_KEY`, `SHANAYA_MEMORY_ENCRYPTION_KEY`, and database passwords.
- **Audit Logging:** All administrative logins, role checks, and catalog modifications are recorded in `admin_audit_logs`.
- **Pre-Commit Check:** Run `git status` before pushing to confirm no temporary or environment files are staged.

---

## 10. Team Git Collaboration Workflow & Branch Protection

### Canonical Repository
- **Remote Origin:** `https://github.com/antricoretech/shanaya-app.git`
- **Canonical Default Branch:** `main`
- **Release Line:** `release/*`
- **Development Work:** `feature/*` or `fix/*`

### Branch Protection Notice
Personal private repositories on GitHub Free return HTTP 403 on API rulesets (`"Upgrade to GitHub Pro or make this repository public to enable this feature."`). Until the team organization upgrades to GitHub Team/Pro, branch protection is enforced through strict team collaboration protocol and required automated CI:

1. **No Direct Pushes to `main`:** All modifications must be submitted via Pull Requests.
2. **Feature Branching:** Developers create isolated feature branches off `main` (e.g. `git checkout -b feature/onboarding-updates`).
3. **Pre-Commit Security Scan:** Always run `npm run security:scan` prior to committing.
4. **Pull Request CI Gate:** Every Pull Request automatically triggers `Shanaya CI` covering:
   - Secret scan (zero leaked credentials)
   - Frontend Vitest (59 tests) + strict TypeScript + Next.js build
   - Backend unit tests (1,008 tests) + Alembic migrations chain on PostgreSQL 17
5. **Review & Merge:** At least one peer review is required before squash-and-merge into `main`.
6. **Isolated Development Worktree Boundary:** The original 98-commit development worktree and the clean GitHub repository have independent Git histories. **Never push the legacy 98-commit history to GitHub.** To port future accepted features from local development, use `git cherry-pick` or patch files (`git format-patch` / `git apply`).

---

## 11. License & Distribution Notice

This repository and all original persona assets, prompt engineering architectures, knowledge documents, and design tokens are **proprietary and confidential**. Authorized for private internal team use only. External distribution, reproduction, or deployment without explicit written owner authorization is strictly prohibited.
