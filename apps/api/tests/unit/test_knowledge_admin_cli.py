from argparse import Namespace
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "knowledge_admin.py"
SPEC = importlib.util.spec_from_file_location("shanaya_knowledge_admin_cli", SCRIPT)
assert SPEC and SPEC.loader
admin = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(admin)


class ScalarResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class Session:
    def __init__(self, rows):
        self.rows = rows
        self.query = None

    async def scalars(self, query):
        self.query = query
        return ScalarResult(self.rows)


@pytest.mark.asyncio
async def test_source_listing_exposes_review_state_but_not_rights_evidence():
    row = SimpleNamespace(
        id=uuid4(), title="Synthetic literary source", rights_status="proposed",
        commercial_reuse_allowed=False, embedding_allowed=False, retrieval_allowed=False,
        translation_rights_status="unknown", rights_reviewed_at=None,
        next_review_at=None, provenance_uri="internal://private/provenance",
        license_evidence_uri="internal://private/evidence",
    )
    result = await admin.dispatch(Session([row]), Namespace(command="list-sources", limit=20))
    assert result == [{
        "source_id": str(row.id), "title": row.title, "rights_status": "proposed",
        "commercial_use": False, "embedding": False, "retrieval": False,
        "translation_rights": "unknown", "rights_reviewed_at": None, "next_review_at": None,
    }]
    assert "evidence" not in str(result)


@pytest.mark.asyncio
async def test_document_listing_omits_document_body():
    source_id, doc_id, revision_id = uuid4(), uuid4(), uuid4()
    row = SimpleNamespace(
        id=doc_id, source_id=source_id, title="Synthetic document", language="en",
        status="draft", active_revision_id=revision_id,
        body_text="private source text must never appear in a status listing",
    )
    result = await admin.dispatch(
        Session([row]), Namespace(command="list-documents", source_id=source_id, limit=10)
    )
    assert result == [{
        "document_id": str(doc_id), "source_id": str(source_id), "title": row.title,
        "language": "en", "status": "draft", "active_revision_id": str(revision_id),
    }]
    assert "private source text" not in str(result)


@pytest.mark.asyncio
async def test_job_listing_is_bounded_and_omits_lease_tokens_and_payloads():
    job_id, document_id, revision_id, embedding_id = uuid4(), uuid4(), uuid4(), uuid4()
    row = SimpleNamespace(
        id=job_id, document_id=document_id, revision_id=revision_id,
        embedding_version_id=embedding_id, stage="embedding", status="failed",
        attempts=2, safe_error_code="embedding_worker_unavailable", worker_id="local-worker",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
        lease_token=uuid4(), source_text="sensitive source text",
    )
    session = Session([row])
    result = await admin.dispatch(session, Namespace(command="list-jobs", status="failed", limit=25))
    assert result[0]["job_id"] == str(job_id)
    assert result[0]["safe_error_code"] == "embedding_worker_unavailable"
    assert "lease_token" not in str(result)
    assert "sensitive source text" not in str(result)
    assert "knowledge_ingestion_jobs.status" in str(session.query)


@pytest.mark.asyncio
async def test_knowledge_operator_refuses_production_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD=not-output\n")
    env_file.chmod(0o600)
    monkeypatch.setattr(admin, "load_settings", lambda: SimpleNamespace(environment=admin.Environment.PRODUCTION))
    args = Namespace(env_file=env_file)
    with pytest.raises(SystemExit, match="restricted to development and test"):
        await admin.run(args)
