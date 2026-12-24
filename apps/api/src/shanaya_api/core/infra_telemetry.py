"""Lightweight host infrastructure telemetry and live API error ring buffer."""
from __future__ import annotations

import os
import platform
import resource
import shutil
import socket
import subprocess
import sys
import time
from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any

_PROCESS_STARTED_AT = time.time()
_LOCK = Lock()
_RECENT_API_ERRORS: deque[dict[str, Any]] = deque(maxlen=40)
_REQUEST_LOG: deque[tuple[float, int, bool]] = deque(maxlen=10000)  # (ts, status, is_scanner)

_SCANNER_PATH_HINTS = (
    "/env",
    "/.env",
    "/config",
    "/wp-",
    "/phpmyadmin",
    "/.git",
    "/actuator",
    "/phpinfo",
)


def _is_scanner_probe(path: str, route: str, status: int) -> bool:
    if status != 404 or route != "unmatched":
        return False
    low = path.lower()
    return any(hint in low for hint in _SCANNER_PATH_HINTS) or not low.startswith("/v1/")


def record_api_outcome(*, method: str, path: str, route: str, status: int, duration_ms: float) -> None:
    """Record request status for 24h reliability score and live failure feed."""
    now_ts = time.time()
    is_scanner = _is_scanner_probe(path, route, status)
    with _LOCK:
        _REQUEST_LOG.append((now_ts, status, is_scanner))
        # Ignore expected unauthenticated session probe GET /v1/me -> 401
        is_expected_guest_probe = method == "GET" and path.endswith("/me") and status == 401
        if status >= 400 and not is_expected_guest_probe and not is_scanner:
            _RECENT_API_ERRORS.appendleft({
                "method": method,
                "path": path,
                "route": route,
                "status": status,
                "duration_ms": round(duration_ms, 1),
                "created_at": datetime.now(timezone.utc).isoformat(),
            })


def get_api_monitor_snapshot() -> dict[str, Any]:
    """Compute 24h API reliability score and return recent app failures."""
    cutoff = time.time() - 86400
    total = 0
    errors_5xx = 0
    errors_4xx = 0
    scanner_probes = 0
    with _LOCK:
        for ts, status, is_scanner in _REQUEST_LOG:
            if ts < cutoff:
                continue
            if is_scanner:
                scanner_probes += 1
                continue
            total += 1
            if status >= 500:
                errors_5xx += 1
            elif status >= 400:
                errors_4xx += 1
        recent = list(_RECENT_API_ERRORS)[:12]

    app_errors = errors_5xx + errors_4xx
    # Reliability weights 5xx failures against real traffic
    reliability = round(max(0.0, ((total - errors_5xx) / total) * 100.0), 1) if total > 0 else 100.0
    return {
        "total_requests_24h": total,
        "errors_24h": app_errors,
        "errors_5xx_24h": errors_5xx,
        "errors_4xx_24h": errors_4xx,
        "scanner_probes_24h": scanner_probes,
        "reliability_score": reliability,
        "recent_errors": recent,
    }


def _format_uptime(seconds: int) -> str:
    days, rem = divmod(max(0, seconds), 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {mins}m"
    if hours > 0:
        return f"{hours}h {mins}m"
    return f"{mins}m {secs}s"


def _host_memory_gb() -> tuple[float, float, float]:
    """Return (used_gb, total_gb, percent) across Linux and macOS."""
    try:
        if os.path.exists("/proc/meminfo"):
            info: dict[str, int] = {}
            with open("/proc/meminfo", encoding="utf-8") as fh:
                for line in fh:
                    parts = line.split(":", 1)
                    if len(parts) == 2:
                        val = parts[1].strip().split()[0]
                        if val.isdigit():
                            info[parts[0]] = int(val)  # kB
            total_kb = info.get("MemTotal", 0)
            avail_kb = info.get("MemAvailable", info.get("MemFree", 0))
            if total_kb > 0:
                used_kb = max(0, total_kb - avail_kb)
                total_gb = round(total_kb / (1024 * 1024), 2)
                used_gb = round(used_kb / (1024 * 1024), 2)
                return used_gb, total_gb, round((used_kb / total_kb) * 100.0, 1)
        if sys.platform == "darwin":
            total_bytes = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
            vm = subprocess.check_output(["vm_stat"], text=True)
            page_size = 16384 if "16384" in vm else 4096
            pages: dict[str, int] = {}
            for line in vm.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    v_clean = v.strip().rstrip(".")
                    if v_clean.isdigit():
                        pages[k.strip()] = int(v_clean)
            active = pages.get("Pages active", 0) + pages.get("Pages wired down", 0) + pages.get("Pages occupied by compressor", 0)
            used_bytes = active * page_size
            total_gb = round(total_bytes / (1024 ** 3), 2)
            used_gb = round(min(total_bytes, used_bytes) / (1024 ** 3), 2)
            pct = round((used_bytes / total_bytes) * 100.0, 1) if total_bytes > 0 else 0.0
            return used_gb, total_gb, min(100.0, pct)
    except Exception:
        pass
    return 0.0, 0.0, 0.0


def _process_rss_mb() -> float:
    try:
        ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform == "darwin":
            return round(ru / (1024 * 1024), 1)
        return round(ru / 1024, 1)
    except Exception:
        return 0.0


def collect_server_infra_health() -> dict[str, Any]:
    """Collect host CPU, RAM, disk, and process uptime metrics."""
    cores = os.cpu_count() or 1
    try:
        load_1m = round(os.getloadavg()[0], 2)
    except OSError:
        load_1m = 0.0
    cpu_pct = min(100.0, round((load_1m / max(1, cores)) * 100.0, 1))

    ram_used_gb, ram_total_gb, ram_pct = _host_memory_gb()
    try:
        du = shutil.disk_usage("/")
        disk_total_gb = round(du.total / (1024 ** 3), 1)
        disk_used_gb = round(du.used / (1024 ** 3), 1)
        disk_free_gb = round(du.free / (1024 ** 3), 1)
        disk_pct = round((du.used / du.total) * 100.0, 1) if du.total else 0.0
    except OSError:
        disk_total_gb = disk_used_gb = disk_free_gb = disk_pct = 0.0

    uptime_sec = int(time.time() - _PROCESS_STARTED_AT)
    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()}",
        "cpu_cores": cores,
        "load_1m": load_1m,
        "cpu_percent": cpu_pct,
        "ram_used_gb": ram_used_gb,
        "ram_total_gb": ram_total_gb,
        "ram_percent": ram_pct,
        "process_rss_mb": _process_rss_mb(),
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_free_gb": disk_free_gb,
        "disk_percent": disk_pct,
        "uptime_seconds": uptime_sec,
        "uptime_human": _format_uptime(uptime_sec),
    }
