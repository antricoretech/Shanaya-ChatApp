from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import func, select

from shanaya_api.auth.anti_abuse import canonicalize_email, extract_client_signals, is_disposable_email, record_security_event
from shanaya_api.auth.otp import create_otp_challenge, verify_and_consume_otp
from shanaya_api.auth.security import hash_password, normalize_email, random_token, token_digest, validated_password, verify_password
from shanaya_api.auth.sessions import authenticated, mutation, lock_identity, user_output, clear_cookie, revoke_all
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (AccountDeletionRequest, Acknowledgement, CatalogMedia,
    Conversation, Generation, MediaFavorite, MediaUnlock, MembershipEvent,
    MembershipSubscription, Message, Release, ReleaseInterest, ReleaseReminder,
    PrivateMemory, Session, User, UserPreferences, utcnow)
from shanaya_api.email.service import queue_transactional_email
from shanaya_api.membership.service import ensure_subscription, membership_output
from shanaya_api.private_memory.crypto import decrypt as decrypt_memory
from shanaya_api.schemas.accounts import (Accepted, AppearanceInput, AppearanceOutput, ChangeEmailConfirmInput,
    ChangeEmailRequestInput, ChangePasswordInput, DeletionStatusOutput, PreferencesOutput, ProfileInput,
    ProfileSummaryOutput, UserOutput)

router = APIRouter(prefix="/me", tags=["Account"])


