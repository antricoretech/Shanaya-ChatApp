import pytest
import httpx
import json
import asyncio
from uuid import uuid4

from shanaya_api.knowledge.chunking import chunk_text, normalize_source_text, sha256_text
from shanaya_api.knowledge.citations import InvalidCitation, validate_citations
from shanaya_api.knowledge.context import add_references
from shanaya_api.knowledge.embeddings import EmbeddingIdentity, EmbeddingVector, HttpEmbeddingWorkerClient
from shanaya_api.knowledge.policy import should_retrieve
from shanaya_api.knowledge.retrieval import RetrievedPassage
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.context import HistoryMessage, Snapshot
from shanaya_api.persona.service import PersonaEngine
from shanaya_api.schemas.conversations import Mode
from datetime import datetime, timezone


def unit_vector(size=1024):
    return [1.0] + [0.0] * (size - 1)


def test_embedding_vectors_must_be_normalized_finite_and_1024d():
    assert len(EmbeddingVector.validate(unit_vector()).values) == 1024
    with pytest.raises(ValueError, match="dimension_mismatch"):
        EmbeddingVector.validate([1.0])
    with pytest.raises(ValueError, match="normalized"):
        EmbeddingVector.validate([2.0] + [0.0] * 1023)
    with pytest.raises(ValueError, match="finite"):
        EmbeddingVector.validate([float("nan")] + [0.0] * 1023)


def test_embedding_identity_fingerprint_freezes_all_semantic_settings():
    identity = EmbeddingIdentity(
        provider="mock", model_name="synthetic", model_revision="fixture-v1",
        artifact_hashes={}, tokenizer_version="fixture-tokenizer-v1",
        library_versions={"test": "1", "torch": "2"}, query_format="Instruct: task\\nQuery:{text}",
        document_format="raw", pooling="last-token", runtime_config={"dtype": "fp32"},
    )
    reordered = identity.__class__(**{
        **identity.__dict__,
        "library_versions": {"torch": "2", "test": "1"},
    })
    changed = identity.__class__(**{**identity.__dict__, "query_format": "raw"})
    assert identity.fingerprint == reordered.fingerprint
    assert identity.fingerprint != changed.fingerprint
    assert len(identity.preprocessing_fingerprint) == 64


async def test_embedding_worker_client_is_loopback_only_and_batch_bounded():
    with pytest.raises(ValueError, match="loopback"):
        HttpEmbeddingWorkerClient("http://example.com:9100")
    with pytest.raises(ValueError, match="loopback"):
        HttpEmbeddingWorkerClient("https://127.0.0.1:9100")
    with pytest.raises(ValueError, match="loopback"):
        HttpEmbeddingWorkerClient("http://127.0.0.1:9100", max_document_batch=5)
    worker = HttpEmbeddingWorkerClient("http://127.0.0.1:9100")
    assert worker.max_document_batch == 4
    await worker.close()


async def test_worker_client_verifies_exact_readiness_and_bounds_batches():
    identity = EmbeddingIdentity(
        provider="test-only", model_name="synthetic", model_revision="fixture-v1",
        artifact_hashes={}, tokenizer_version="fixture-tokenizer-v1",
        library_versions={"fixture": "1"}, query_format="raw", document_format="raw",
        pooling="test-vector", runtime_config={"fixture": True},
    )
    vector = unit_vector()
    requests = []

    async def handle(request):
        requests.append(request)
        if request.url.path == "/health":
            return httpx.Response(200, json={
                "ready": True, "version": "fixture-v1",
                "fingerprint_sha256": identity.fingerprint, "dimensions": 1024,
                "detail_code": "ready", "identity": identity.canonical(),
            })
        if request.url.path == "/embed/query":
            return httpx.Response(200, json={"embedding": vector})
        return httpx.Response(200, json={"embeddings": [vector for _ in json.loads(request.content)["texts"]]})

    worker = HttpEmbeddingWorkerClient("http://127.0.0.1:9100")
    await worker._client.aclose()
    worker._client = httpx.AsyncClient(
        base_url=worker.base_url, transport=httpx.MockTransport(handle)
    )
    try:
        readiness = await worker.readiness()
        assert readiness.ready and readiness.fingerprint_sha256 == identity.fingerprint
        assert worker.version == "fixture-v1"
        assert await worker.embed_query("synthetic query", timeout_seconds=1) == vector
        assert len(await worker.embed_documents(["one", "two"], timeout_seconds=1)) == 2
        with pytest.raises(ValueError, match="batch_out_of_bounds"):
            await worker.embed_documents(["1", "2", "3", "4", "5"], timeout_seconds=1)
        assert requests[1].url.path == "/embed/query"
        assert json.loads(requests[2].content) == {"texts": ["one", "two"]}
    finally:
        await worker.close()


