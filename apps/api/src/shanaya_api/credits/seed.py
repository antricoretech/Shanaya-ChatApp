"""Idempotent initial seed for Admin-editable Credit Packs and Subscription Plans."""
from __future__ import annotations

from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.db.models import CreditPack, SubscriptionPlan, utcnow

DEFAULT_CREDIT_PACKS = (
    {
        "name": "Spark Starter",
        "description": "Quick starter top-up for 50 credits — ideal for trying chats & portraits.",
        "credits": 50,
        "bonus_credits": 0,
        "price_minor": 4900,  # INR 49
        "currency": "INR",
        "sort_order": 1,
        "is_active": True,
    },
    {
        "name": "Rose Spark",
        "description": "100 credits + 15 bonus credits for late-night chats & candid selfies.",
        "credits": 100,
        "bonus_credits": 15,
        "price_minor": 9900,  # INR 99
        "currency": "INR",
        "sort_order": 2,
        "is_active": True,
    },
    {
        "name": "Velvet Romance",
        "description": "Most popular — 275 credits + 45 bonus credits for chats, selfies & Moments.",
        "credits": 275,
        "bonus_credits": 45,
        "price_minor": 24900,  # INR 249
        "currency": "INR",
        "sort_order": 3,
        "is_active": True,
    },
    {
        "name": "Midnight Desire",
        "description": "Best value — 600 credits + 100 bonus credits for heavy Image Requests & packs.",
        "credits": 600,
        "bonus_credits": 100,
        "price_minor": 49900,  # INR 499
        "currency": "INR",
        "sort_order": 4,
        "is_active": True,
    },
    {
        "name": "Sanctuary VIP",
        "description": "VIP collector pack — 1,200 credits + 300 bonus credits, never expires.",
        "credits": 1200,
        "bonus_credits": 300,
        "price_minor": 99900,  # INR 999
        "currency": "INR",
        "sort_order": 5,
        "is_active": True,
    },
)

DEFAULT_SUBSCRIPTION_PLANS = (
    {
        "code": "plus",
        "name": "Shanaya Plus",
        "description": "Daily conversations with monthly Image Requests, Moment unlocks, and rollover.",
        "price_minor": 19900,  # INR 199 / 30 days
        "currency": "INR",
        "billing_period_days": 30,
        "chat_messages_allowance": 300,
        "image_requests_allowance": 15,
        "moments_allowance": 5,
        "exclusive_content_access": False,
        "included_collections": [],
        "rollover_enabled": True,
        "rollover_cap": 50,
        "is_active": True,
        "sort_order": 1,
    },
    {
        "code": "premium",
        "name": "Premium",
        "description": "Most popular — 1,000 messages, 40 Image Requests, 20 Moments, and curated collections.",
        "price_minor": 39900,  # INR 399 / 30 days
        "currency": "INR",
        "billing_period_days": 30,
        "chat_messages_allowance": 1000,
        "image_requests_allowance": 40,
        "moments_allowance": 20,
        "exclusive_content_access": False,
        "included_collections": ["Shanaya's Looks", "Daily Moments"],
        "rollover_enabled": True,
        "rollover_cap": 150,
        "is_active": True,
        "sort_order": 2,
    },
    {
        "code": "premium_plus",
        "name": "Premium Plus",
        "description": "All-access Noir — 3,000 messages, 100 Image Requests, 60 Moments, and full exclusive access.",
        "price_minor": 79900,  # INR 799 / 30 days
        "currency": "INR",
        "billing_period_days": 30,
        "chat_messages_allowance": 3000,
        "image_requests_allowance": 100,
        "moments_allowance": 60,
        "exclusive_content_access": True,
        "included_collections": [],
        "rollover_enabled": True,
        "rollover_cap": 300,
        "is_active": True,
        "sort_order": 3,
    },
)


async def seed_default_packs_and_plans(db: AsyncSession) -> None:
    """Seed initial credit packs and subscription plans only when tables are empty.

    Once rows exist, Admin Panel edits, deactivations, or deletions are preserved.
    """
    now = utcnow()
    pack_count = await db.scalar(select(func.count()).select_from(CreditPack))
    if (pack_count or 0) == 0:
        for p in DEFAULT_CREDIT_PACKS:
            db.add(CreditPack(id=uuid4(), created_at=now, updated_at=now, **p))

    plan_count = await db.scalar(select(func.count()).select_from(SubscriptionPlan))
    if (plan_count or 0) == 0:
        for pl in DEFAULT_SUBSCRIPTION_PLANS:
            db.add(SubscriptionPlan(created_at=now, updated_at=now, **pl))

    await db.commit()
