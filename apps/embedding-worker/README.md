# Local embedding worker

The worker is a single-host, CPU-only local service for controlled knowledge
evaluation. It is not public, does not serve ordinary user traffic, and does
not change the accepted Task 005 chat model or persona configuration.

## Start locally

Install Python 3.12 and `uv`, then ensure the already approved pinned embedding
model is present outside the repository. Do not download a new model for this
phase. Set local environment values in your shell or an untracked local env
file:

```bash
export SHANAYA_MODEL_DIR="$HOME/.local/share/shanaya/models/qwen3-embedding-0.6b-97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
export SHANAYA_EMBED_DEVICE=cpu
uv run --project apps/embedding-worker --group dev python -m shanaya_embedding_worker
```

The service listens on `127.0.0.1:9100` by default. The lock directory defaults
to `~/.shanaya-embedding`; set `SHANAYA_EMBED_LOCK_DIR` to another absolute,
owner-controlled path outside the repository if needed. Do not put it in a
synced/shared directory. The service holds a process singleton lock before
loading the model and an OS execution lock through every complete inference.
Uvicorn is deliberately configured for one process.

The supervisor allows at most three restarts in a rolling 60-second window.
It forwards shutdown signals to its isolated child process. Requests are
bounded by `SHANAYA_EMBED_QUEUE_CAPACITY` (default `1` waiting request),
`SHANAYA_EMBED_QUEUE_WAIT_SECONDS` (default `60`), and
`SHANAYA_EMBED_MAX_OPERATION_SECONDS` (default `120`). Under sustained memory
pressure, queue overload, a disconnected request, or an uninterruptible model
timeout, the service rejects work or fail-stops and is restarted within that
budget. A crash can repeat computation; database fencing and unique vector
keys protect committed output. There is no exactly-once computation claim.

## Health and monitoring

```bash
curl --fail http://127.0.0.1:9100/health
uv run --project apps/embedding-worker --group dev python \
  apps/embedding-worker/scripts/monitor_worker.py \
  --url http://127.0.0.1:9100 \
  --output /tmp/shanaya-embedding-monitor.jsonl
```

The monitor refuses to overwrite an existing JSONL file. It records service
health, queue counters, process peak RSS, system free-memory percentage, swap
use/growth, and restarts. It stops with a nonzero result on sustained low
memory, excessive swap growth, or an extended outage. Keep logs local and
review them before sharing.

## Tests

```bash
uv run --project apps/embedding-worker --group dev pytest -q apps/embedding-worker/tests
```

These tests use synthetic fixtures. Cross-process lock and cancellation tests
do not load model weights.
