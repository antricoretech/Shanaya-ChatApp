# How to Run Shanaya App on Another System

Follow these steps to set up and run the **Shanaya App** from this folder on a new macOS/Linux machine.

---

## 1. Prerequisites

Install the following tools on the new system:

- **Node.js** (v20+ recommended) and `npm`
- **Python 3.12** and **`uv`** (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **Docker** (Docker Desktop on macOS, or Docker Engine + Compose v2 on Linux)

---

## 2. Install Dependencies

Open a terminal inside the project root (`Shanaya/`), then install frontend and Python dependencies:

```bash
# 1. Install Node.js dependencies
npm install

# 2. Sync Python API dependencies
uv sync --project apps/api --locked

# 3. (Optional) Sync embedding worker dependencies if using local RAG embeddings
uv sync --project apps/embedding-worker --locked
```

---

## 3. Initialize Local Environment & Database

Run the built-in setup commands from the project root:

```bash
# Initialize isolated local environment files, database credentials, and encryption keys
npm run local:init

# Verify system health (Docker, Postgres, Redis, Python, Node)
npm run local:doctor
```

### Configure API Keys (LLM & Image Generation)

After `npm run local:init`, add your API keys (e.g., Groq/OpenRouter/Venice LLM key, PixVerse image key) either in:
- The generated local env file (shown by `npm run local:doctor`), **or**
- Directly inside the **Admin Console** at `http://localhost:3010/admin/settings` once the app is running.

---

## 4. Build & Start the Application

```bash
# Build the Next.js frontend
npm run build

# Start Postgres, Redis, Mailpit, FastAPI backend, workers, and Next.js web app
npm run local:up
```

Once started, open:
- **Web App:** `http://localhost:3010`
- **Chat:** `http://localhost:3010/chat`
- **Admin Console:** `http://localhost:3010/admin`
- **Backend Health:** `http://127.0.0.1:8010/v1/health`
- **Mailpit (local verification emails):** `http://127.0.0.1:19050`

---

## 5. Seed Initial Data (First-Time Setup on New Machine)

```bash
# Seed catalog / Moments / Discover items
npm run local:seed

# Seed Knowledge Base documents (if using RAG)
npm run knowledge:seed
```

---

## 6. Useful Operations

| Command | Description |
| :--- | :--- |
| `npm run local:down` | Stop all local app processes and Compose containers (preserves DB data) |
| `npm run local:up` | Start all services |
| `npm run local:migrate` | Back up and apply any new Alembic database migrations |
| `npm run local:doctor` | Check environment, ports, and container health |
| `npm run local:smoke` | Run local smoke verification |
| `npm run typecheck && npm test` | Run TypeScript checks and Vitest unit tests |
| `uv run pytest` (inside `apps/api`) | Run backend Python unit tests |
