"""Admin knowledge library governance endpoints backed by live PostgreSQL RAG + persisted approvals."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.db.models import AppRuntimeSetting, utcnow
from shanaya_api.schemas.admin import (
    AdminKnowledgeApproveInput,
    AdminKnowledgeItem,
    AdminKnowledgeRightsReviewInput,
)

router = APIRouter()
APPROVALS_KEY = "knowledge_approvals"


async def _load_approvals(db) -> dict[str, dict[str, Any]]:
    row = await db.get(AppRuntimeSetting, APPROVALS_KEY)
    if row is None or not isinstance(row.value_json, dict):
        return {}
    return dict(row.value_json)


async def _save_approvals(db, approvals: dict[str, dict[str, Any]], admin_id) -> None:
    row = await db.get(AppRuntimeSetting, APPROVALS_KEY)
    if row is None:
        row = AppRuntimeSetting(key=APPROVALS_KEY, category="knowledge", is_secret=False)
        db.add(row)
    row.value_json = approvals
    row.updated_at = utcnow()
    row.updated_by_admin_id = admin_id


def _load_staged_eval_items(approvals: dict[str, dict[str, Any]]) -> list[AdminKnowledgeItem]:
    api_root = Path(__file__).resolve().parents[5]
    eval_dir = api_root / "tests" / "evaluation"
    pilot_path = eval_dir / "knowledge_pilot_v1.json"
    variants_path = eval_dir / "knowledge_variants_v1.json"
    batch2_path = eval_dir / "knowledge_batch2_drafts.json"

    items: list[AdminKnowledgeItem] = []

    def _apply_override(cid: str, default_state: str, default_approved: bool, default_rights: str):
        ov = approvals.get(cid, {})
        return (
            ov.get("approval_state", default_state),
            bool(ov.get("approved", default_approved)),
            ov.get("copyright_status", default_rights),
        )

    if pilot_path.exists():
        p_data = json.loads(pilot_path.read_text(encoding="utf-8"))
        for it in p_data.get("items", []):
            cid = it.get("content_id")
            content = it.get("content", "")
            a_state, is_app, c_status = _apply_override(
                cid,
                it.get("approval_state", "pending_editorial"),
                it.get("approved", False),
                it.get("copyright_status", "original_in_house_creative"),
            )
            items.append(
                AdminKnowledgeItem(
                    content_id=cid,
                    title=it.get("title"),
                    category=it.get("category"),
                    language=it.get("language"),
                    script="devanagari" if it.get("language") == "hi" else ("gujarati" if it.get("language") == "gu" else "latin"),
                    version=it.get("version", "1.1.0"),
                    approval_state=a_state,
                    approved=is_app,
                    copyright_status=c_status,
                    content_snippet=content[:160] + "..." if len(content) > 160 else content,
                    source_type="pilot_canonical",
                    word_count=len(content.split()),
                )
            )

    if variants_path.exists():
        v_data = json.loads(variants_path.read_text(encoding="utf-8"))
        for it in v_data.get("variants", []):
            cid = it.get("variant_id")
            content = it.get("content", "")
            a_state, is_app, c_status = _apply_override(
                cid,
                it.get("editorial_review_status", "pending_editorial"),
                it.get("approved", False),
                "human_authorial_adaptation",
            )
            items.append(
                AdminKnowledgeItem(
                    content_id=cid,
                    title=it.get("title"),
                    category="variant",
                    language=it.get("language"),
                    script=it.get("script"),
                    version="1.0.0",
                    approval_state=a_state,
                    approved=is_app,
                    copyright_status=c_status,
                    content_snippet=content[:160] + "..." if len(content) > 160 else content,
                    source_type="linked_script_variant",
                    word_count=len(content.split()),
                )
            )

    if batch2_path.exists():
        b_data = json.loads(batch2_path.read_text(encoding="utf-8"))
        for it in b_data.get("items", []):
            cid = it.get("content_id")
            content = it.get("content", "")
            a_state, is_app, c_status = _apply_override(
                cid,
                "draft_unapproved",
                False,
                it.get("copyright_status", "original_in_house_creative"),
            )
            items.append(
                AdminKnowledgeItem(
                    content_id=cid,
                    title=it.get("title"),
                    category=it.get("category"),
                    language=it.get("language"),
                    script="devanagari" if it.get("language") == "hi" else ("latin" if it.get("language") in ["hi-Latn", "en", "hinglish"] else "unknown"),
                    version=it.get("version", "1.0.0"),
                    approval_state=a_state,
                    approved=is_app,
                    copyright_status=c_status,
                    content_snippet=content[:160] + "..." if len(content) > 160 else content,
                    source_type="batch2_draft",
                    word_count=len(content.split()),
                )
            )

    return items


@router.get("/knowledge/items", response_model=list[AdminKnowledgeItem])
async def list_knowledge_items(request: Request, admin: AdminIdentity = Depends(require_admin("knowledge:read"))):
    items: list[AdminKnowledgeItem] = []
    seen_titles: set[str] = set()

    async with request.app.state.resources.sessions() as db:
        approvals = await _load_approvals(db)
        try:
            rows = (
                await db.execute(
                    text("""
                        SELECT DISTINCT ON (document_id)
                               document_id, source_title, language, category, content_type, chunk_content
                        FROM knowledge_published_chunks
                        ORDER BY document_id
                    """)
                )
            ).all()
            for r in rows:
                content = r.chunk_content or ""
                title = r.source_title or str(r.document_id)
                seen_titles.add(title.strip().lower())
                items.append(
                    AdminKnowledgeItem(
                        content_id=f"pg:{r.document_id}",
                        title=title,
                        category=r.category or "general",
                        language=r.language or "en",
                        script="devanagari" if r.language == "hi" else ("gujarati" if r.language == "gu" else "latin"),
                        version="published",
                        approval_state="published_in_rag",
                        approved=True,
                        copyright_status="approved",
                        content_snippet=content[:160] + "..." if len(content) > 160 else content,
                        source_type="pilot_canonical",
                        word_count=len(content.split()),
                    )
                )
        except Exception:
            pass

    for staged in _load_staged_eval_items(approvals):
        if staged.title.strip().lower() not in seen_titles:
            items.append(staged)

    return items


@router.post("/knowledge/items/{content_id}/review-rights")
async def review_knowledge_rights(
    request: Request,
    content_id: str,
    payload: AdminKnowledgeRightsReviewInput,
    admin: AdminIdentity = Depends(require_admin("knowledge:review")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        approvals = await _load_approvals(db)
        entry = dict(approvals.get(content_id, {}))
        entry["copyright_status"] = payload.rights_status
        approvals[content_id] = entry
        await _save_approvals(db, approvals, admin.admin_id)
        await log_admin_action(
            db, admin, "knowledge_rights_review", "knowledge_source", content_id,
            {"rights_status": payload.rights_status, "reason": payload.reason}, request
        )
    return {
        "status": "reviewed",
        "content_id": content_id,
        "rights_status": payload.rights_status,
        "reviewer": admin.email,
    }


@router.post("/knowledge/items/{content_id}/approve")
async def approve_knowledge_item(
    request: Request,
    content_id: str,
    payload: AdminKnowledgeApproveInput,
    admin: AdminIdentity = Depends(require_admin("knowledge:approve")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        approvals = await _load_approvals(db)
        entry = dict(approvals.get(content_id, {}))
        entry["approved"] = True
        entry["approval_state"] = "approved_for_staging"
        entry["copyright_status"] = entry.get("copyright_status", "approved")
        approvals[content_id] = entry
        await _save_approvals(db, approvals, admin.admin_id)
        await log_admin_action(
            db, admin, "knowledge_approve", "knowledge_document", content_id,
            {"notes": payload.notes, "approval_state": "approved_for_staging"}, request
        )
    return {
        "status": "approved_staged",
        "content_id": content_id,
        "approval_state": "approved_for_staging",
        "notes": payload.notes,
        "approved_by": admin.email,
    }


@router.post("/knowledge/approve-all")
async def approve_all_pending_knowledge(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("knowledge:approve")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        approvals = await _load_approvals(db)
        staged = _load_staged_eval_items(approvals)
        count = 0
        for item in staged:
            if not item.approved:
                approvals[item.content_id] = {
                    "approved": True,
                    "approval_state": "approved_for_staging",
                    "copyright_status": "approved",
                }
                count += 1
        await _save_approvals(db, approvals, admin.admin_id)
        await log_admin_action(
            db, admin, "knowledge_approve_all", "knowledge_document", "all_pending",
            {"approved_count": count}, request
        )
    return {"status": "ok", "approved_count": count}
