"""Admin consumer user management endpoints."""
from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import delete, func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.auth.security import hash_password, normalize_email, validated_password
from shanaya_api.auth.sessions import revoke_all
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    Conversation,
    MediaFavorite,
    MediaUnlock,
    MembershipSubscription,
    User,
    UserPreferences,
    utcnow,
)
from shanaya_api.schemas.admin import (
    AdminUserActionInput,
    AdminUserCreateInput,
    AdminUserResetPasswordInput,
    AdminUserUpdateInput,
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
        prefs = await db.get(UserPreferences, user_id)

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
            language_preference=prefs.language_preference if prefs else "auto",
            default_conversation_mode=prefs.default_conversation_mode if prefs else "auto",
            release_notifications=prefs.release_notifications if prefs else False,
            adult_intimacy_opt_in=prefs.adult_intimacy_opt_in if prefs else False,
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


@router.post("/users", response_model=ConsumerUserSummary, status_code=201)
async def create_user(
    request: Request,
    payload: AdminUserCreateInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    normalized = normalize_email(payload.email)
    validated_password(payload.password, normalized)
    encoded = await hash_password(payload.password)
    display_name = payload.display_name.strip()
    if not display_name:
        raise ApiError(422, "invalid_display_name", "Display name cannot be blank.")
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        existing = await db.scalar(select(User).where(User.email_normalized == normalized))
        if existing:
            raise ApiError(409, "email_in_use", "A user with this email already exists.")
        user = User(
            email=str(payload.email),
            email_normalized=normalized,
            display_name=display_name,
            password_hash=encoded,
            status=payload.status,
            email_verified_at=now if payload.status == "active" else None,
            updated_at=now,
        )
        db.add(user)
        await db.flush()
        db.add(UserPreferences(user_id=user.id))
        db.add(MembershipSubscription(
            user_id=user.id,
            plan_code=payload.membership_tier,
            status="active",
            payment_status="not_required" if payload.membership_tier == "free" else "paid",
            current_period_start=now,
            current_period_end=now + timedelta(days=30),
            updated_at=now,
        ))
        await log_admin_action(
            db, admin, "user_create", "user", str(user.id),
            {"user_email": user.email, "membership_tier": payload.membership_tier, "status": payload.status}, request
        )
        return ConsumerUserSummary(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            status=user.status,
            email_verified_at=user.email_verified_at,
            membership_tier="Premium Plus" if payload.membership_tier == "premium_plus" else ("Premium" if payload.membership_tier == "premium" else "Free"),
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


@router.patch("/users/{user_id}", response_model=ConsumerUserSummary)
async def update_user(
    request: Request,
    user_id: UUID,
    payload: AdminUserUpdateInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")

        changes: dict[str, str] = {}
        if payload.email is not None:
            normalized = normalize_email(payload.email)
            if normalized != user.email_normalized:
                conflict = await db.scalar(select(User).where(User.email_normalized == normalized, User.id != user_id))
                if conflict:
                    raise ApiError(409, "email_in_use", "Another user already uses this email.")
                user.email = str(payload.email)
                user.email_normalized = normalized
                changes["email"] = user.email

        if payload.display_name is not None:
            clean_name = payload.display_name.strip()
            if not clean_name:
                raise ApiError(422, "invalid_display_name", "Display name cannot be blank.")
            user.display_name = clean_name
            changes["display_name"] = clean_name

        if payload.status is not None:
            user.status = payload.status
            if payload.status == "active" and user.email_verified_at is None:
                user.email_verified_at = now
            if payload.status == "deactivated":
                await revoke_all(db, user.id)
            changes["status"] = payload.status

        if payload.membership_tier is not None:
            sub = await db.scalar(select(MembershipSubscription).where(MembershipSubscription.user_id == user.id))
            if sub:
                sub.plan_code = payload.membership_tier
                sub.status = "active"
                sub.payment_status = "not_required" if payload.membership_tier == "free" else "paid"
                sub.updated_at = now
            else:
                db.add(MembershipSubscription(
                    user_id=user.id,
                    plan_code=payload.membership_tier,
                    status="active",
                    payment_status="not_required" if payload.membership_tier == "free" else "paid",
                    current_period_start=now,
                    current_period_end=now + timedelta(days=30),
                    updated_at=now,
                ))
            changes["membership_tier"] = payload.membership_tier

        if any(
            v is not None
            for v in (
                payload.language_preference,
                payload.default_conversation_mode,
                payload.release_notifications,
                payload.adult_intimacy_opt_in,
            )
        ):
            prefs = await db.get(UserPreferences, user.id)
            if prefs is None:
                prefs = UserPreferences(user_id=user.id)
                db.add(prefs)
            if payload.language_preference is not None:
                prefs.language_preference = payload.language_preference
                changes["language_preference"] = payload.language_preference
            if payload.default_conversation_mode is not None:
                prefs.default_conversation_mode = payload.default_conversation_mode
                changes["default_conversation_mode"] = payload.default_conversation_mode
            if payload.release_notifications is not None:
                prefs.release_notifications = payload.release_notifications
                changes["release_notifications"] = str(payload.release_notifications)
            if payload.adult_intimacy_opt_in is not None:
                prefs.adult_intimacy_opt_in = payload.adult_intimacy_opt_in
                if payload.adult_intimacy_opt_in and prefs.adult_intimacy_confirmed_at is None:
                    prefs.adult_intimacy_confirmed_at = now
                elif not payload.adult_intimacy_opt_in:
                    prefs.adult_intimacy_confirmed_at = None
                    if prefs.default_conversation_mode == "adult_intimacy":
                        prefs.default_conversation_mode = "auto"
                changes["adult_intimacy_opt_in"] = str(payload.adult_intimacy_opt_in)

        user.updated_at = now
        await log_admin_action(db, admin, "user_update", "user", str(user_id), changes, request)

        active_plan = await db.scalar(
            select(MembershipSubscription.plan_code)
            .where(MembershipSubscription.user_id == user.id, MembershipSubscription.status == "active")
        )
        return ConsumerUserSummary(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            status=user.status,
            email_verified_at=user.email_verified_at,
            membership_tier="Premium Plus" if active_plan == "premium_plus" else ("Premium" if active_plan == "premium" else "Free"),
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


@router.post("/users/{user_id}/activate")
async def activate_user(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        user.status = "active"
        if user.email_verified_at is None:
            user.email_verified_at = now
        user.updated_at = now
        await log_admin_action(db, admin, "user_activate", "user", str(user_id), {"user_email": user.email}, request)
    return {"status": "active", "user_id": str(user_id)}


@router.post("/users/{user_id}/reset-password")
async def admin_reset_user_password(
    request: Request,
    user_id: UUID,
    payload: AdminUserResetPasswordInput,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        validated_password(payload.new_password, user.email_normalized)
        user.password_hash = await hash_password(payload.new_password)
        user.credential_version += 1
        user.updated_at = now
        await revoke_all(db, user.id)
        await log_admin_action(
            db, admin, "user_password_reset", "user", str(user_id),
            {"reason": payload.reason, "user_email": user.email}, request
        )
    return {"status": "password_reset", "user_id": str(user_id)}


@router.delete("/users/{user_id}")
async def delete_user(
    request: Request,
    user_id: UUID,
    admin: AdminIdentity = Depends(require_admin("users:delete")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        user_email = user.email
        await revoke_all(db, user.id)
        await db.execute(delete(User).where(User.id == user_id))
        await log_admin_action(
            db, admin, "user_delete", "user", str(user_id),
            {"user_email": user_email}, request
        )
    return {"status": "deleted", "user_id": str(user_id)}
