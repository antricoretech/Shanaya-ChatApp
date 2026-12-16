"""Admin consumer user management endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    Conversation,
    MediaFavorite,
    MediaUnlock,
    MembershipSubscription,
    User,
    utcnow,
)
from shanaya_api.schemas.admin import (
    AdminUserActionInput,
    ConsumerUserDetail,
    ConsumerUserSummary,
)

router = APIRouter()


@router.get("/users", response_model=list[ConsumerUserSummary])
async def list_users(
    request: Request,
    search: str | None = None,
    status: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        query = select(User).order_by(User.created_at.desc())
        if status:
            query = query.where(User.status == status)
        if search:
            s = f"%{search.strip().lower()}%"
            query = query.where(User.email_normalized.ilike(s) | User.display_name.ilike(s))

        users = (await db.execute(query.limit(limit).offset(offset))).scalars().all()

        results = []
        for u in users:
            sub = (await db.scalar(
                select(MembershipSubscription.plan_code)
                .where(MembershipSubscription.user_id == u.id, MembershipSubscription.status == "active")
            ))
            results.append(
                ConsumerUserSummary(
                    id=u.id,
                    email=u.email,
                    display_name=u.display_name,
                    status=u.status,
                    email_verified_at=u.email_verified_at,
                    membership_tier="Premium Plus" if sub == "premium_plus" else ("Premium" if sub == "premium" else "Free"),
                    created_at=u.created_at,
                    updated_at=u.updated_at,
                )
            )
        return results


@router.get("/users/{user_id}", response_model=ConsumerUserDetail)
async def get_user_detail(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        conv_count = (await db.scalar(select(func.count(Conversation.id)).where(Conversation.owner_id == user_id))) or 0
        fav_count = (await db.scalar(select(func.count(MediaFavorite.id)).where(MediaFavorite.owner_id == user_id))) or 0
        unlock_count = (await db.scalar(select(func.count(MediaUnlock.id)).where(MediaUnlock.owner_id == user_id))) or 0

        sub = (await db.scalar(
            select(MembershipSubscription.plan_code)
            .where(MembershipSubscription.user_id == user_id, MembershipSubscription.status == "active")
        ))

        return ConsumerUserDetail(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            status=user.status,
            email_verified_at=user.email_verified_at,
            membership_tier="Premium Plus" if sub == "premium_plus" else ("Premium" if sub == "premium" else "Free"),
            created_at=user.created_at,
            updated_at=user.updated_at,
            conversation_count=conv_count,
            favorite_count=fav_count,
            unlocked_media_count=unlock_count,
            deletion_requested_at=user.deletion_requested_at,
        )


@router.post("/users/{user_id}/suspend")
async def suspend_user(
    request: Request,
    user_id: UUID,
    payload: AdminUserActionInput,
    admin: AdminIdentity = Depends(require_admin("users:suspend")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        user.status = "deactivated"
        user.updated_at = now

        await log_admin_action(
            db, admin, "user_suspend", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request
        )
    return {"status": "suspended", "user_id": str(user_id)}


@router.post("/users/{user_id}/restore")
async def restore_user(
    request: Request,
    user_id: UUID,
    payload: AdminUserActionInput,
    admin: AdminIdentity = Depends(require_admin("users:restore")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        user.status = "active"
        user.updated_at = now

        await log_admin_action(
            db, admin, "user_restore", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request
        )
    return {"status": "restored", "user_id": str(user_id)}