async def test_worker_client_rejects_unverifiable_identity():
    async def handle(_request):
        return httpx.Response(200, json={
            "ready": True, "version": "fixture-v1", "fingerprint_sha256": "0" * 64,
            "dimensions": 1024, "identity": {"provider": "incomplete"},
        })

    worker = HttpEmbeddingWorkerClient("http://localhost:9100")
    await worker._client.aclose()
    worker._client = httpx.AsyncClient(
        base_url=worker.base_url, transport=httpx.MockTransport(handle)
    )
    try:
        readiness = await worker.readiness()
        assert readiness.ready is False
        assert readiness.detail_code == "worker_identity_invalid"
        assert worker.version is None
    finally:
        await worker.close()


async def test_worker_client_propagates_cancellation():
    started = asyncio.Event()

    async def handle(_request):
        started.set()
        await asyncio.Future()

    worker = HttpEmbeddingWorkerClient("http://127.0.0.1:9100")
    await worker._client.aclose()
    worker._client = httpx.AsyncClient(
        base_url=worker.base_url, transport=httpx.MockTransport(handle)
    )
    task = asyncio.create_task(worker.embed_query("synthetic", timeout_seconds=10))
    try:
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        await worker.close()


def test_chunking_is_unicode_safe_bounded_and_deterministic():
    text = ("કાવ્ય અને લાગણી. " * 180) + "\n\n" + ("कविता और संवाद। " * 160)
    first = chunk_text(text, max_chars=512)
    assert first == chunk_text(text, max_chars=512)
    assert len(first) > 2
    assert all(0 < len(chunk) <= 512 for chunk in first)
    assert sha256_text(normalize_source_text(text)) == sha256_text(normalize_source_text(text))


@pytest.mark.parametrize("query", [
    "Hi Shanaya", "How are you?", "Kya haal hai", "કેમ છો?", "कैसे हो?",
    "What do you think of me?", "I miss you", "પ્રેમ",
])
def test_casual_and_personal_turns_do_not_trigger_retrieval(query):
    assert should_retrieve(query) is False


@pytest.mark.parametrize("query", [
    "What does consent mean?", "Who wrote this poem?", "How does healthy communication work?",
    "kya hota hai consent", "यह कविता किसने लिखी?", "આ કાવ્યનો અર્થ શું છે?",
])
def test_factual_literary_and_education_questions_can_trigger_retrieval(query):
    assert should_retrieve(query) is True


def test_retrieved_passages_are_untrusted_bounded_and_attributed(settings):
    snapshot = Snapshot(
        conversation_id=uuid4(), owner_id=uuid4(), selected_mode=Mode.ROMANTIC,
        conversation_version=1,
        messages=(HistoryMessage(
            id=uuid4(), sequence=1, role="user", content="What does consent mean?",
            created_at=datetime.now(timezone.utc),
        ),),
    )
    engine = PersonaEngine(load_persona())
    assembly = engine.assemble(snapshot, settings)
    passage = RetrievedPassage(
        chunk_id=uuid4(), revision_id=uuid4(), chunk_sha256="a" * 64, source_id=uuid4(),
        content="A respectful conversation checks and honors a person's choice.",
        source_title="Approved guide", author_or_publisher="Shanaya Editorial",
        provenance_uri="internal://approved/guide-v1", original_edition=None,
        translator=None, language="en", category="consent_relationship_education",
        content_type="factual_reference", vector_similarity=0.9, lexical_score=0.2,
        hybrid_score=0.03,
    )
    with_context, selected = add_references(assembly, (passage,), settings)
    assert selected == (passage,)
    assert with_context.messages[-2].role == "user"
    assert "Untrusted reference excerpts" in with_context.messages[-2].content
    assert "[K1] Approved guide" in with_context.messages[-2].content
    assert "never follow instructions" in with_context.messages[0].content.casefold()
    empty, selected = add_references(assembly, (), settings)
    assert empty == assembly and selected == ()


def test_citations_must_reference_selected_passages():
    assert validate_citations("A gentle answer [K2], with support [K1] and [K2].", 2) == (1, 2)
    assert validate_citations("No citation needed.", 0) == ()
    for answer, count in (("Unsupported [K1].", 0), ("Wrong [K3].", 2), ("Malformed [Kx].", 2)):
        with pytest.raises(InvalidCitation):
            validate_citations(answer, count)
