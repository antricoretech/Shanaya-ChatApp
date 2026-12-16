from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
import threading
import time

import httpx
import pytest
import torch
from fastapi.testclient import TestClient

from shanaya_embedding_worker.admission import ExecutionAdmission
from shanaya_embedding_worker.app import create_app
from shanaya_embedding_worker.runtime import (
    ArtifactVerificationError,
    canonical_identity,
    fingerprint,
    pool_final_eos,
    verify_model_artifacts,
)


def test_final_eos_pooling_selects_last_unpadded_position() -> None:
    hidden = torch.tensor([[[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]])
    ids = torch.tensor([[10, 11, 151643]])
    mask = torch.tensor([[1, 1, 1]])
    assert torch.equal(pool_final_eos(hidden, mask, ids, 151643), hidden[:, -1, :])


def test_final_eos_pooling_rejects_padding_or_wrong_terminal_token() -> None:
    hidden = torch.ones((1, 3, 2))
    mask = torch.tensor([[1, 1, 0]])
    ids = torch.tensor([[10, 11, 0]])
    with pytest.raises(ValueError, match="final_position_is_padding"):
        pool_final_eos(hidden, mask, ids, 151643)
    with pytest.raises(ValueError, match="eos_not_present"):
        pool_final_eos(hidden, torch.ones_like(mask), ids, 151643)


def test_device_and_precision_are_part_of_frozen_identity() -> None:
    artifacts = {"model.safetensors": "a" * 64}
    cpu = canonical_identity(artifacts=artifacts, device="cpu", dtype="torch.bfloat16", tokenizer_version="0.23.3")
    mps = canonical_identity(artifacts=artifacts, device="mps", dtype="torch.bfloat16", tokenizer_version="0.23.3")
    assert fingerprint(cpu) != fingerprint(mps)


def test_artifact_manifest_checks_exact_file_hashes(tmp_path: Path) -> None:
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    content = b"synthetic model fixture"
    (model_dir / "model.safetensors").write_bytes(content)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "repository": "Qwen/Qwen3-Embedding-0.6B",
        "revision": "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3",
        "files": {"model.safetensors": {
            "size_bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        }},
    }))
    hashes, parsed = verify_model_artifacts(model_dir, manifest)
    assert hashes["model.safetensors"] == parsed["files"]["model.safetensors"]["sha256"]
    (model_dir / "model.safetensors").write_bytes(b"tampered")
    with pytest.raises(ArtifactVerificationError, match="size_mismatch|checksum_mismatch"):
        verify_model_artifacts(model_dir, manifest)


class FakeRuntime:
    device = "cpu"
    version = "test-version"
    fingerprint_sha256 = "f" * 64
    identity = {"dimensions": 1024}

    def embed_query(self, text):
        from shanaya_embedding_worker.runtime import EmbeddingResult
        return EmbeddingResult(((1.0,) + (0.0,) * 1023,), 0.01, (3,))

    def embed_documents(self, texts):
        from shanaya_embedding_worker.runtime import EmbeddingResult
        return EmbeddingResult(tuple((1.0,) + (0.0,) * 1023 for _ in texts), 0.02, tuple(3 for _ in texts))


def test_worker_http_contract_and_batch_limit(tmp_path: Path, monkeypatch) -> None:
    directory = tmp_path / "locks"
    directory.mkdir(mode=0o700, exist_ok=True)
    monkeypatch.setenv("SHANAYA_EMBED_LOCK_DIR", str(directory))
    with TestClient(create_app(FakeRuntime(), admission=ExecutionAdmission(directory))) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["fingerprint_sha256"] == "f" * 64
        query = client.post("/embed/query", json={"text": "synthetic"})
        assert query.status_code == 200 and len(query.json()["embedding"]) == 1024
        documents = client.post("/embed/documents", json={"texts": ["one", "two", "three", "four"]})
        assert documents.status_code == 200 and len(documents.json()["embeddings"]) == 4
        too_many = client.post("/embed/documents", json={"texts": ["a", "b", "c", "d", "e"]})
        assert too_many.status_code == 422


class BlockingRuntime(FakeRuntime):
    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()
        self.calls = []

    def embed_query(self, text):
        self.calls.append("query")
        self.entered.set()
        if not self.release.wait(5):
            raise TimeoutError("test_runtime_timeout")
        return super().embed_query(text)

    def embed_documents(self, texts):
        self.calls.append("documents")
        self.entered.set()
        if not self.release.wait(5):
            raise TimeoutError("test_runtime_timeout")
        return super().embed_documents(texts)


