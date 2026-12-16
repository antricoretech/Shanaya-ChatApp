"""Synthetic CPU/MPS embedding correctness and bounded-latency qualification."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import resource
import subprocess
import sys
import threading
import time
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from shanaya_embedding_worker.runtime import QwenEmbeddingRuntime

CPU_REPEAT_COSINE_MIN = 0.99999
MPS_CPU_COSINE_MIN = 0.9999


def peak_rss_mib() -> float:
    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(raw / (1024 * 1024 if sys.platform == "darwin" else 1024), 2)


def command_snapshot(args: list[str]) -> str | None:
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (result.stdout or result.stderr).strip()[:1200]


class SystemMonitor:
    def __init__(self, interval_seconds: float = 2.0):
        self.interval_seconds = interval_seconds
        self.samples: list[dict[str, Any]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self) -> None:
        while not self._stop.is_set():
            self.samples.append({
                "timestamp_monotonic": time.monotonic(),
                "memory_pressure": command_snapshot(["memory_pressure", "-Q"]),
                "swap": command_snapshot(["sysctl", "vm.swapusage"]),
            })
            self._stop.wait(self.interval_seconds)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> list[dict[str, Any]]:
        self._stop.set()
        self._thread.join(timeout=6)
        return self.samples


def cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    lnorm = math.sqrt(sum(a * a for a in left))
    rnorm = math.sqrt(sum(b * b for b in right))
    return dot / (lnorm * rnorm)


def checked_vector(vector: list[float]) -> dict[str, Any]:
    norm = math.sqrt(sum(value * value for value in vector))
    return {
        "dimensions": len(vector),
        "finite": all(math.isfinite(value) for value in vector),
        "norm": norm,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=("cpu", "mps"), required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=10)
    args = parser.parse_args()
    if args.iterations < 1 or args.iterations > 100:
        raise SystemExit("iterations_out_of_range")

    fixture_path = Path(__file__).resolve().parents[1] / "tests/fixtures/multilingual_cases.v1.json"
    fixture = json.loads(fixture_path.read_text())
    memory_before = command_snapshot(["memory_pressure", "-Q"])
    swap_before = command_snapshot(["sysctl", "vm.swapusage"])
    monitor = SystemMonitor()
    monitor.start()
    load_started = time.perf_counter()
    runtime = QwenEmbeddingRuntime(
        args.model_dir,
        Path(__file__).resolve().parents[1] / "model_manifest.json",
        args.device,
    )
    load_seconds = time.perf_counter() - load_started

    case_vectors: dict[str, dict[str, list[float]]] = {}
    vectors_per_second: list[float] = []
    for case in fixture["cases"]:
        query = runtime.embed_query(case["query"])
        document = runtime.embed_documents([case["document"]])
        query_vector = list(query.vectors[0])
        document_vector = list(document.vectors[0])
        case_vectors[case["id"]] = {"query": query_vector, "document": document_vector}
        vectors_per_second.extend([query.duration_seconds, document.duration_seconds])

    repeated_scores = []
    for case in fixture["cases"]:
        reference = case_vectors[case["id"]]["query"]
        repeated = runtime.embed_query(case["query"])
        repeated_scores.append(cosine(reference, list(repeated.vectors[0])))

    baseline_scores: dict[str, float] = {}
    if args.baseline:
        baseline = json.loads(args.baseline.read_text())
        for case_id, values in case_vectors.items():
            expected = baseline["case_vectors"][case_id]
            baseline_scores[f"{case_id}:query"] = cosine(expected["query"], values["query"])
            baseline_scores[f"{case_id}:document"] = cosine(expected["document"], values["document"])

    failures = []
    if min(repeated_scores) < CPU_REPEAT_COSINE_MIN:
        failures.append("repeat_vector_cosine_below_cpu_tolerance")
    if baseline_scores and min(baseline_scores.values()) < MPS_CPU_COSINE_MIN:
        failures.append("cpu_mps_cosine_below_preregistered_tolerance")

    batch_benchmarks = {}
    for batch_size in (1, 4):
        texts = [case["document"] for case in fixture["cases"][:batch_size]]
        for _ in range(2):
            runtime.embed_documents(texts)
        timings = []
        count = 0
        for _ in range(args.iterations):
            result = runtime.embed_documents(texts)
            timings.append(result.duration_seconds)
            count += len(result.vectors)
        ordered = sorted(timings)
        p95 = ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)]
        batch_benchmarks[str(batch_size)] = {
            "iterations": len(timings),
            "vectors": count,
            "p50_seconds": ordered[len(ordered) // 2],
            "p95_seconds": p95,
            "vectors_per_second": count / sum(timings),
        }

    samples = monitor.stop()
    report = {
        "generated_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"),
        "fixture_id": fixture["fixture_id"],
        "device": args.device,
        "model_revision": runtime.manifest["revision"],
        "model_fingerprint_sha256": runtime.fingerprint_sha256,
        "dtype": str(runtime.model.dtype),
        "tokenizer_eos_token_id": runtime.tokenizer.eos_token_id,
        "model_terminal_token_id": runtime.terminal_token_id,
        "model_load_seconds": load_seconds,
        "case_count": len(case_vectors),
        "vectors_per_case": 2,
        "vector_checks": {
            key: {field: checked_vector(vector) for field, vector in values.items()}
            for key, values in case_vectors.items()
        },
        "repeat_cosine_min": min(repeated_scores),
        "cpu_repeat_cosine_minimum": CPU_REPEAT_COSINE_MIN,
        "repeat_cosine_scores": repeated_scores,
        "baseline_cosine": baseline_scores,
        "mps_cpu_cosine_minimum": MPS_CPU_COSINE_MIN,
        "qualification_failures": failures,
        "batch_benchmarks": batch_benchmarks,
        "process_peak_rss_mib": peak_rss_mib(),
        "system_memory_pressure_before": memory_before,
        "system_memory_pressure_after": command_snapshot(["memory_pressure", "-Q"]),
        "swap_before": swap_before,
        "swap_after": command_snapshot(["sysctl", "vm.swapusage"]),
        "system_monitor_samples": samples,
        "mean_case_inference_seconds": sum(vectors_per_second) / len(vectors_per_second),
        "case_vectors": case_vectors,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "case_vectors"}, ensure_ascii=False))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
