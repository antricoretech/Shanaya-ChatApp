"""Length-stratified CPU batch calibration on the pinned synthetic fixture.

This is a local technical measurement, not RAG or commercial qualification.
Repeated fixture sentences only vary token length for controlled calibration.
"""
from __future__ import annotations

import argparse
import json
import math
import resource
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from shanaya_embedding_worker.runtime import QwenEmbeddingRuntime


def snapshot(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, text=True, capture_output=True, timeout=4, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (result.stdout or result.stderr).strip()[:1000]


def rss_mib() -> float:
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(value / (1024 * 1024 if sys.platform == "darwin" else 1024), 2)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb)


def cpu_seconds() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return usage.ru_utime + usage.ru_stime


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=3)
    args = parser.parse_args()
    if not 2 <= args.iterations <= 10:
        raise SystemExit("iterations_out_of_range")
    worker_root = Path(__file__).resolve().parents[1]
    fixture = json.loads((worker_root / "tests/fixtures/multilingual_cases.v1.json").read_text())
    cases = fixture["cases"]

    memory_before = snapshot(["memory_pressure", "-Q"])
    swap_before = snapshot(["sysctl", "vm.swapusage"])
    started = time.perf_counter()
    runtime = QwenEmbeddingRuntime(args.model_dir, worker_root / "model_manifest.json", "cpu")
    load_seconds = time.perf_counter() - started

    # Same four original synthetic sentences are measured alone and as one
    # batch. Repetition changes token length only; no new topical examples.
    base = [case["document"] for case in cases[:4]]
    multipliers = [1, 2, 8, 32]
    inputs = [text * count for text, count in zip(base, multipliers, strict=True)]
    tokenized = runtime.tokenizer(inputs, padding=False, truncation=True, max_length=8192)
    token_lengths = [len(row) for row in tokenized["input_ids"]]

    per_query: list[dict[str, Any]] = []
    reference_vectors: dict[int, list[float]] = {}
    for index, content in enumerate(inputs):
        cold_started = time.perf_counter()
        cpu_started = cpu_seconds()
        result = runtime.embed_documents([content])
        cold_wall = time.perf_counter() - cold_started
        cold_cpu = cpu_seconds() - cpu_started
        reference = list(result.vectors[0])
        reference_vectors[index] = reference
        warm_wall, warm_cpu, repeat_scores = [], [], []
        for _ in range(args.iterations):
            c0, t0 = cpu_seconds(), time.perf_counter()
            repeated = runtime.embed_documents([content])
            warm_wall.append(time.perf_counter() - t0)
            warm_cpu.append(cpu_seconds() - c0)
            repeat_scores.append(cosine(reference, list(repeated.vectors[0])))
        per_query.append({
            "case_id": cases[index]["id"],
            "length_multiplier": multipliers[index],
            "input_tokens": result.input_token_counts[0],
            "first_inference_wall_ms": round(cold_wall * 1000, 3),
            "first_inference_cpu_ms": round(cold_cpu * 1000, 3),
            "warm_wall_ms": [round(x * 1000, 3) for x in warm_wall],
            "warm_cpu_ms": [round(x * 1000, 3) for x in warm_cpu],
            "repeat_cosine_min": min(repeat_scores),
            "repeat_cosine_scores": repeat_scores,
        })

    batch4_reference = runtime.embed_documents(inputs)
    batch4_reference_vectors = [list(vector) for vector in batch4_reference.vectors]
    batch1_wall_ms, batch1_cpu_ms, batch1_throughput, batch1_scores = [], [], [], []
    batch4_wall_ms, batch4_cpu_ms, batch4_throughput, batch4_scores = [], [], [], []
    for _ in range(args.iterations):
        started_cpu, started_wall = cpu_seconds(), time.perf_counter()
        outputs = [runtime.embed_documents([content]) for content in inputs]
        wall, cpu = time.perf_counter() - started_wall, cpu_seconds() - started_cpu
        batch1_wall_ms.append(wall * 1000)
        batch1_cpu_ms.append(cpu * 1000)
        batch1_throughput.append(len(inputs) / wall)
        batch1_scores.extend(cosine(reference_vectors[index], list(result.vectors[0]))
                              for index, result in enumerate(outputs))

        started_cpu, started_wall = cpu_seconds(), time.perf_counter()
        output = runtime.embed_documents(inputs)
        wall, cpu = time.perf_counter() - started_wall, cpu_seconds() - started_cpu
        batch4_wall_ms.append(wall * 1000)
        batch4_cpu_ms.append(cpu * 1000)
        batch4_throughput.append(len(output.vectors) / wall)
        batch4_scores.extend(cosine(batch4_reference_vectors[index], list(vector))
                             for index, vector in enumerate(output.vectors))

    def batch_summary(size: int, wall: list[float], cpu: list[float], throughput: list[float], scores: list[float]) -> dict[str, Any]:
        return {
            "batch_size": size,
            "case_ids": [case["id"] for case in cases[:4]],
            "input_tokens": token_lengths,
            "iterations": args.iterations,
            "batch_wall_ms": [round(x, 3) for x in wall],
            "batch_cpu_ms": [round(x, 3) for x in cpu],
            "vectors_per_second_each_run": [round(x, 4) for x in throughput],
            "median_vectors_per_second": round(sorted(throughput)[len(throughput) // 2], 4),
            "repeat_cosine_min": min(scores),
            "repeat_cosine_scores": scores,
            "cross_batch_cosine_min": None,
            "cpu_utilization_percent_process_approx": [round(100 * c / w, 1) for c, w in zip(cpu, wall, strict=True)],
        }

    batch_inputs = [
        batch_summary(1, batch1_wall_ms, batch1_cpu_ms, batch1_throughput, batch1_scores),
        batch_summary(4, batch4_wall_ms, batch4_cpu_ms, batch4_throughput, batch4_scores),
    ]
    batch_inputs[1]["cross_batch_cosine_min"] = min(
        cosine(reference_vectors[index], batch4_reference_vectors[index]) for index in range(4)
    )

    report = {
        "report_version": "task0063-cpu-batch-calibration.v3",
        "generated_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"),
        "synthetic_only": True,
        "purpose": "internal CPU-only performance calibration; not RAG qualification",
        "model_revision": runtime.manifest["revision"],
        "expected_weight_sha256": runtime.manifest["files"]["model.safetensors"]["sha256"],
        "embedding_fingerprint_sha256": runtime.fingerprint_sha256,
        "device": runtime.device,
        "dtype": str(runtime.model.dtype),
        "query_format": runtime.identity["query_format"],
        "terminal_token_id": runtime.terminal_token_id,
        "pooling": runtime.identity["pooling"],
        "dimensions": 1024,
        "normalization": "l2",
        "model_load_wall_ms": round(load_seconds * 1000, 3),
        "length_strata": per_query,
        "batch_comparison": batch_inputs,
        "process_peak_rss_mib": rss_mib(),
        "memory_pressure_before": memory_before,
        "memory_pressure_after": snapshot(["memory_pressure", "-Q"]),
        "swap_before": swap_before,
        "swap_after": snapshot(["sysctl", "vm.swapusage"]),
        "interpretation": "No inference identity or model setting changed. Batch 1 remains default pending review of these paired measurements.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "length_strata"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
