"""Pinned Qwen embedding runtime with explicit pooling and device identity."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import threading
import time
from typing import Any, Sequence

import torch
import torch.nn.functional as functional
from transformers import AutoModel, AutoTokenizer

from shanaya_embedding_worker import __version__ as worker_version

QUERY_PREFIX = "Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:"
DOCUMENT_FORMAT = "plain_utf8"
POOLING = "last_hidden_state_final_position_left_padded_eos"
NORMALIZATION = "l2"
SIMILARITY_METRIC = "cosine"
MAX_DOCUMENT_BATCH = 4
_INFERENCE_LOCK = threading.Lock()


class ArtifactVerificationError(RuntimeError):
    """Raised when local files do not match the approved immutable manifest."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_model_artifacts(model_dir: Path, manifest_path: Path) -> tuple[dict[str, str], dict[str, Any]]:
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("repository") != "Qwen/Qwen3-Embedding-0.6B":
        raise ArtifactVerificationError("model_repository_mismatch")
    if manifest.get("revision") != "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3":
        raise ArtifactVerificationError("model_revision_mismatch")
    expected = manifest.get("files")
    if not isinstance(expected, dict) or not expected:
        raise ArtifactVerificationError("artifact_manifest_invalid")
    hashes: dict[str, str] = {}
    for relative, details in expected.items():
        path = (model_dir / relative).resolve()
        if model_dir.resolve() not in path.parents or not path.is_file():
            raise ArtifactVerificationError("model_artifact_missing")
        if path.stat().st_size != details.get("size_bytes"):
            raise ArtifactVerificationError("model_artifact_size_mismatch")
        actual = _sha256(path)
        if actual != details.get("sha256"):
            raise ArtifactVerificationError("model_artifact_checksum_mismatch")
        hashes[relative] = actual
    actual_files = {
        p.relative_to(model_dir).as_posix()
        for p in model_dir.rglob("*")
        if p.is_file() and ".cache" not in p.relative_to(model_dir).parts and p.name != ".gitignore"
    }
    if actual_files != set(expected):
        raise ArtifactVerificationError("model_artifact_set_mismatch")
    return hashes, manifest


def canonical_identity(
    *, artifacts: dict[str, str], device: str, dtype: str, tokenizer_version: str,
) -> dict[str, Any]:
    return {
        "provider": "qwen3-local",
        "model_name": "Qwen3-Embedding-0.6B",
        "model_revision": "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3",
        "artifact_hashes": dict(sorted(artifacts.items())),
        "tokenizer_version": tokenizer_version,
        "library_versions": {
            "torch": torch.__version__,
            "transformers": importlib.metadata.version("transformers"),
            "tokenizers": importlib.metadata.version("tokenizers"),
        },
        "query_format": QUERY_PREFIX + "{query}",
        "document_format": DOCUMENT_FORMAT,
        "pooling": POOLING,
        "dimensions": 1024,
        "normalization": NORMALIZATION,
        "similarity_metric": SIMILARITY_METRIC,
        "runtime_config": {
            "device": device,
            "dtype": dtype,
            "max_length": 8192,
            "truncation": True,
            "padding_side": "left",
            "terminal_token_id": 151643,
            "tokenizer_config_eos_token_id": 151645,
            "trust_remote_code": False,
            "local_files_only": True,
            "max_document_batch": MAX_DOCUMENT_BATCH,
        },
    }


