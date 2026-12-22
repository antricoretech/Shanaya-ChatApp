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
        "subtitle": "A private Modern Romantic Noir world of fashion, Moments, and personal conversations.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 1,
        "sections": [
            {
                "heading": "1. The Experience",
                "paragraphs": [
                    "Shanaya is a private digital entertainment and lifestyle platform brought to you by Antricore Tech Ventures, built around Shanaya Mehra—a South Delhi resort-wear and fashion creative.",
                    "Every Moment, Discover story, and conversation is designed for privacy, warmth, and an elevated mobile-first experience.",
                ],
            }
        ],
    },
    {
        "slug": "terms",
        "title": "Terms and Conditions",
        "short_label": "Terms",
        "subtitle": "Governing access to Shanaya, digital credits, memberships, and interactive digital experiences.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 2,
        "sections": [
            {
                "heading": "1. Acceptance & Eligibility",
                "paragraphs": [
                    "By registering for or accessing Shanaya (\"the Platform\"), provided by Antricore Tech Ventures (\"we\", \"us\", or \"Company\"), you agree to be bound by these Terms and Conditions and all referenced policies.",
                    "You must be at least 18 years of age (or the age of legal majority in your jurisdiction, if higher) to create an account or access age-gated features.",
                ],
            },
            {
                "heading": "2. Nature of the Service",
                "paragraphs": [
                    "Shanaya is a private digital entertainment and interactive lifestyle platform featuring curated Moments, stories, and one-on-one conversations with Shanaya Mehra.",
                    "All experiences, replies, and media on the Platform are provided solely for private personal entertainment and carry no real-world advisory, medical, legal, or financial authority.",
                ],
            },
            {
                "heading": "3. Accounts, Security & Acceptable Use",
                "paragraphs": [
                    "You are responsible for safeguarding your login credentials and all activity under your account. Your conversations, saved Moments, and private memories are strictly isolated to your authenticated account.",
                    "You agree not to reverse-engineer, scrape, automate, bypass entitlement or rate-limit controls, share account access, or use the Platform for any unlawful, abusive, or non-consensual purpose.",
                ],
            },
            {
                "heading": "4. Digital Credits, Memberships & Intellectual Property",
                "paragraphs": [
                    "Purchased credits are prepaid digital usage units with no cash or monetary value outside the Platform and never expire while your account remains active. Subscription allowances renew or expire in accordance with your selected billing cycle.",
                    "All platform software, visual assets, editorial copy, and exclusive Moments remain the exclusive intellectual property of Antricore Tech Ventures and may not be redistributed or resold without prior written consent.",
                ],
            },
            {
                "heading": "5. Limitation of Liability & Governing Law",
                "paragraphs": [
                    "To the maximum extent permitted by applicable law, Antricore Tech Ventures shall not be liable for indirect, incidental, or consequential damages arising from your use of the Platform. Aggregate liability for any paid transaction shall not exceed the amount paid for that transaction.",
                    "These Terms are governed by the laws of India, without regard to conflict-of-law principles.",
                ],
            },
        ],
    },
    {
        "slug": "privacy",
        "title": "Privacy Policy",
        "short_label": "Privacy",
        "subtitle": "How Shanaya collects, isolates, protects, and lets you control your account data and private memories.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 3,
        "sections": [
            {
                "heading": "1. Information We Collect",
                "paragraphs": [
                    "We collect account registration details (such as email address, display name, and securely hashed password), session telemetry required for fraud prevention and security, and your in-app preferences.",
                    "Conversations, Image Requests, and saved Moments are stored in strictly isolated per-user records and are never shared with other users or published to public feeds.",
                ],
            },
            {
                "heading": "2. Optional Private Memory & Consent",
                "paragraphs": [
                    "Personalized memory features are optional and require your explicit consent. You may inspect, edit, disable, or permanently delete your saved memories at any time from your Profile settings.",
                ],
            },
            {
                "heading": "3. Payment & Financial Privacy",
                "paragraphs": [
                    "Payments are processed exclusively by authorized third-party payment gateways (such as Cashfree, Razorpay, or PayPal when enabled). Shanaya does not collect or store raw card numbers, UPI PINs, or banking credentials.",
                    "We retain only non-sensitive transaction metadata (order reference, gateway transaction ID, amount, currency, and settlement status) for receipts, entitlement fulfillment, and audit compliance.",
                ],
            },
            {
                "heading": "4. Data Retention, Security & Your Rights",
                "paragraphs": [
                    "We apply encryption in transit (TLS), encrypted memory storage, HTTP-only session cookies, and CSRF protections. You may request account export, correction, or deletion via our support channels.",
                ],
            },
        ],
    },
    {
        "slug": "refund-policy",
        "title": "Refund and Cancellation Policy",
        "short_label": "Refunds",
        "subtitle": "Clear rules for digital credit purchases, Moment unlocks, membership cancellations, and failed payments.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 4,
        "sections": [
            {
                "heading": "1. Digital Credits & Content Unlocks",
                "paragraphs": [
                    "Purchased credit packs, content bundles, and unlocked Moments are 100% digital goods fulfilled immediately upon verified payment settlement or credit debit. Once delivered, digital purchases are final and non-refundable except where required by applicable consumer law.",
                    "Reopening any previously unlocked Moment or content bundle never incurs a duplicate credit deduction.",
                ],
            },
            {
                "heading": "2. Membership Cancellations",
                "paragraphs": [
                    "You may cancel an active membership at any time from Membership -> Billing before the end of your current billing period. Cancellation takes effect at the end of the current period, and remaining plan benefits stay active until that date.",
                ],
            },
            {
                "heading": "3. Failed, Duplicate, or Disputed Charges",
                "paragraphs": [
                    "If a payment is declined, cancelled, or fails prior to gateway settlement, no credits or plan changes are applied. In the event of a verified duplicate debit or unfulfilled settlement, contact Billing Support with your Transaction ID for prompt reconciliation or refund.",
                ],
            },
        ],
    },
    {
        "slug": "digital-delivery",
        "title": "Digital Delivery Policy",
        "short_label": "Delivery",
        "subtitle": "How digital credits, membership entitlements, and media unlocks are fulfilled electronically.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": False,
        "sort_order": 5,
        "sections": [
            {
                "heading": "1. Electronic Fulfillment Only",
                "paragraphs": [
                    "All offerings on Shanaya are 100% digital. No physical merchandise is shipped, and no shipping charges apply.",
                    "Credits, membership entitlements, and content unlocks are provisioned directly to your authenticated account immediately upon server-side verification of payment settlement.",
                ],
            },
            {
                "heading": "2. Settlement Verification & Delays",
                "paragraphs": [
                    "If your bank or payment gateway takes additional time to confirm settlement, your order remains in a pending state until confirmation is received. Upon confirmation, entitlements appear automatically in your Credits & Wallet and Membership pages.",
                ],
            },
        ],
    },
    {
        "slug": "billing-policy",
        "title": "Billing and Subscription Policy",
        "short_label": "Billing",
        "subtitle": "Transparent pricing, free allowances, credit rates, and subscription billing cycles.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 6,
        "sections": [
            {
                "heading": "1. Transparent Pricing & Allowances",
                "paragraphs": [
                    "All prices, currencies, applicable taxes, and included allowances are presented clearly on the Purchase Review screen prior to checkout.",
                    "New accounts receive a complimentary starter message allowance once per account. Subsequent interactions, Image Requests, and paid Moments use active membership allowances or your non-expiring credit balance.",
                ],
            },
            {
                "heading": "2. Non-Completion Protection & Receipts",
                "paragraphs": [
                    "Failed turns that do not produce a completed response do not consume your free allowance or credits. Every settled transaction generates an auditable receipt with your gateway Transaction ID in Credits & Wallet -> Activity -> Payments.",
                ],
            },
        ],
    },
    {
        "slug": "community-guidelines",
        "title": "Community and Safety Guidelines",
        "short_label": "Safety",
        "subtitle": "Standards for respectful participation, 18+ eligibility, and platform safety.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 7,
        "sections": [
            {
                "heading": "1. Adult Eligibility & Consent",
                "paragraphs": [
                    "Shanaya is strictly limited to adults aged 18 and older. Optional mature preferences require explicit user opt-in and can be modified or withdrawn at any time in Profile.",
                ],
            },
            {
                "heading": "2. Prohibited Conduct",
                "paragraphs": [
                    "We enforce strict safety boundaries across all conversations and media. Any attempt to request illegal, non-consensual, abusive, harassing, or harmful content—or to abuse referral/promo systems—will result in immediate restriction or termination of access.",
                ],
            },
        ],
    },
    {
        "slug": "cookie-policy",
        "title": "Cookie Policy",
        "short_label": "Cookies",
        "subtitle": "Essential authentication, security, and preference storage used by Shanaya.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": False,
        "sort_order": 8,
        "sections": [
            {
                "heading": "1. Essential Session & Security Cookies",
                "paragraphs": [
                    "Shanaya uses strictly necessary HTTP-only session cookies and anti-CSRF tokens to maintain your authenticated session and protect account actions.",
                ],
            },
            {
                "heading": "2. Preference & Interface Storage",
                "paragraphs": [
                    "Display theme preferences (Noir or Ivory) and interface state may be stored locally in your browser and synchronized with your account preferences when signed in.",
                ],
            },
        ],
    },
    {
        "slug": "support",
        "title": "Contact and Grievance Support",
        "short_label": "Support",
        "subtitle": "Official channels for billing inquiries, account assistance, and grievance redressal.",
        "version": "v2.0",
        "effective_date": "2026-12-22",
        "operator": "Antricore Tech Ventures",
        "is_active": True,
        "show_in_footer": True,
        "sort_order": 9,
        "sections": [
            {
                "heading": "1. Billing & Account Support",
                "paragraphs": [
                    "For assistance with pending orders, payment receipts, credit reconciliations, or account access, please keep your gateway Transaction ID (available in Credits & Wallet -> Activity -> Payments) ready and reach out via our official support portal at https://antricore.in.",
                ],
            },
            {
                "heading": "2. Grievance Redressal",
                "paragraphs": [
                    "Formal privacy, content, or billing grievances are reviewed by Antricore Tech Ventures' designated Grievance Officer in accordance with applicable Indian IT and consumer protection regulations, with initial acknowledgment provided promptly.",
                ],
            },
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


@router.post("/sync-defaults")
async def sync_default_legal_policies(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("seo:write")),
):
    """Replace or initialize legal policies with the latest production templates."""
    items = [dict(item) for item in DEFAULT_LEGAL_POLICIES]
    async with request.app.state.resources.sessions() as db, db.begin():
        await _save_policies(db, items)
        await log_admin_action(db, admin, "legal_policies_synced", "legal_policy", "all", {"count": len(items)}, request)
    return {"items": items}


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
