"""Record bounded local-worker queue/resource health to a new JSONL file."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.error import URLError
from urllib.request import urlopen


def swap_used_mib() -> float | None:
    try:
        result = subprocess.run(["sysctl", "vm.swapusage"], capture_output=True,
                                text=True, timeout=1.5, check=False)
        match = re.search(r"used\s*=\s*([0-9.]+)M", result.stdout)
        return float(match.group(1)) if match else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def run(url: str, output: Path, *, interval: float, min_free_percent: float,
        max_swap_growth_mib: float, max_offline_samples: int) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    swap_start = swap_used_mib()
    low_memory_streak = offline_streak = 0
    with output.open("x", encoding="utf-8") as stream:
        while True:
            started = time.monotonic()
            record = {"observed_at": datetime.now(timezone.utc).isoformat(), "status": "ok"}
            try:
                with urlopen(url.rstrip("/") + "/health", timeout=2) as response:
                    health = json.loads(response.read())
                record.update(health.get("resources", {}))
                record["ready"] = bool(health.get("ready"))
                offline_streak = 0
            except (OSError, URLError, TimeoutError, ValueError) as exc:
                record.update({"status": "worker_unreachable", "error_type": type(exc).__name__})
                offline_streak += 1
            swap_now = swap_used_mib()
            record["swap_used_mib"] = swap_now
            record["swap_growth_mib"] = (
                round(swap_now - swap_start, 2)
                if swap_now is not None and swap_start is not None else None
            )
            free = record.get("system_free_memory_percent")
            low_memory_streak = low_memory_streak + 1 if isinstance(free, (int, float)) and free < min_free_percent else 0
            if low_memory_streak >= 3:
                record["safe_stop_reason"] = "sustained_low_free_memory"
            elif record["swap_growth_mib"] is not None and record["swap_growth_mib"] > max_swap_growth_mib:
                record["safe_stop_reason"] = "swap_growth_limit"
            elif offline_streak > max_offline_samples:
                record["safe_stop_reason"] = "worker_restart_unavailable"
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            if record.get("safe_stop_reason"):
                return 2
            try:
                time.sleep(max(0, interval - (time.monotonic() - started)))
            except KeyboardInterrupt:
                return 130


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:9100")
    parser.add_argument("--output", type=Path, required=True,
                        help="New output path; existing files are never overwritten")
    parser.add_argument("--interval-seconds", type=float, default=1.0)
    parser.add_argument("--minimum-free-memory-percent", type=float, default=10.0)
    parser.add_argument("--maximum-swap-growth-mib", type=float, default=256.0)
    parser.add_argument("--maximum-offline-samples", type=int, default=10)
    args = parser.parse_args()
    if args.interval_seconds < 0.2 or args.interval_seconds > 30:
        parser.error("interval must be from 0.2 to 30 seconds")
    return run(args.url, args.output, interval=args.interval_seconds,
               min_free_percent=args.minimum_free_memory_percent,
               max_swap_growth_mib=args.maximum_swap_growth_mib,
               max_offline_samples=args.maximum_offline_samples)


if __name__ == "__main__":
    raise SystemExit(main())
