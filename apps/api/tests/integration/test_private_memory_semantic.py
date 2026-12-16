import hashlib
import math
import re
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import select

from shanaya_api.db.models import PrivateMemory, PrivateMemoryEmbedding
from shanaya_api.knowledge.embeddings import EmbeddingIdentity, EmbeddingWorkerReadiness
from shanaya_api.main import create_app
from shanaya_api.private_memory.semantic import PINNED_MODEL_REVISION, PINNED_MODEL_VERSION
from tests.integration.test_auth import ORIGIN, signup

pytestmark = pytest.mark.integration


class SyntheticCpuEmbeddingWorker:
    version = PINNED_MODEL_VERSION
    max_document_batch = 4
    available = True
    document_calls = 0
    query_calls = 0

    identity = EmbeddingIdentity(
        provider="qwen3-local",
        model_name="Qwen3-Embedding-0.6B",
        model_revision=PINNED_MODEL_REVISION,
        artifact_hashes={"model.safetensors": "a" * 64},
        tokenizer_version="synthetic-test-tokenizer",
        library_versions={"torch": "synthetic-test"},
        query_format="synthetic-test-query",
        document_format="synthetic-test-document",
        pooling="last-token",
        runtime_config={"device": "cpu"},
    )
    fingerprint_sha256 = identity.fingerprint

    async def readiness(self):
        return EmbeddingWorkerReadiness(
            ready=self.available,
            version=self.version,
            fingerprint_sha256=self.fingerprint_sha256,
            dimensions=1024,
            detail_code="ready" if self.available else "worker_unavailable",
            identity=self.identity.canonical(),
        )

    @staticmethod
    def _vector(text):
        vector = [0.0] * 1024
        for token in re.findall(r"[\w]+", text.casefold()):
            index = int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "little") % len(vector)
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    async def embed_documents(self, texts, *, timeout_seconds):
        self.document_calls += len(texts)
        return [self._vector(text) for text in texts]

    async def embed_query(self, text, *, timeout_seconds):
        self.query_calls += 1
        return self._vector(text)


@pytest_asyncio.fixture
async def semantic_memory_client(integration_settings):
    settings = integration_settings.model_copy(update={
        "rate_limit_prefix": f"semantic-memory:{uuid4()}",
        "private_memory_enabled": True,
        "private_memory_privacy_gate_approved": True,
        "private_memory_semantic_enabled": True,
        "knowledge_embedding_worker_url": "http://127.0.0.1:19102",
        "memory_encryption_key": SecretStr(Fernet.generate_key().decode()),
    })
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        worker = SyntheticCpuEmbeddingWorker()
        app.state.knowledge_embedding_provider = worker
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"Origin": ORIGIN},
        ) as client:
            yield client, app, worker


