"""Supervise one loopback embedding service process at a time."""

import os
import sys

from shanaya_embedding_worker.supervisor import supervise


if __name__ == "__main__":
    code = supervise([
        sys.executable, "-m", "uvicorn", "shanaya_embedding_worker.app:app",
        "--host", os.environ.get("SHANAYA_EMBED_HOST", "127.0.0.1"),
        "--port", os.environ.get("SHANAYA_EMBED_PORT", "9100"),
        "--workers", "1", "--log-level", "info",
    ])
    raise SystemExit(code)
