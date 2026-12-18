"""Admin CRUD and public read endpoints for Legal & Policy pages (stored in AppRuntimeSetting)."""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AppRuntimeSetting, utcnow

LEGAL_SETTINGS_KEY = "legal_policies_v1"
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}[a-z0-9]$")

DEFAULT_LEGAL_POLICIES: list[dict[str, Any]] = [
    {
        "slug": "about",
        "title": "About Shanaya",
        "short_label": "About",
        "subtitle": "Learn more about Shanaya — your private world for fashion, Moments, and conversations.",
        "version": "v1.0",
        "effective_date": "2026-12-18",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 1,
        "sections": [
            {
                "heading": "1. Who We Are",
                "paragraphs": [
                    "Shanaya is a private digital entertainment and fashion-forward companion platform operated by Antricore Tech Ventures.",
                ],
            }
        ],
    },
    {
        "slug": "terms",
        "title": "Terms and Conditions",
        "short_label": "Terms",
        "subtitle": "Governing access to Shanaya App, digital credits, memberships, and interactive content.",
        "version": "v1.0",
        "effective_date": "2026-12-18",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 2,
        "sections": [
            {
                "heading": "1. Nature of the Service",
                "paragraphs": [
                    "Shanaya is a private digital entertainment and companion platform. You must be at least 18 years old to register or use age-gated features.",
                ],
            }
        ],
    },
    {
        "slug": "privacy",
        "title": "Privacy Policy",
        "short_label": "Privacy",
        "subtitle": "How Shanaya App handles account identity, private conversations, and optional memory.",
        "version": "v1.0",
        "effective_date": "2026-12-18",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 3,
        "sections": [
            {
                "heading": "1. Private Account Isolation",
                "paragraphs": [
                    "Your conversations, saved Moments, and private memories are strictly isolated to your authenticated account.",
                ],
            }
        ],
    },
    {
        "slug": "refund-policy",
        "title": "Refund and Cancellation Policy",
        "short_label": "Refunds",
        "subtitle": "How cancellations, failed charges, and digital refunds are handled.",
        "version": "v1.0",
        "effective_date": "2026-12-18",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 4,
        "sections": [
            {
                "heading": "1. Digital Credits & Failed Transactions",
                "paragraphs": [
                    "Purchased credits are non-refundable once granted. Duplicate or failed charges are automatically reconciled or refunded.",
                ],
            }
        ],
    },
    {
        "slug": "billing-policy",
        "title": "Billing and Subscription Policy",
        "short_label": "Billing",
        "subtitle": "Clear terms for membership cycles, pricing, and credit usage.",
        "version": "v1.0",
        "effective_date": "2026-12-18",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 5,
        "sections": [
            {
                "heading": "1. Transparent Pricing",
                "paragraphs": [
                    "All credit pack and membership prices are displayed before payment confirmation via Cashfree, Razorpay, or PayPal when enabled.",
                ],
            }
        ],
    },
    {
        "slug": "community-guidelines",
        "title": "Community and Safety Guidelines",
        "short_label": "Safety",
        "subtitle": "Standards for a safe, respectful, 18+ private space.",
        "version": "v1.0",
        "effective_date": "2026-12-18",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 6,
        "sections": [
            {
                "heading": "1. Eligibility & Respectful Use",
                "paragraphs": [
                    "Access is strictly restricted to adults 18 years and older. Abusive, illegal, or unauthorized behavior is prohibited.",
                ],
            }
        ],
    },
    {
        "slug": "support",
        "title": "Contact and Grievance Support",
        "short_label": "Support",
        "subtitle": "How to reach our team for billing, account, or grievance requests.",
        "version": "v1.0",
        "effective_date": "2026-12-18",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 7,
        "sections": [
            {
                "heading": "1. Reaching Support",
                "paragraphs": [
                    "For billing, refunds, or account help, reach out via our official support channels at https://antricore.in.",
                ],
            }
        ],
    },
]


class PolicySectionInput(BaseModel):
    heading: str = Field(min_length=1, max_length=200)
    paragraphs: list[str] = Field(min_length=1, max_length=40)


class LegalPolicyPayload(BaseModel):
    slug: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=140)
    short_label: str = Field(min_length=1, max_length=32)
    subtitle: str = Field(default="", max_length=400)
    version: str = Field(default="v1.0", max_length=32)
    effective_date: str = Field(default="2026-12-18", max_length=32)
    operator: str = Field(default="Antricore Tech Ventures", max_length=180)
    is_active: bool = True
    show_in_footer: bool = True
    sort_order: int = Field(default=10, ge=0, le=999)
    sections: list[PolicySectionInput] = Field(default_factory=list)


