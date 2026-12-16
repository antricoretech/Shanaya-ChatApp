"""Loopback-only HTTP adapter for the reviewed Shanaya embedding contract."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from shanaya_embedding_worker.admission import (
    AdmissionRejected,
    ExecutionAdmission,
    ServiceAlreadyRunning,
    ServiceLock,
    lock_directory,
)
from shanaya_embedding_worker.runtime import MAX_DOCUMENT_BATCH, QwenEmbeddingRuntime

logger = logging.getLogger("shanaya_embedding_worker")
_runtime: QwenEmbeddingRuntime | None = None


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=200_000)


class DocumentsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texts: list[str] = Field(min_length=1, max_length=MAX_DOCUMENT_BATCH)


FAIL_STOP_EXIT_CODE = 75


def _process_rss_mib() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 2)


def _free_memory_percent() -> float | None:
    if sys.platform == "darwin":
        try:
            result = subprocess.run(["memory_pressure"], capture_output=True, text=True,
                                    timeout=1.5, check=False)
            match = re.search(r"System-wide memory free percentage:\s*([0-9.]+)%", result.stdout)
            return float(match.group(1)) if match else None
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return None
    try:
        values = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            name, value, *_ = line.split()
            values[name.rstrip(":")] = int(value)
        total = values.get("MemTotal")
        available = values.get("MemAvailable")
        return round(100 * available / total, 2) if total and available is not None else None
    except (OSError, ValueError):
        return None


def create_app(
    runtime: QwenEmbeddingRuntime | None = None,
    *,
    admission: ExecutionAdmission | None = None,
    terminate_on_disconnect: bool | None = None,
) -> FastAPI:
    terminate_on_disconnect = runtime is None if terminate_on_disconnect is None else terminate_on_disconnect

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        directory = lock_directory(Path(__file__).resolve().parents[4])
        queue_capacity = int(os.environ.get("SHANAYA_EMBED_QUEUE_CAPACITY", "1"))
        queue_wait = float(os.environ.get("SHANAYA_EMBED_QUEUE_WAIT_SECONDS", "60"))
        app.state.admission = admission or ExecutionAdmission(
            directory, queue_capacity=queue_capacity, wait_seconds=queue_wait
        )
        service_lock = None
        if runtime is not None:
            app.state.runtime = runtime
            try:
                yield
            finally:
                app.state.runtime = None
        else:
            service_lock = ServiceLock(directory)
            try:
                service_lock.acquire()
            except ServiceAlreadyRunning:
                raise RuntimeError("embedding_service_already_running") from None
            try:
                model_dir = os.environ.get("SHANAYA_MODEL_DIR")
                if not model_dir:
                    raise RuntimeError("shanaya_model_dir_required")
                manifest = Path(__file__).resolve().parents[2] / "model_manifest.json"
                device = os.environ.get("SHANAYA_EMBED_DEVICE", "cpu")
                app.state.runtime = await asyncio.to_thread(
                    QwenEmbeddingRuntime, Path(model_dir), manifest, device
                )
                yield
            finally:
                app.state.runtime = None
                service_lock.close()

    app = FastAPI(title="Shanaya Local Embedding Worker", version="0.1.0", lifespan=lifespan)

    def current_runtime() -> QwenEmbeddingRuntime:
        value = app.state.runtime
        if value is None:
            raise HTTPException(status_code=503, detail="embedding_worker_not_ready")
        return value

    def release_late_admission(task: asyncio.Task) -> None:
        """Dispose a lease if a cancelled waiter acquires it later."""
        try:
            lease = task.result()
        except BaseException:
            return
        lease.close()

    async def acquire_admission(request: Request):
        # Cancelling asyncio.to_thread() does not stop its thread. Keep the
        # acquisition task shielded, monitor the client while it waits, and
        # close any lease that arrives after the request has been abandoned.
        pending = asyncio.create_task(asyncio.to_thread(app.state.admission.acquire))
        deadline = asyncio.get_running_loop().time() + app.state.admission.wait_seconds
        try:
            while not pending.done():
                if await request.is_disconnected():
                    app.state.admission.record_failure(cancelled=True)
                    pending.add_done_callback(release_late_admission)
                    raise HTTPException(status_code=499, detail="embedding_request_cancelled")
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    app.state.admission.record_failure(timed_out=True)
                    pending.add_done_callback(release_late_admission)
                    raise HTTPException(status_code=504, detail="embedding_admission_timed_out")
                try:
                    await asyncio.wait_for(asyncio.shield(pending), timeout=min(0.05, remaining))
                except asyncio.TimeoutError:
                    continue
            return pending.result()
        except asyncio.CancelledError:
            app.state.admission.record_failure(cancelled=True)
            pending.add_done_callback(release_late_admission)
            raise

    async def run_inference(request: Request, fn):
        free_percent = _free_memory_percent()
        min_free_percent = float(os.environ.get("SHANAYA_EMBED_MIN_FREE_MEMORY_PERCENT", "10"))
        if free_percent is not None and free_percent < min_free_percent:
            raise HTTPException(status_code=503, detail="embedding_resource_pressure")
        try:
            lease = await acquire_admission(request)
        except HTTPException:
            raise
        except AdmissionRejected as exc:
            logger.warning("embedding_admission_rejected", extra={"reason": str(exc)})
            if str(exc) == "embedding_queue_wait_timeout":
                app.state.admission.record_failure(timed_out=True)
                raise HTTPException(status_code=504, detail=str(exc)) from None
            raise HTTPException(status_code=503, detail=str(exc)) from None
        started = time.perf_counter()
        max_operation_seconds = float(os.environ.get("SHANAYA_EMBED_MAX_OPERATION_SECONDS", "120"))
        operation = asyncio.create_task(asyncio.to_thread(fn))
        try:
            while not operation.done():
                try:
                    if time.perf_counter() - started >= max_operation_seconds:
                        app.state.admission.record_failure(timed_out=True)
                        logger.error("embedding_operation_timed_out", extra={
                            "operation_timeout_seconds": max_operation_seconds,
                            "process_peak_rss_mib": _process_rss_mib(),
                        })
                        if terminate_on_disconnect:
                            os._exit(FAIL_STOP_EXIT_CODE)
                        await asyncio.shield(operation)
                        raise HTTPException(status_code=504, detail="embedding_operation_timed_out")
                    if await request.is_disconnected():
                        app.state.admission.record_failure(cancelled=True)
                        logger.warning("embedding_request_disconnected", extra={
                            "queue_wait_ms": round(lease.queue_wait_seconds * 1000, 2),
                            "active_model_operations": app.state.admission.snapshot()["active_model_operations"],
                        })
                        if terminate_on_disconnect:
                            os._exit(FAIL_STOP_EXIT_CODE)
                        await asyncio.shield(operation)
                        raise HTTPException(status_code=499, detail="embedding_request_cancelled")
                except asyncio.CancelledError:
                    app.state.admission.record_failure(cancelled=True)
                    if terminate_on_disconnect:
                        os._exit(FAIL_STOP_EXIT_CODE)
                    await asyncio.shield(operation)
                    raise
                await asyncio.sleep(0.05)
            return await operation, time.perf_counter() - started, lease.queue_wait_seconds
        except HTTPException:
            raise
        except Exception:
            app.state.admission.record_failure()
            raise
        finally:
            # Never release physical admission while the synchronous model call
            # is still running in its thread.
            if not operation.done():
                if terminate_on_disconnect:
                    os._exit(FAIL_STOP_EXIT_CODE)
                await asyncio.shield(operation)
            await asyncio.to_thread(lease.close)

    @app.get("/health")
    def health():
        value = current_runtime()
        return {
            "ready": True,
            "version": value.version,
            "fingerprint_sha256": value.fingerprint_sha256,
            "dimensions": 1024,
            "detail_code": "ready",
            "identity": value.identity,
            "resources": {
                **app.state.admission.snapshot(),
                "process_peak_rss_mib": _process_rss_mib(),
                "system_free_memory_percent": _free_memory_percent(),
                "supervisor_restart_count": int(os.environ.get("SHANAYA_EMBED_RESTART_COUNT", "0")),
                "device": value.device,
            },
        }

    @app.post("/embed/query")
    async def embed_query(request: QueryRequest, http_request: Request):
        value = current_runtime()
        try:
            result, elapsed, queue_wait = await run_inference(
                http_request, lambda: value.embed_query(request.text)
            )
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("embedding_query_failed", extra={"error_type": type(exc).__name__})
            raise HTTPException(status_code=503, detail="embedding_inference_failed") from None
        logger.info("embedding_query_completed", extra={
            "duration_ms": round(elapsed * 1000, 2),
            "inference_ms": round(result.duration_seconds * 1000, 2),
            "token_count": result.input_token_counts[0],
            "queue_wait_ms": round(queue_wait * 1000, 2),
            "device": value.device,
        })
        return {"embedding": list(result.vectors[0])}

    @app.post("/embed/documents")
    async def embed_documents(request: DocumentsRequest, http_request: Request):
        value = current_runtime()
        if any(not text.strip() for text in request.texts):
            raise HTTPException(status_code=422, detail="embedding_text_invalid")
        try:
            result, elapsed, queue_wait = await run_inference(
                http_request, lambda: value.embed_documents(request.texts)
            )
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("embedding_documents_failed", extra={"error_type": type(exc).__name__})
            raise HTTPException(status_code=503, detail="embedding_inference_failed") from None
        logger.info("embedding_documents_completed", extra={
            "duration_ms": round(elapsed * 1000, 2),
            "inference_ms": round(result.duration_seconds * 1000, 2),
            "batch_count": len(result.vectors),
            "token_count": sum(result.input_token_counts),
            "queue_wait_ms": round(queue_wait * 1000, 2),
            "process_peak_rss_mib": _process_rss_mib(),
            "device": value.device,
        })
        return {"embeddings": [list(row) for row in result.vectors]}

    return app


app = create_app()