@router.get("", response_model=UserOutput)
async def me(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        user = await db.get(User, identity.user_id)
        if user is None or user.status != "active":
            raise ApiError(401, "authentication_required", "Please sign in again.")
        return user_output(user)


@router.patch("", response_model=UserOutput)
async def edit(body: ProfileInput, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, request.app.state.settings)
        user.display_name, user.updated_at = body.display_name.strip() or "Friend", utcnow()
        return user_output(user)


@router.get("/summary", response_model=ProfileSummaryOutput)
async def summary(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, request.app.state.settings)
        conv_count = (await db.scalar(select(func.count(Conversation.id)).where(Conversation.owner_id == identity.user_id))) or 0
        fav_count = (await db.scalar(select(func.count(MediaFavorite.id)).where(MediaFavorite.owner_id == identity.user_id))) or 0
        unlock_count = (await db.scalar(select(func.count(MediaUnlock.id)).where(MediaUnlock.owner_id == identity.user_id))) or 0
        mem_count = (await db.scalar(select(func.count(PrivateMemory.id)).where(PrivateMemory.owner_id == identity.user_id))) or 0
        subscription = await ensure_subscription(db, identity.user_id, lock=False)
        mem_out = await membership_output(
            db, subscription, identity.user_id,
            request.app.state.settings.billing_simulator_enabled,
            request.app.state.plan_catalog,
        )
        return ProfileSummaryOutput(
            conversation_count=conv_count,
            favorite_count=fav_count,
            unlocked_media_count=unlock_count,
            private_memory_count=mem_count,
            membership_tier=mem_out.plan.name,
            photos_used=mem_out.usage.photos_used,
            photos_limit=mem_out.usage.photos_limit,
            videos_used=mem_out.usage.videos_used,
            videos_limit=mem_out.usage.videos_limit,
            member_since=user.created_at,
        )


@router.post("/password", response_model=Accepted)
async def change_password(body: ChangePasswordInput, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    ip_hash, device_hash = extract_client_signals(request, settings)
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, settings)
        matched = await verify_password(body.current_password.get_secret_value(), user.password_hash)
        if not matched:
            raise ApiError(401, "invalid_credentials", "Current password is incorrect.")
        new_raw = validated_password(body.new_password.get_secret_value(), user.email_normalized)
        user.password_hash = await hash_password(new_raw)
        user.credential_version += 1
        user.password_changed_at = now
        user.updated_at = now
        from sqlalchemy import delete
        await db.execute(delete(Session).where(Session.user_id == user.id, Session.id != identity.session_id))
        await record_security_event(
            db,
            user_id=user.id,
            event_type="password_changed",
            ip_hash=ip_hash,
            device_hash=device_hash,
            risk_delta=0,
        )
        await queue_transactional_email(
            db,
            settings,
            recipient=user.email,
            template_key="password_changed",
            variables={"display_name": user.display_name, "changed_at": now.strftime("%d %b %Y, %H:%M UTC")},
            user_id=user.id,
            deliver_immediately=True,
        )
    return Accepted(message="Password updated. Other sessions have been signed out.")


@router.post("/email/change/request", response_model=Accepted, status_code=202)
async def request_email_change(body: ChangeEmailRequestInput, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    new_norm = normalize_email(body.new_email)
    if getattr(settings, "block_disposable_emails", True) and is_disposable_email(
        new_norm, getattr(settings, "disposable_email_domains", "")
    ):
        raise ApiError(400, "disposable_email_blocked", "Temporary or disposable email addresses are not permitted.")
    ip_hash, _ = extract_client_signals(request, settings)
    expiry_minutes = max(1, int(settings.otp_expiry_seconds // 60))

    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, settings)
        if user.email_verified_at is None:
            raise ApiError(
                403,
                "email_verification_required",
                "Please verify your current email address before changing your registered email.",
            )
        if user.email_normalized == new_norm:
            raise ApiError(422, "same_email", "Enter a different email address.")
        matched = await verify_password(body.current_password.get_secret_value(), user.password_hash)
        if not matched:
            raise ApiError(401, "invalid_credentials", "Current password is incorrect.")
        existing = await db.scalar(select(User).where(User.email_normalized == new_norm))
        if existing and existing.id != user.id:
            raise ApiError(409, "email_in_use", "An account with this email already exists.")

        challenge, code = await create_otp_challenge(
            db,
            settings,
            email=str(body.new_email).strip(),
            purpose="email_change",
            user_id=user.id,
            session_id=identity.session_id,
            ip_hash=ip_hash,
            enforce_cooldown=True,
        )
        await queue_transactional_email(
            db,
            settings,
            recipient=str(body.new_email).strip(),
            template_key="email_change_otp",
            variables={
                "display_name": user.display_name,
                "otp_code": code,
                "expiry_minutes": str(expiry_minutes),
            },
            user_id=user.id,
            otp_challenge_id=challenge.id,
            expires_at=challenge.expires_at,
            dedupe_key=f"otp:{challenge.id}",
            deliver_immediately=True,
        )
    return Accepted(message="Verification code sent to your new email address.")


@router.post("/email/change/confirm", response_model=UserOutput)
async def confirm_email_change(body: ChangeEmailConfirmInput, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    new_norm = normalize_email(body.new_email)
    ip_hash, device_hash = extract_client_signals(request, settings)
    now = utcnow()

    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, settings)
        if user.email_verified_at is None:
            raise ApiError(
                403,
                "email_verification_required",
                "Please verify your current email address before changing your registered email.",
            )
        existing = await db.scalar(select(User).where(User.email_normalized == new_norm))
        if existing and existing.id != user.id:
            raise ApiError(409, "email_in_use", "An account with this email already exists.")

        await verify_and_consume_otp(
            db,
            settings,
            email=str(body.new_email).strip(),
            purpose="email_change",
            code=body.otp,
            session_id=identity.session_id,
            user_id=user.id,
        )
        old_email = user.email
        user.email = str(body.new_email).strip()
        user.email_normalized = new_norm
        user.canonical_email = canonicalize_email(new_norm)
        user.email_verified_at = now
        user.updated_at = now

        await record_security_event(
            db,
            user_id=user.id,
            event_type="email_changed",
            ip_hash=ip_hash,
            device_hash=device_hash,
            risk_delta=0,
            details={"new_email": user.email},
        )
        await queue_transactional_email(
            db,
            settings,
            recipient=old_email,
            template_key="email_changed",
            variables={"display_name": user.display_name, "new_email": user.email},
            user_id=user.id,
            deliver_immediately=True,
        )
        return user_output(user)


@router.get("/appearance", response_model=AppearanceOutput)
async def get_appearance(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        value = await db.get(UserPreferences, identity.user_id)
        if value and value.appearance_theme in ("atelier", "rose-midnight"):
            return AppearanceOutput(theme=value.appearance_theme, source="account")
        return AppearanceOutput(theme="atelier", source="default")


@router.patch("/appearance", response_model=AppearanceOutput)
async def update_appearance(body: AppearanceInput, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        value = await db.get(UserPreferences, identity.user_id)
        if value is None:
            value = UserPreferences(user_id=identity.user_id, appearance_theme=body.theme)
            db.add(value)
        else:
            value.appearance_theme = body.theme
        return AppearanceOutput(theme=body.theme, source="account")


@router.get("/preferences", response_model=PreferencesOutput)
async def preferences(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        value = await db.get(UserPreferences, identity.user_id)
        return PreferencesOutput(
            release_notifications=value.release_notifications if value else False,
            default_conversation_mode=value.default_conversation_mode if value else "auto",
            language_preference=value.language_preference if value else "auto",
            adult_intimacy_opt_in=value.adult_intimacy_opt_in if value else False,
            adult_intimacy_confirmed_at=value.adult_intimacy_confirmed_at if value else None,
        )


@router.patch("/preferences", response_model=PreferencesOutput)
async def edit_preferences(body: PreferencesOutput, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        value = await db.get(UserPreferences, identity.user_id)
        if value is None:
            value = UserPreferences(user_id=identity.user_id)
            db.add(value)
        if body.default_conversation_mode == "adult_intimacy" and not body.adult_intimacy_opt_in:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Adult Intimacy mode requires explicit opt-in confirmation in Profile settings.")
        value.release_notifications = body.release_notifications
        value.default_conversation_mode = body.default_conversation_mode
        value.language_preference = body.language_preference
        if body.adult_intimacy_opt_in and not value.adult_intimacy_opt_in:
            value.adult_intimacy_opt_in = True
            value.adult_intimacy_confirmed_at = utcnow()
            value.adult_intimacy_confirmed_version = request.app.state.settings.policy_version
        elif not body.adult_intimacy_opt_in and value.adult_intimacy_opt_in:
            value.adult_intimacy_opt_in = False
            value.adult_intimacy_confirmed_at = None
            value.adult_intimacy_confirmed_version = None
            if value.default_conversation_mode == "adult_intimacy":
                value.default_conversation_mode = "auto"
                body.default_conversation_mode = "auto"
        if not body.release_notifications:
            from sqlalchemy import delete
            await db.execute(delete(ReleaseReminder).where(ReleaseReminder.owner_id == identity.user_id))
        return PreferencesOutput(
            release_notifications=value.release_notifications,
            default_conversation_mode=value.default_conversation_mode,
            language_preference=value.language_preference,
            adult_intimacy_opt_in=value.adult_intimacy_opt_in,
            adult_intimacy_confirmed_at=value.adult_intimacy_confirmed_at,
        )


async def disable(request, response, identity, deletion):
    status_output = None
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, request.app.state.settings, recent=True)
        user.status = "deletion_pending" if deletion else "deactivated"
        user.updated_at = utcnow()
        if deletion:
            now = utcnow()
            user.deletion_requested_at = now
            raw_token = random_token()
            monitor = AccountDeletionRequest(
                user_id=user.id, token_digest=token_digest(raw_token), status="pending",
                requested_at=now, expires_at=now + timedelta(days=30))
            db.add(monitor)
            response.set_cookie(
                "shanaya_deletion_status", raw_token,
                max_age=30 * 24 * 60 * 60, httponly=True,
                secure=request.app.state.settings.secure_cookies,
                samesite="strict", path="/")
            response.headers["Cache-Control"] = "no-store"
            response.status_code = 202
            status_output = DeletionStatusOutput(status="pending", requested_at=now)
        await revoke_all(db, user.id)
    clear_cookie(response, request.app.state.settings)
    return status_output


@router.get("/export")
async def export_account(request: Request, identity=Depends(authenticated)):
    """Download the account's useful personal data; credentials are never exported."""
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, request.app.state.settings, recent=True)
        owner = user.id
        preferences = await db.get(UserPreferences, owner)
        acknowledgements = (await db.scalars(select(Acknowledgement).where(
            Acknowledgement.user_id == owner).order_by(Acknowledgement.created_at))).all()
        conversations = (await db.scalars(select(Conversation).where(
            Conversation.owner_id == owner).order_by(Conversation.created_at))).all()
        messages = (await db.scalars(select(Message).where(
            Message.owner_id == owner).order_by(Message.conversation_id, Message.sequence))).all()
        generations = (await db.scalars(select(Generation).where(
            Generation.owner_id == owner).order_by(Generation.created_at))).all()
        favorites = (await db.execute(select(MediaFavorite, CatalogMedia).join(
            CatalogMedia, CatalogMedia.id == MediaFavorite.media_id).where(
            MediaFavorite.owner_id == owner).order_by(MediaFavorite.created_at))).all()
        interests = (await db.scalars(select(ReleaseInterest).where(
            ReleaseInterest.owner_id == owner).order_by(ReleaseInterest.created_at))).all()
        reminders = (await db.execute(select(ReleaseReminder, Release).join(
            Release, Release.id == ReleaseReminder.release_id).where(
            ReleaseReminder.owner_id == owner).order_by(ReleaseReminder.created_at))).all()
        subscription = await db.get(MembershipSubscription, owner)
        membership_events = (await db.scalars(select(MembershipEvent).where(
            MembershipEvent.owner_id == owner).order_by(MembershipEvent.created_at))).all()
        unlocks = (await db.execute(select(MediaUnlock, CatalogMedia).join(
            CatalogMedia, CatalogMedia.id == MediaUnlock.media_id).where(
            MediaUnlock.owner_id == owner).order_by(MediaUnlock.created_at))).all()
        memories = (await db.scalars(select(PrivateMemory).where(
            PrivateMemory.owner_id == owner).order_by(PrivateMemory.created_at))).all()

        def fields(row, names):
            return {name: getattr(row, name) for name in names}

        payload = {
            "format": "shanaya-account-export-v1",
            "exported_at": utcnow(),
            "account": fields(user, ("id", "email", "display_name", "email_verified_at", "created_at", "status")),
            "preferences": fields(preferences, ("release_notifications", "default_conversation_mode", "language_preference",
                "private_memory_enabled", "private_memory_consent_at", "private_memory_consent_version",
                "private_memory_semantic_enabled", "private_memory_semantic_consent_at",
                "private_memory_semantic_consent_version")) if preferences else {
                "release_notifications": False, "default_conversation_mode": "auto", "language_preference": "auto",
                "private_memory_enabled": False, "private_memory_consent_at": None, "private_memory_consent_version": None,
                "private_memory_semantic_enabled": False, "private_memory_semantic_consent_at": None,
                "private_memory_semantic_consent_version": None},
            "acknowledgements": [fields(row, ("kind", "version", "method", "created_at")) for row in acknowledgements],
            "conversations": [fields(row, ("id", "title", "mode", "created_at", "updated_at", "archived_at")) for row in conversations],
            "messages": [fields(row, ("conversation_id", "sequence", "role", "content", "created_at")) for row in messages],
            "generation_history": [fields(row, ("conversation_id", "status", "selected_mode", "effective_style", "error_code", "finish_reason", "created_at", "updated_at")) for row in generations],
            "media_favorites": [{**fields(item, ("created_at",)), "media_id": media.id, "title": media.title, "kind": media.kind} for item, media in favorites],
            "discover_interests": [fields(row, ("category", "created_at")) for row in interests],
            "release_reminders": [{**fields(item, ("due_at", "status", "attempts", "created_at")), "release_id": release.id, "release_title": release.title} for item, release in reminders],
            "membership": {
                "subscription": fields(subscription, ("plan_code", "status", "payment_status", "current_period_start", "current_period_end", "cancel_at_period_end", "updated_at")) if subscription else None,
                "events": [fields(row, ("event_type", "from_plan", "to_plan", "payment_status", "created_at")) for row in membership_events],
                "media_unlocks": [{**fields(item, ("plan_code", "period_start", "period_end", "created_at")), "media_id": media.id, "media_title": media.title, "media_kind": media.kind} for item, media in unlocks],
            },
            "private_memories": [{"title": decrypt_memory(request.app.state.settings, row.encrypted_title),
                "content": decrypt_memory(request.app.state.settings, row.encrypted_content),
                "category": row.category, "origin": row.origin,
                "created_at": row.created_at, "updated_at": row.updated_at} for row in memories],
            "excluded_security_data": ["password hashes", "session credentials", "CSRF secrets", "password reset and verification tokens", "encrypted email payloads"],
        }
    response = JSONResponse(content=jsonable_encoder(payload), headers={
        "Cache-Control": "no-store",
        "Content-Disposition": f'attachment; filename="shanaya-account-export-{utcnow():%Y%m%d}.json"',
    })
    return response


@router.get("/deletion-status", response_model=DeletionStatusOutput)
async def deletion_status(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    raw = request.cookies.get("shanaya_deletion_status", "")
    if not raw:
        raise ApiError(404, "not_found", "No account deletion request is being monitored.")
    async with request.app.state.resources.sessions() as db:
        row = await db.scalar(select(AccountDeletionRequest).where(
            AccountDeletionRequest.token_digest == token_digest(raw),
            AccountDeletionRequest.expires_at > utcnow()))
        if row is None:
            raise ApiError(404, "not_found", "The account deletion status is no longer available.")
        if row.status == "completed":
            response.delete_cookie("shanaya_deletion_status", path="/",
                httponly=True, secure=request.app.state.settings.secure_cookies, samesite="strict")
        return DeletionStatusOutput(status=row.status, requested_at=row.requested_at, completed_at=row.completed_at)


@router.post("/deactivate", status_code=204)
async def deactivate(request: Request, response: Response, identity=Depends(mutation)):
    await disable(request, response, identity, False)


@router.delete("", response_model=DeletionStatusOutput, status_code=202)
async def delete_account(request: Request, response: Response, identity=Depends(mutation)):
    return await disable(request, response, identity, True)