def test_all_http_entrypoints_share_bounded_cross_route_admission(tmp_path, monkeypatch):
    async def run():
        monkeypatch.setenv("SHANAYA_EMBED_LOCK_DIR", str(tmp_path / "service-locks"))
        runtime = BlockingRuntime()
        inference_dir = tmp_path / "inference-locks"
        inference_dir.mkdir(mode=0o700)
        admission = ExecutionAdmission(inference_dir, queue_capacity=0)
        app = create_app(runtime, admission=admission, terminate_on_disconnect=False)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                first = asyncio.create_task(client.post("/embed/query", json={"text": "synthetic"}))
                assert await asyncio.to_thread(runtime.entered.wait, 2)
                rejected = await client.post("/embed/documents", json={"texts": ["synthetic"]})
                assert rejected.status_code == 503
                assert rejected.json()["detail"] == "embedding_queue_full"
                runtime.release.set()
                response = await first
                assert response.status_code == 200
                snapshot = app.state.admission.snapshot()
                assert snapshot["accepted_operations"] == 1
                assert snapshot["rejected_operations"] == 1
                assert snapshot["active_model_operations"] == 0
    asyncio.run(run())


def test_cancelled_request_keeps_physical_slot_until_runtime_finishes(tmp_path, monkeypatch):
    async def run():
        monkeypatch.setenv("SHANAYA_EMBED_LOCK_DIR", str(tmp_path / "service-locks"))
        runtime = BlockingRuntime()
        inference_dir = tmp_path / "inference-locks"
        inference_dir.mkdir(mode=0o700)
        app = create_app(
            runtime,
            admission=ExecutionAdmission(inference_dir, queue_capacity=0),
            terminate_on_disconnect=False,
        )
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                first = asyncio.create_task(client.post("/embed/query", json={"text": "synthetic"}))
                assert await asyncio.to_thread(runtime.entered.wait, 2)
                first.cancel()
                await asyncio.sleep(0.05)
                second = await client.post("/embed/documents", json={"texts": ["synthetic"]})
                assert second.status_code == 503
                runtime.release.set()
                with pytest.raises(asyncio.CancelledError):
                    await first
                third = await client.post("/embed/documents", json={"texts": ["synthetic"]})
                assert third.status_code == 200
    asyncio.run(run())


def test_cancelled_request_waiting_for_admission_does_not_leak_late_lease(tmp_path, monkeypatch):
    async def run():
        monkeypatch.setenv("SHANAYA_EMBED_LOCK_DIR", str(tmp_path / "service-locks"))
        runtime = BlockingRuntime()
        inference_dir = tmp_path / "inference-locks"
        inference_dir.mkdir(mode=0o700)
        admission = ExecutionAdmission(inference_dir, queue_capacity=1, wait_seconds=0.5)
        app = create_app(runtime, admission=admission, terminate_on_disconnect=False)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                first = asyncio.create_task(client.post("/embed/query", json={"text": "first"}))
                assert await asyncio.to_thread(runtime.entered.wait, 2)
                abandoned = asyncio.create_task(client.post("/embed/documents", json={"texts": ["abandoned"]}))
                deadline = asyncio.get_running_loop().time() + 2
                while admission.snapshot()["queue_depth"] != 1 and asyncio.get_running_loop().time() < deadline:
                    await asyncio.sleep(0.01)
                assert admission.snapshot()["queue_depth"] == 1
                abandoned.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await abandoned
                runtime.release.set()
                assert (await first).status_code == 200
                deadline = asyncio.get_running_loop().time() + 2
                while admission.snapshot()["active_model_operations"] != 0 and asyncio.get_running_loop().time() < deadline:
                    await asyncio.sleep(0.01)
                assert admission.snapshot()["active_model_operations"] == 0, f"abandoned waiter leaked a late execution lease: {admission.snapshot()}"
                assert runtime.calls == ["query"], "abandoned request started physical inference after cancellation"
                third = await client.post("/embed/documents", json={"texts": ["third"]})
                assert third.status_code == 200
    asyncio.run(run())


def test_request_timeout_waiting_for_admission_releases_late_lease(tmp_path, monkeypatch):
    async def run():
        monkeypatch.setenv("SHANAYA_EMBED_LOCK_DIR", str(tmp_path / "service-locks"))
        runtime = BlockingRuntime()
        inference_dir = tmp_path / "inference-locks"
        inference_dir.mkdir(mode=0o700)
        admission = ExecutionAdmission(inference_dir, queue_capacity=1, wait_seconds=0.15)
        app = create_app(runtime, admission=admission, terminate_on_disconnect=False)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                first = asyncio.create_task(client.post("/embed/query", json={"text": "first"}))
                assert await asyncio.to_thread(runtime.entered.wait, 2)
                timed_out = await client.post("/embed/documents", json={"texts": ["too-late"]})
                assert timed_out.status_code == 504
                runtime.release.set()
                assert (await first).status_code == 200
                deadline = asyncio.get_running_loop().time() + 2
                while admission.snapshot()["active_model_operations"] != 0 and asyncio.get_running_loop().time() < deadline:
                    await asyncio.sleep(0.01)
                assert admission.snapshot()["active_model_operations"] == 0
                assert runtime.calls == ["query"]
                third = await client.post("/embed/documents", json={"texts": ["after-timeout"]})
                assert third.status_code == 200
                assert runtime.calls == ["query", "documents"]
    asyncio.run(run())