def fingerprint(identity: dict[str, Any]) -> str:
    packed = json.dumps(identity, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(packed.encode("utf-8")).hexdigest()


def pool_final_eos(hidden_states: torch.Tensor, attention_mask: torch.Tensor,
                   input_ids: torch.Tensor, terminal_token_id: int) -> torch.Tensor:
    if attention_mask.ndim != 2 or input_ids.shape != attention_mask.shape:
        raise ValueError("embedding_token_batch_shape_invalid")
    if hidden_states.ndim != 3 or hidden_states.shape[:2] != input_ids.shape:
        raise ValueError("embedding_hidden_state_shape_invalid")
    if not bool(torch.all(attention_mask[:, -1] == 1)):
        raise ValueError("embedding_final_position_is_padding")
    if not bool(torch.all(input_ids[:, -1] == terminal_token_id)):
        raise ValueError("embedding_eos_not_present_at_final_position")
    return hidden_states[:, -1, :]


@dataclass(frozen=True)
class EmbeddingResult:
    vectors: tuple[tuple[float, ...], ...]
    duration_seconds: float
    input_token_counts: tuple[int, ...]


class QwenEmbeddingRuntime:
    def __init__(self, model_dir: Path, manifest_path: Path, device: str):
        if device not in {"cpu", "mps"}:
            raise ValueError("embedding_device_must_be_cpu_or_mps")
        if device == "mps" and not torch.backends.mps.is_available():
            raise RuntimeError("embedding_mps_unavailable")
        self.device = device
        self.model_dir = model_dir.resolve()
        self.artifact_hashes, self.manifest = verify_model_artifacts(self.model_dir, manifest_path)
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(self.model_dir),
            local_files_only=True,
            trust_remote_code=False,
            padding_side="left",
            use_fast=True,
        )
        self.model = AutoModel.from_pretrained(
            str(self.model_dir),
            local_files_only=True,
            trust_remote_code=False,
        )
        config = self.model.config
        if config.model_type != "qwen3" or config.hidden_size != 1024:
            raise RuntimeError("embedding_model_geometry_mismatch")
        if config.eos_token_id != self.manifest["terminal_token_id"]:
            raise RuntimeError("embedding_terminal_token_config_mismatch")
        if self.tokenizer.padding_side != "left":
            raise RuntimeError("embedding_padding_side_mismatch")
        self.terminal_token_id = int(config.eos_token_id)
        self.model.to(torch.device(device))
        self.model.eval()
        self.identity = canonical_identity(
            artifacts=self.artifact_hashes,
            device=device,
            dtype=str(self.model.dtype),
            tokenizer_version=importlib.metadata.version("tokenizers"),
        )
        self.fingerprint_sha256 = fingerprint(self.identity)
        self.version = f"qwen3-embedding-0.6b-97b0c614-{device}"

    def _encode(self, texts: Sequence[str], *, query: bool) -> EmbeddingResult:
        if not texts or len(texts) > MAX_DOCUMENT_BATCH:
            raise ValueError("embedding_batch_out_of_bounds")
        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("embedding_text_invalid")
        prepared = [QUERY_PREFIX + text if query else text for text in texts]
        encoded = self.tokenizer(
            prepared,
            padding=True,
            truncation=True,
            max_length=8192,
            return_tensors="pt",
        )
        input_ids = encoded["input_ids"]
        mask = encoded["attention_mask"]
        token_counts = tuple(int(x) for x in mask.sum(dim=1).tolist())
        encoded = {key: value.to(self.device) for key, value in encoded.items()}
        started = time.perf_counter()
        with _INFERENCE_LOCK, torch.inference_mode():
            result = self.model(**encoded)
            pooled = pool_final_eos(
                result.last_hidden_state,
                encoded["attention_mask"],
                encoded["input_ids"],
                self.terminal_token_id,
            ).float()
            normalized = functional.normalize(pooled, p=2, dim=1)
            vectors = normalized.detach().cpu().tolist()
        duration = time.perf_counter() - started
        for vector in vectors:
            if len(vector) != 1024 or any(not math.isfinite(value) for value in vector):
                raise ValueError("embedding_vector_invalid")
            norm = math.sqrt(sum(value * value for value in vector))
            if not 0.999 <= norm <= 1.001:
                raise ValueError("embedding_vector_not_normalized")
        return EmbeddingResult(tuple(tuple(float(v) for v in row) for row in vectors), duration, token_counts)

    def embed_query(self, text: str) -> EmbeddingResult:
        return self._encode([text], query=True)

    def embed_documents(self, texts: Sequence[str]) -> EmbeddingResult:
        return self._encode(texts, query=False)
