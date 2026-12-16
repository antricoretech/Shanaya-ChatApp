"""Embedding-provider boundary. No production model is loaded by this module."""

from dataclasses import dataclass
import hashlib
import ipaddress
import json
import math
import re
import hmac
from typing import Any, Protocol, Sequence
from urllib.parse import urlparse

import httpx

from shanaya_api.knowledge.models import VECTOR_DIMENSIONS


class EmbeddingProvider(Protocol):
    version: str

    async def embed_query(self, text: str) -> Sequence[float]: ...

    async def embed_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...


@dataclass(frozen=True)
class EmbeddingIdentity:
    provider: str
    model_name: str
    model_revision: str
    artifact_hashes: dict[str, str]
    tokenizer_version: str
    library_versions: dict[str, str]
    query_format: str
    document_format: str
    pooling: str
    dimensions: int = VECTOR_DIMENSIONS
    normalization: str = "l2"
    similarity_metric: str = "cosine"
    runtime_config: dict[str, Any] | None = None

    def canonical(self) -> dict[str, Any]:
        required = (
            self.provider, self.model_name, self.model_revision, self.tokenizer_version,
            self.query_format, self.document_format, self.pooling,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            raise ValueError("embedding_identity_field_missing")
        if self.dimensions != VECTOR_DIMENSIONS or self.normalization != "l2":
            raise ValueError("unsupported_embedding_geometry")
        if self.similarity_metric != "cosine":
            raise ValueError("unsupported_embedding_similarity_metric")
        for digest in self.artifact_hashes.values():
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("invalid_embedding_artifact_hash")
        return {
            "provider": self.provider,
            "model_name": self.model_name,
            "model_revision": self.model_revision,
            "artifact_hashes": dict(sorted(self.artifact_hashes.items())),
            "tokenizer_version": self.tokenizer_version,
            "library_versions": dict(sorted(self.library_versions.items())),
            "query_format": self.query_format,
            "document_format": self.document_format,
            "pooling": self.pooling,
            "dimensions": self.dimensions,
            "normalization": self.normalization,
            "similarity_metric": self.similarity_metric,
            "runtime_config": self.runtime_config or {},
        }

    @property
    def fingerprint(self) -> str:
        payload = json.dumps(self.canonical(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()

    @property
    def preprocessing_fingerprint(self) -> str:
        value = self.canonical()
        keys = ("tokenizer_version", "query_format", "document_format", "pooling", "dimensions", "normalization")
        payload = json.dumps({key: value[key] for key in keys}, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()


@dataclass(frozen=True)
class EmbeddingWorkerReadiness:
    ready: bool
    version: str | None
    fingerprint_sha256: str | None
    dimensions: int | None
    detail_code: str
    identity: dict[str, Any] | None = None


class EmbeddingWorker(Protocol):
    """Transport-neutral contract implemented by a separate worker process."""

    version: str
    fingerprint_sha256: str
    max_document_batch: int

    async def readiness(self) -> EmbeddingWorkerReadiness: ...

    async def embed_query(self, text: str, *, timeout_seconds: float) -> Sequence[float]: ...

    async def embed_documents(
        self, texts: Sequence[str], *, timeout_seconds: float
    ) -> Sequence[Sequence[float]]: ...


class HttpEmbeddingWorkerClient:
    """Loopback-only transport client; it never loads model weights."""

    def __init__(self, base_url: str, *, max_document_batch: int = 4):
        parsed = urlparse(base_url)
        if parsed.scheme != "http" or not parsed.hostname or parsed.path not in ("", "/"):
            raise ValueError("embedding_worker_must_use_loopback_http")
        try:
            is_loopback = ipaddress.ip_address(parsed.hostname).is_loopback
        except ValueError:
            is_loopback = parsed.hostname in {"localhost", "localhost.localdomain"}
        if not is_loopback or not 1 <= max_document_batch <= 4:
            raise ValueError("embedding_worker_must_use_loopback_http")
        self.base_url = base_url.rstrip("/")
        self.max_document_batch = max_document_batch
        self.version: str | None = None
        self.fingerprint_sha256: str | None = None
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=5.0)

    async def readiness(self) -> EmbeddingWorkerReadiness:
        try:
            response = await self._client.get("/health")
            response.raise_for_status()
            data = response.json()
            result = EmbeddingWorkerReadiness(
                ready=data.get("ready") is True,
                version=data.get("version"),
                fingerprint_sha256=data.get("fingerprint_sha256"),
                dimensions=data.get("dimensions"),
                detail_code=data.get("detail_code", "ready"),
                identity=data.get("identity") if isinstance(data.get("identity"), dict) else None,
            )
        except (httpx.HTTPError, ValueError, TypeError):
            return EmbeddingWorkerReadiness(False, None, None, None, "worker_unavailable")
        if result.ready:
            try:
                identity = EmbeddingIdentity(**(result.identity or {}))
                canonical = identity.canonical()
                fingerprint = identity.fingerprint
                if (
                    not isinstance(result.version, str)
                    or not re.fullmatch(r"[0-9a-f]{64}", result.fingerprint_sha256 or "")
                    or not hmac.compare_digest(fingerprint, result.fingerprint_sha256)
                    or result.dimensions != VECTOR_DIMENSIONS
                    or identity.dimensions != VECTOR_DIMENSIONS
                    or canonical["normalization"] != "l2"
                    or canonical["similarity_metric"] != "cosine"
                ):
                    raise ValueError("worker_identity_invalid")
            except (TypeError, ValueError):
                return EmbeddingWorkerReadiness(
                    False, result.version, result.fingerprint_sha256,
                    result.dimensions, "worker_identity_invalid", result.identity,
                )
            self.version = result.version
            self.fingerprint_sha256 = result.fingerprint_sha256
        return result

    async def embed_query(self, text: str, *, timeout_seconds: float) -> Sequence[float]:
        response = await self._client.post("/embed/query", json={"text": text}, timeout=timeout_seconds)
        response.raise_for_status()
        return response.json()["embedding"]

    async def embed_documents(
        self, texts: Sequence[str], *, timeout_seconds: float
    ) -> Sequence[Sequence[float]]:
        if not texts or len(texts) > self.max_document_batch:
            raise ValueError("embedding_document_batch_out_of_bounds")
        response = await self._client.post(
            "/embed/documents", json={"texts": list(texts)}, timeout=timeout_seconds
        )
        response.raise_for_status()
        return response.json()["embeddings"]

    async def close(self) -> None:
        await self._client.aclose()


@dataclass(frozen=True)
class EmbeddingVector:
    values: tuple[float, ...]

    @classmethod
    def validate(cls, values: Sequence[float], *, dimensions: int = VECTOR_DIMENSIONS):
        if len(values) != dimensions:
            raise ValueError("embedding_dimension_mismatch")
        vector = tuple(float(value) for value in values)
        if any(not math.isfinite(value) for value in vector):
            raise ValueError("embedding_non_finite")
        norm = math.sqrt(sum(value * value for value in vector))
        if not 0.999 <= norm <= 1.001:
            raise ValueError("embedding_not_l2_normalized")
        return cls(vector)


class MockEmbeddingProvider:
    """Test-only deterministic stub; production services must never construct it."""

    version = "mock-test-only"

    async def embed_query(self, text: str):
        raise RuntimeError("mock_embedding_provider_test_only")

    async def embed_documents(self, texts):
        raise RuntimeError("mock_embedding_provider_test_only")