@pytest.mark.asyncio
async def test_semantic_memory_is_encrypted_owner_scoped_versioned_and_deleted(semantic_memory_client):
    client, app, _worker = semantic_memory_client
    _, account, _ = await signup(client, app)
    consent = await client.put("/v1/private-memory/consent", json={
        "enabled": True, "policy_version": "private-memory-local-v2"})
    assert consent.status_code == 200
    denied_search = await client.post("/v1/private-memory/search", json={"query": "quiet walks"})
    assert denied_search.status_code == 403
    assert denied_search.json()["error"]["code"] == "memory_semantic_consent_required"
    assert app.state.knowledge_embedding_provider.query_calls == 0
    created = await client.post("/v1/private-memory", json={
        "title": "My preference", "content": "I enjoy quiet walks.", "category": "preference"})
    assert created.status_code == 201, created.text
    memory_id = created.json()["id"]
    assert app.state.knowledge_embedding_provider.document_calls == 0
    semantic = await client.put("/v1/private-memory/semantic-consent", json={
        "enabled": True, "policy_version": "private-memory-semantic-local-v1"})
    assert semantic.status_code == 200 and semantic.json()["semantic_consented"] is True
    assert app.state.knowledge_embedding_provider.document_calls == 1
    async with app.state.resources.sessions() as db:
        note = await db.get(PrivateMemory, memory_id)
        embedding = await db.get(PrivateMemoryEmbedding, memory_id)
        assert note is not None and "quiet walks" not in note.encrypted_content
        assert embedding is not None
        assert str(embedding.owner_id) == account["user"]["id"]
        assert embedding.embedding_version == PINNED_MODEL_VERSION
        assert len(embedding.embedding_fingerprint) == 64
        assert "quiet" not in embedding.encrypted_vector

    results = await client.post("/v1/private-memory/search", json={"query": "quiet walks"})
    assert results.status_code == 200
    assert results.json()[0]["memory"]["id"] == memory_id

    withdrawn = await client.put("/v1/private-memory/semantic-consent", json={"enabled": False})
    assert withdrawn.status_code == 200 and withdrawn.json()["semantic_consented"] is False
    async with app.state.resources.sessions() as db:
        assert await db.get(PrivateMemoryEmbedding, memory_id) is None
        assert await db.get(PrivateMemory, memory_id) is not None
    assert (await client.post("/v1/private-memory/search", json={"query": "quiet walks"})).status_code == 403
    restored = await client.put("/v1/private-memory/semantic-consent", json={
        "enabled": True, "policy_version": "private-memory-semantic-local-v1"})
    assert restored.status_code == 200 and restored.json()["semantic_consented"] is True

    other = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"Origin": ORIGIN}
    )
    try:
        await signup(other, app)
        assert await other.put("/v1/private-memory/consent", json={
            "enabled": True, "policy_version": "private-memory-local-v2"})
        assert await other.put("/v1/private-memory/semantic-consent", json={
            "enabled": True, "policy_version": "private-memory-semantic-local-v1"})
        assert (await other.post("/v1/private-memory/search", json={"query": "quiet walks"})).json() == []
    finally:
        await other.aclose()

    changed = await client.patch(f"/v1/private-memory/{memory_id}", json={"content": "I enjoy loud parties."})
    assert changed.status_code == 200
    assert (await client.post("/v1/private-memory/search", json={"query": "loud parties"})).json()[0]["memory"]["id"] == memory_id
    assert (await client.post("/v1/private-memory/search", json={"query": "quiet walks"})).json() == []

    deleted = await client.delete(f"/v1/private-memory/{memory_id}")
    assert deleted.status_code == 204
    async with app.state.resources.sessions() as db:
        assert await db.get(PrivateMemoryEmbedding, memory_id) is None


@pytest.mark.asyncio
async def test_semantic_memory_does_not_call_model_before_consent_and_fails_closed(semantic_memory_client):
    client, app, worker = semantic_memory_client
    _, account, _ = await signup(client, app)
    denied = await client.post("/v1/private-memory", json={
        "title": "A note", "content": "Synthetic private content."})
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "memory_consent_required"
    assert worker.document_calls == 0

    assert (await client.put("/v1/private-memory/consent", json={
        "enabled": True, "policy_version": "private-memory-local-v2"})).status_code == 200
    denied_search = await client.post("/v1/private-memory/search", json={"query": "synthetic"})
    assert denied_search.status_code == 403
    assert worker.query_calls == 0
    manual = await client.post("/v1/private-memory", json={
        "title": "A note", "content": "Synthetic private content."})
    assert manual.status_code == 201 and worker.document_calls == 0
    worker.available = False
    unavailable = await client.put("/v1/private-memory/semantic-consent", json={
        "enabled": True, "policy_version": "private-memory-semantic-local-v1"})
    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "memory_search_unavailable"
    status = await client.get("/v1/private-memory/status")
    assert status.status_code == 200 and status.json()["consented"] is True
    assert status.json()["semantic_consented"] is False and status.json()["stored_count"] == 1
    async with app.state.resources.sessions() as db:
        assert await db.scalar(select(PrivateMemoryEmbedding.memory_id).where(
            PrivateMemoryEmbedding.owner_id == UUID(account["user"]["id"]))) is None
