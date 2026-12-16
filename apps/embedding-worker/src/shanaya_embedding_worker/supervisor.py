"""Bounded process supervisor for fail-stop cancellation and crash recovery."""
from __future__ import annotations

import signal
import os
import subprocess
import time
from collections import deque
from collections.abc import Callable, Sequence


def supervise(
    command: Sequence[str],
    *,
    max_restarts: int = 3,
    restart_window_seconds: float = 60.0,
    restart_delay_seconds: float = 0.25,
    popen: Callable[..., subprocess.Popen] = subprocess.Popen,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Restart only within a bounded budget; forward graceful process signals."""
    restarts: deque[float] = deque()
    stopping = False
    child: subprocess.Popen | None = None
    previous = {}

    def stop(signum, _frame):
        nonlocal stopping
        stopping = True
        if child is not None and child.poll() is None:
            child.send_signal(signum)

    for sig in (signal.SIGINT, signal.SIGTERM):
        previous[sig] = signal.signal(sig, stop)
    try:
        while True:
            child_env = {**os.environ, "SHANAYA_EMBED_RESTART_COUNT": str(len(restarts))}
            # The child must not also receive the terminal signal directly;
            # the supervisor forwards it once and owns the restart/shutdown
            # sequence for the worker process.
            child = popen(list(command), env=child_env, start_new_session=True)
            code = child.wait()
            if code == 0 or stopping:
                return 0 if stopping else code
            now = time.monotonic()
            while restarts and now - restarts[0] > restart_window_seconds:
                restarts.popleft()
            if len(restarts) >= max_restarts:
                return code
            restarts.append(now)
            sleep(restart_delay_seconds * len(restarts))
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
