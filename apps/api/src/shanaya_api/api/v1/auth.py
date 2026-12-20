from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from shanaya_api.auth.anti_abuse import (canonicalize_email, evaluate_signup_risk, extract_client_signals,
                                         is_disposable_email, record_security_event)
from shanaya_api.auth.email import issue_token, queue_email
from shanaya_api.auth.rate_limit import enforce_limit
from shanaya_api.auth.security import hash_password, normalize_email, token_digest, validated_password, verify_password
from shanaya_api.auth.sessions import (authenticated, clear_cookie, csrf_guard, current_identity, lock_identity,
                                     mutation, new_session, require_origin, revoke_all, session_output, valid_session)
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (Acknowledgement, AuthToken, MembershipSubscription,
                                   Session, User, UserPreferences, utcnow)
from shanaya_api.schemas.accounts import (Accepted, AuthOutput, CsrfOutput, EmailInput, LoginInput, PasswordInput,
                                         ReactivateInput, RegisterInput, ResetInput, SessionOutput, VerificationInput)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def invalid_credentials():
    return ApiError(401, "invalid_credentials", "The credentials could not be verified.")


def invalid_token():
    return ApiError(400, "invalid_token", "This link is invalid or expired. Request a new one.")


async def locked_token(db, raw, purpose):
    # Read ownership before locks, then lock user before token consistently.
    candidate = await db.scalar(select(AuthToken).where(AuthToken.digest == token_digest(raw), AuthToken.purpose == purpose))
    if candidate is None:
        raise invalid_token()
    user = await db.scalar(select(User).where(User.id == candidate.user_id).with_for_update())
    token = await db.scalar(select(AuthToken).where(AuthToken.id == candidate.id).with_for_update().execution_options(populate_existing=True))
    if (user is None or token is None or token.consumed_at or token.revoked_at or token.expires_at <= utcnow()
            or token.credential_version != user.credential_version):
        raise invalid_token()
    return user, token


@router.get("/csrf", response_model=CsrfOutput)
async def csrf(request: Request, response: Response, identity=Depends(current_identity)):
    response.headers["Cache-Control"] = "no-store"
    if identity:
        return CsrfOutput(csrf_token=identity.csrf)
    await enforce_limit(request, "preauth", limit=50, window=60)
    async with request.app.state.resources.sessions() as db, db.begin():
        value = await new_session(db, request.app.state.settings, response)
        return CsrfOutput(csrf_token=value)


async def request_email(request, email, purpose):
    normalized = normalize_email(email)
    await enforce_limit(request, "email", normalized, email=True)
    async with request.app.state.resources.sessions() as db, db.begin():
        if purpose == "verify":
            await db.execute(insert(User).values(email=str(email), email_normalized=normalized).on_conflict_do_nothing(index_elements=[User.email_normalized]))
        user = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        allowed = {"verify": {"pending_verification"}, "reset": {"active", "deactivated"}, "reactivate": {"deactivated"}}[purpose]
        if user and user.status in allowed:
            await issue_token(db, request.app.state.settings, user, purpose)
    return Accepted()