async def _load_policies(db: AsyncSession) -> list[dict[str, Any]]:
    row = await db.get(AppRuntimeSetting, LEGAL_SETTINGS_KEY)
    if row is None or not isinstance((row.value_json or {}).get("items"), list):
        return [dict(item) for item in DEFAULT_LEGAL_POLICIES]
    items = [dict(item) for item in row.value_json["items"] if isinstance(item, dict) and item.get("slug")]
    items.sort(key=lambda p: (int(p.get("sort_order", 100)), str(p.get("slug", ""))))
    return items


async def _save_policies(db: AsyncSession, items: list[dict[str, Any]]) -> None:
    items.sort(key=lambda p: (int(p.get("sort_order", 100)), str(p.get("slug", ""))))
    row = await db.get(AppRuntimeSetting, LEGAL_SETTINGS_KEY)
    now = utcnow()
    if row is None:
        db.add(
            AppRuntimeSetting(
                key=LEGAL_SETTINGS_KEY,
                category="legal",
                value_json={"items": items},
                is_secret=False,
                updated_at=now,
            )
        )
    else:
        row.value_json = {"items": items}
        row.updated_at = now


def _normalize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", raw.strip().lower()).strip("-")
    if not _SLUG_RE.match(slug):
        raise ApiError(400, "invalid_slug", "Slug must be 3-64 lowercase letters, numbers, or hyphens.")
    return slug


router = APIRouter(prefix="/legal-policies", tags=["Admin Legal & Policies"])
public_router = APIRouter(prefix="/legal-policies", tags=["Legal & Policies"])


@public_router.get("")
async def list_public_legal_policies(request: Request):
    async with request.app.state.resources.sessions() as db:
        items = await _load_policies(db)
        active = [p for p in items if p.get("is_active", True)]
        return {"items": active}


@public_router.get("/{slug}")
async def get_public_legal_policy(slug: str, request: Request):
    async with request.app.state.resources.sessions() as db:
        items = await _load_policies(db)
        for p in items:
            if p.get("slug") == slug and p.get("is_active", True):
                return p
    raise ApiError(404, "policy_not_found", "Policy document not found.")


@router.get("")
async def list_admin_legal_policies(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("seo:read")),
):
    async with request.app.state.resources.sessions() as db:
        items = await _load_policies(db)
        return {"items": items}


@router.post("", status_code=201)
async def create_legal_policy(
    body: LegalPolicyPayload,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("seo:write")),
):
    slug = _normalize_slug(body.slug)
    new_doc = body.model_dump()
    new_doc["slug"] = slug
    async with request.app.state.resources.sessions() as db, db.begin():
        items = await _load_policies(db)
        if any(p.get("slug") == slug for p in items):
            raise ApiError(409, "policy_exists", f"A policy with slug '{slug}' already exists.")
        items.append(new_doc)
        await _save_policies(db, items)
        await log_admin_action(db, admin, "legal_policy_created", "legal_policy", slug, {"title": new_doc["title"]}, request)
    return new_doc


@router.put("/{slug}")
async def update_legal_policy(
    slug: str,
    body: LegalPolicyPayload,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("seo:write")),
):
    target_slug = slug.strip().lower()
    updated_doc = body.model_dump()
    updated_doc["slug"] = target_slug
    async with request.app.state.resources.sessions() as db, db.begin():
        items = await _load_policies(db)
        idx = next((i for i, p in enumerate(items) if p.get("slug") == target_slug), None)
        if idx is None:
            raise ApiError(404, "policy_not_found", f"Policy '{target_slug}' not found.")
        items[idx] = updated_doc
        await _save_policies(db, items)
        await log_admin_action(
            db,
            admin,
            "legal_policy_updated",
            "legal_policy",
            target_slug,
            {"title": updated_doc["title"], "is_active": updated_doc["is_active"]},
            request,
        )
    return updated_doc


@router.delete("/{slug}")
async def delete_legal_policy(
    slug: str,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("seo:write")),
):
    target_slug = slug.strip().lower()
    async with request.app.state.resources.sessions() as db, db.begin():
        items = await _load_policies(db)
        remaining = [p for p in items if p.get("slug") != target_slug]
        if len(remaining) == len(items):
            raise ApiError(404, "policy_not_found", f"Policy '{target_slug}' not found.")
        await _save_policies(db, remaining)
        await log_admin_action(db, admin, "legal_policy_deleted", "legal_policy", target_slug, {}, request)
    return {"status": "deleted", "slug": target_slug}