@router.post("/register", response_model=AuthOutput)
async def register(body: RegisterInput, request: Request, response: Response, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    normalized = normalize_email(body.email)
    canonical = canonicalize_email(normalized)
    await enforce_limit(request, "register", normalized)
    if getattr(settings, "block_disposable_emails", True) and is_disposable_email(
        normalized, getattr(settings, "disposable_email_domains", "")
    ):
        raise ApiError(400, "disposable_email_blocked", "Temporary or disposable email addresses are not permitted.")
    if any(v != settings.policy_version for v in (body.terms_version, body.privacy_version, body.ai_disclosure_version)):
        raise ApiError(422, "policy_version", "Review the current development notices.")
    display_name = body.display_name.strip()
    if not display_name:
        raise ApiError(422, "invalid_display_name", "Enter your name to create an account.")
    encoded = await hash_password(validated_password(body.password.get_secret_value(), normalized))
    now = utcnow()
    ip_hash, device_hash = extract_client_signals(request, settings)
    async with request.app.state.resources.sessions() as db, db.begin():
        existing = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        if existing and existing.status != "pending_verification":
            raise ApiError(409, "email_in_use", "An account with this email already exists. Sign in or reset your password.")
        risk_score, risk_flags, should_freeze_bonus = await evaluate_signup_risk(
            db,
            canonical_email=canonical,
            ip_hash=ip_hash,
            device_hash=device_hash,
            settings=settings,
            exclude_user_id=existing.id if existing else None,
        )
        if existing:
            user = existing
            user.email = str(body.email)
            user.canonical_email = canonical
            user.display_name = display_name
            user.password_hash = encoded
            user.status = "active"
            user.email_verified_at = now
            user.signup_ip_hash = user.signup_ip_hash or ip_hash
            user.signup_device_hash = user.signup_device_hash or device_hash
            user.last_ip_hash = ip_hash
            user.last_device_hash = device_hash
            user.last_seen_at = now
            user.risk_score = max(int(user.risk_score or 0), risk_score)
            user.bonus_frozen = bool(user.bonus_frozen or should_freeze_bonus)
            user.updated_at = now
        else:
            user = User(
                email=str(body.email),
                email_normalized=normalized,
                canonical_email=canonical,
                display_name=display_name,
                password_hash=encoded,
                status="active",
                email_verified_at=now,
                signup_ip_hash=ip_hash,
                signup_device_hash=device_hash,
                last_ip_hash=ip_hash,
                last_device_hash=device_hash,
                last_seen_at=now,
                risk_score=risk_score,
                bonus_frozen=should_freeze_bonus,
                updated_at=now,
            )
            db.add(user)
            await db.flush()
        await record_security_event(
            db,
            user_id=user.id,
            event_type="signup_cluster_flagged" if should_freeze_bonus else "signup",
            ip_hash=ip_hash,
            device_hash=device_hash,
            risk_delta=risk_score,
            details={"flags": risk_flags, "bonus_frozen": should_freeze_bonus},
        )
        await db.execute(insert(UserPreferences).values(user_id=user.id).on_conflict_do_nothing(index_elements=[UserPreferences.user_id]))
        existing_sub = await db.scalar(select(MembershipSubscription).where(MembershipSubscription.user_id == user.id))
        if existing_sub is None:
            db.add(MembershipSubscription(
                user_id=user.id, plan_code="free", status="active",
                payment_status="not_required", current_period_start=now,
                current_period_end=now + timedelta(days=30), updated_at=now,
            ))
        for kind in ("terms", "privacy", "ai_disclosure", "adult_eligibility"):
            db.add(Acknowledgement(
                user_id=user.id, kind=kind, version=settings.policy_version,
                method="self_attestation" if kind == "adult_eligibility" else "explicit_acknowledgement",
            ))
        from shanaya_api.credits.service import grant_signup_bonus
        from shanaya_api.growth.service import (
            attach_referral_on_signup,
            ensure_user_referral_code,
            process_referral_on_email_verified,
        )
        await grant_signup_bonus(db, user.id)
        await ensure_user_referral_code(db, user)
        await attach_referral_on_signup(db, user, body.referral_code)
        if user.email_verified_at is not None:
            await process_referral_on_email_verified(db, user)
        return await new_session(db, settings, response, user=user, old_id=identity.session_id)


@router.post("/email/verification/resend", response_model=Accepted, status_code=202)
async def resend_verification(body: EmailInput, request: Request, identity=Depends(csrf_guard)):
    return await request_email(request, body.email, "verify")


@router.post("/password/reset/request", response_model=Accepted, status_code=202)
async def reset_request(body: EmailInput, request: Request, identity=Depends(csrf_guard)):
    return await request_email(request, body.email, "reset")


@router.post("/reactivation/request", response_model=Accepted, status_code=202)
async def reactivate_request(body: EmailInput, request: Request, identity=Depends(csrf_guard)):
    return await request_email(request, body.email, "reactivate")


@router.post("/email/verify", response_model=AuthOutput)
async def verify(body: VerificationInput, request: Request, response: Response, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    await enforce_limit(request, "verify")
    if any(v != settings.policy_version for v in (body.terms_version, body.privacy_version, body.ai_disclosure_version)):
        raise ApiError(422, "policy_version", "Review the current development notices.")
    encoded = await hash_password(validated_password(body.password.get_secret_value()))
    async with request.app.state.resources.sessions() as db, db.begin():
        user, token = await locked_token(db, body.token.get_secret_value(), "verify")
        if user.status != "pending_verification":
            raise invalid_token()
        validated_password(body.password.get_secret_value(), user.email_normalized)
        token.consumed_at = utcnow()
        now = utcnow()
        user.password_hash, user.status, user.email_verified_at = encoded, "active", now
        user.display_name, user.updated_at = body.display_name.strip() or "Friend", now
        db.add(UserPreferences(user_id=user.id))
        db.add(MembershipSubscription(user_id=user.id, plan_code="free", status="active",
            payment_status="not_required", current_period_start=now,
            current_period_end=now + timedelta(days=30), updated_at=now))
        from shanaya_api.credits.service import grant_signup_bonus
        from shanaya_api.growth.service import (
            ensure_user_referral_code,
            process_referral_on_email_verified,
        )
        await grant_signup_bonus(db, user.id)
        await ensure_user_referral_code(db, user)
        await process_referral_on_email_verified(db, user)
        for kind in ("terms", "privacy", "ai_disclosure", "adult_eligibility"):
            db.add(Acknowledgement(user_id=user.id, kind=kind, version=settings.policy_version,
                                   method="self_attestation" if kind == "adult_eligibility" else "explicit_acknowledgement"))
        return await new_session(db, settings, response, user=user, old_id=identity.session_id)


@router.post("/login", response_model=AuthOutput)
async def login(body: LoginInput, request: Request, response: Response, identity=Depends(csrf_guard)):
    normalized = normalize_email(body.email)
    await enforce_limit(request, "login", normalized)
    ip_hash, device_hash = extract_client_signals(request, request.app.state.settings)
    async with request.app.state.resources.sessions() as db:
        user = await db.scalar(select(User).where(User.email_normalized == normalized))
        encoded = user.password_hash if user else None
    matched = await verify_password(body.password.get_secret_value(), encoded)
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        if not matched or user is None or user.status != "active" or user.password_hash != encoded:
            if user is not None:
                await record_security_event(
                    db, user_id=user.id, event_type="login_failed",
                    ip_hash=ip_hash, device_hash=device_hash, risk_delta=5,
                )
            raise invalid_credentials()
        user.last_ip_hash = ip_hash or user.last_ip_hash
        user.last_device_hash = device_hash or user.last_device_hash
        user.last_seen_at = utcnow()
        await record_security_event(
            db, user_id=user.id, event_type="login_success",
            ip_hash=ip_hash, device_hash=device_hash, risk_delta=0,
        )
        return await new_session(db, request.app.state.settings, response, user=user, old_id=identity.session_id)


@router.post("/password/reset/confirm", response_model=Accepted)
async def reset_confirm(body: ResetInput, request: Request, response: Response, identity=Depends(csrf_guard)):
    await enforce_limit(request, "reset")
    encoded = await hash_password(validated_password(body.new_password.get_secret_value()))
    async with request.app.state.resources.sessions() as db, db.begin():
        user, token = await locked_token(db, body.token.get_secret_value(), "reset")
        if user.status not in {"active", "deactivated"}:
            raise invalid_token()
        validated_password(body.new_password.get_secret_value(), user.email_normalized)
        token.consumed_at = utcnow()
        user.password_hash, user.credential_version, user.updated_at = encoded, user.credential_version + 1, utcnow()
        await revoke_all(db, user.id)
        await db.execute(update(AuthToken).where(AuthToken.user_id == user.id, AuthToken.consumed_at.is_(None)).values(revoked_at=utcnow()))
        await queue_email(db, request.app.state.settings, user, "Shanaya password changed", "Your password was changed. Contact support if you did not request this.")
    clear_cookie(response, request.app.state.settings)
    return Accepted(message="Password changed. Sign in with your new password.")


@router.post("/reactivation/confirm", response_model=AuthOutput)
async def reactivate_confirm(body: ReactivateInput, request: Request, response: Response, identity=Depends(csrf_guard)):
    await enforce_limit(request, "reactivate")
    async with request.app.state.resources.sessions() as db:
        token = await db.scalar(select(AuthToken).where(AuthToken.digest == token_digest(body.token.get_secret_value())))
        user = await db.get(User, token.user_id) if token else None
        encoded = user.password_hash if user else None
    matched = await verify_password(body.password.get_secret_value(), encoded)
    async with request.app.state.resources.sessions() as db, db.begin():
        user, token = await locked_token(db, body.token.get_secret_value(), "reactivate")
        if not matched or user.status != "deactivated" or user.password_hash != encoded:
            raise invalid_credentials()
        token.consumed_at, user.status, user.updated_at = utcnow(), "active", utcnow()
        return await new_session(db, request.app.state.settings, response, user=user, old_id=identity.session_id)


@router.post("/reauthenticate", response_model=AuthOutput)
async def reauthenticate(body: PasswordInput, request: Request, response: Response, identity=Depends(mutation)):
    await enforce_limit(request, "reauthenticate", str(identity.user_id))
    async with request.app.state.resources.sessions() as db:
        user = await db.get(User, identity.user_id)
        encoded = user.password_hash if user else None
    matched = await verify_password(body.password.get_secret_value(), encoded)
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, request.app.state.settings)
        if not matched or encoded != user.password_hash:
            raise invalid_credentials()
        return await new_session(db, request.app.state.settings, response, user=user, old_id=identity.session_id)


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, identity=Depends(current_identity)):
    require_origin(request)
    if identity:
        await csrf_guard(request, identity)
        async with request.app.state.resources.sessions() as db, db.begin():
            await db.execute(update(Session).where(Session.id == identity.session_id).values(revoked_at=utcnow()))
    clear_cookie(response, request.app.state.settings)


@router.post("/logout-all", status_code=204)
async def logout_all(request: Request, response: Response, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        await revoke_all(db, identity.user_id)
    clear_cookie(response, request.app.state.settings)


@router.get("/sessions", response_model=list[SessionOutput])
async def sessions(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        values = (await db.scalars(select(Session).where(Session.user_id == identity.user_id, Session.revoked_at.is_(None),
                                  Session.expires_at > utcnow(), Session.last_seen_at > utcnow() - timedelta(seconds=request.app.state.settings.session_idle_seconds))
                                  .order_by(Session.created_at.desc()).limit(100))).all()
        return [session_output(item, identity.session_id) for item in values]


@router.delete("/sessions/{session_id}", status_code=204)
async def revoke(session_id: UUID, request: Request, response: Response, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        item = await db.scalar(select(Session).where(Session.id == session_id, Session.user_id == identity.user_id).with_for_update())
        if item is None:
            raise ApiError(404, "not_found", "Resource not found.")
        item.revoked_at = utcnow()
    if session_id == identity.session_id:
        clear_cookie(response, request.app.state.settings)
