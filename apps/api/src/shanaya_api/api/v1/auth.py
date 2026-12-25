from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from shanaya_api.auth.anti_abuse import (canonicalize_email, evaluate_signup_risk, extract_client_signals,
                                         is_disposable_email, record_security_event)
from shanaya_api.auth.email import issue_token
from shanaya_api.auth.otp import create_otp_challenge, verify_and_consume_otp
from shanaya_api.auth.rate_limit import enforce_limit
from shanaya_api.auth.security import (hash_password, normalize_email, random_token, token_digest,
                                       validated_password, verify_password)
from shanaya_api.auth.sessions import (authenticated, clear_cookie, csrf_guard, current_identity, lock_identity,
                                     mutation, new_session, require_origin, revoke_all, session_output,
                                     user_output, valid_session)
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (Acknowledgement, AuthToken, MembershipSubscription, OtpChallenge,
                                   PasswordResetAuthorization, PendingRegistration, Session, User,
                                   UserPreferences, UserSecurityEvent, utcnow)
from shanaya_api.email.service import queue_transactional_email
from shanaya_api.schemas.accounts import (Accepted, AuthOutput, CsrfOutput, EmailInput,
                                          ExistingVerifyConfirmInput, LoginInput, OtpCodeInput, PasswordInput,
                                          PasswordResetVerifyOtpOutput, PendingRegistrationOutput,
                                          ReactivateInput, RegisterChangeEmailInput, RegisterInput,
                                          RegisterVerifyOtpInput, ResetInput, SessionOutput, UserOutput,
                                          VerificationInput)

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


@router.post("/register", response_model=PendingRegistrationOutput)
async def register(body: RegisterInput, request: Request, identity=Depends(csrf_guard)):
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
    raw_pw = body.password.get_secret_value()
    if body.confirm_password is not None and body.confirm_password.get_secret_value() != raw_pw:
        raise ApiError(422, "password_mismatch", "Password and confirmation password do not match.")
    encoded = await hash_password(validated_password(raw_pw, normalized))
    now = utcnow()
    ip_hash, device_hash = extract_client_signals(request, settings)
    expiry_minutes = max(1, int(settings.otp_expiry_seconds // 60))

    async with request.app.state.resources.sessions() as db, db.begin():
        existing = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        if existing and existing.status != "pending_verification":
            raise ApiError(409, "email_in_use", "An account with this email already exists. Sign in or reset your password.")

        pending = await db.scalar(
            select(PendingRegistration)
            .where(PendingRegistration.email_normalized == normalized, PendingRegistration.completed_at.is_(None))
            .order_by(PendingRegistration.created_at.desc())
            .with_for_update()
            .limit(1)
        )
        pending_exp = now + timedelta(minutes=30)
        if pending:
            pending.email = str(body.email).strip()
            pending.canonical_email = canonical
            pending.display_name = display_name
            pending.password_hash = encoded
            pending.referral_code = body.referral_code.strip().upper() if body.referral_code else None
            pending.terms_version = body.terms_version
            pending.privacy_version = body.privacy_version
            pending.ai_disclosure_version = body.ai_disclosure_version
            pending.adult_attested = True
            pending.ip_hash = ip_hash
            pending.device_hash = device_hash
            pending.session_id = identity.session_id
            pending.expires_at = pending_exp
            pending.updated_at = now
        else:
            pending = PendingRegistration(
                email=str(body.email).strip(),
                email_normalized=normalized,
                canonical_email=canonical,
                display_name=display_name,
                password_hash=encoded,
                referral_code=body.referral_code.strip().upper() if body.referral_code else None,
                terms_version=body.terms_version,
                privacy_version=body.privacy_version,
                ai_disclosure_version=body.ai_disclosure_version,
                adult_attested=True,
                ip_hash=ip_hash,
                device_hash=device_hash,
                session_id=identity.session_id,
                expires_at=pending_exp,
            )
            db.add(pending)
            await db.flush()

        challenge, code = await create_otp_challenge(
            db,
            settings,
            email=str(body.email).strip(),
            purpose="register_verify",
            pending_registration_id=pending.id,
            session_id=identity.session_id,
            ip_hash=ip_hash,
            enforce_cooldown=True,
        )
        _, ok = await queue_transactional_email(
            db,
            settings,
            recipient=pending.email,
            template_key="register_otp",
            variables={
                "display_name": display_name,
                "otp_code": code,
                "expiry_minutes": str(expiry_minutes),
            },
            otp_challenge_id=challenge.id,
            expires_at=challenge.expires_at,
            dedupe_key=f"otp:{challenge.id}",
            deliver_immediately=True,
        )
        if not ok:
            raise ApiError(429, "email_quota_reached", "Email verification is temporarily busy. Please try again later.")

        return PendingRegistrationOutput(
            pending_id=pending.id,
            email=pending.email,
            expires_in_seconds=int(settings.otp_expiry_seconds),
            resend_cooldown_seconds=int(settings.otp_resend_cooldown_seconds),
            message="We sent a 6-digit verification code to your email. Please check your inbox and spam/junk folder.",
        )


@router.post("/register/verify-otp", response_model=AuthOutput)
async def register_verify_otp(body: RegisterVerifyOtpInput, request: Request, response: Response, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    normalized = normalize_email(body.email)
    await enforce_limit(request, "verify", normalized)
    now = utcnow()
    ip_hash, device_hash = extract_client_signals(request, settings)

    async with request.app.state.resources.sessions() as db, db.begin():
        filters = [PendingRegistration.email_normalized == normalized, PendingRegistration.completed_at.is_(None)]
        if body.pending_id is not None:
            filters.append(PendingRegistration.id == body.pending_id)
        pending = await db.scalar(
            select(PendingRegistration)
            .where(*filters)
            .order_by(PendingRegistration.created_at.desc())
            .with_for_update()
            .limit(1)
        )
        if pending is None or pending.expires_at <= now:
            raise ApiError(400, "pending_registration_expired", "Your registration session has expired. Please start again.")

        await verify_and_consume_otp(
            db,
            settings,
            email=pending.email,
            purpose="register_verify",
            code=body.otp,
            session_id=identity.session_id,
            pending_registration_id=pending.id,
        )

        existing = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        if existing and existing.status != "pending_verification":
            raise ApiError(409, "email_in_use", "An account with this email already exists. Sign in instead.")

        canonical = pending.canonical_email or canonicalize_email(normalized)
        risk_score, risk_flags, should_freeze_bonus = await evaluate_signup_risk(
            db,
            canonical_email=canonical,
            ip_hash=ip_hash or pending.ip_hash,
            device_hash=device_hash or pending.device_hash,
            settings=settings,
            exclude_user_id=existing.id if existing else None,
        )

        if existing:
            user = existing
            user.email = pending.email
            user.canonical_email = canonical
            user.display_name = pending.display_name
            user.password_hash = pending.password_hash
            user.status = "active"
            user.email_verified_at = now
            user.registration_completed_at = now
            user.last_login_at = now
            user.last_login_ip_hash = ip_hash
            user.signup_ip_hash = user.signup_ip_hash or pending.ip_hash or ip_hash
            user.signup_device_hash = user.signup_device_hash or pending.device_hash or device_hash
            user.last_ip_hash = ip_hash
            user.last_device_hash = device_hash
            user.last_seen_at = now
            user.risk_score = max(int(user.risk_score or 0), risk_score)
            user.bonus_frozen = bool(user.bonus_frozen or should_freeze_bonus)
            user.updated_at = now
        else:
            user = User(
                email=pending.email,
                email_normalized=normalized,
                canonical_email=canonical,
                display_name=pending.display_name,
                password_hash=pending.password_hash,
                status="active",
                email_verified_at=now,
                registration_completed_at=now,
                registration_benefits_granted=False,
                last_login_at=now,
                last_login_ip_hash=ip_hash,
                signup_ip_hash=pending.ip_hash or ip_hash,
                signup_device_hash=pending.device_hash or device_hash,
                last_ip_hash=ip_hash,
                last_device_hash=device_hash,
                last_seen_at=now,
                risk_score=risk_score,
                bonus_frozen=should_freeze_bonus,
                updated_at=now,
            )
            db.add(user)
            await db.flush()

        pending.completed_at = now
        pending.updated_at = now

        await record_security_event(
            db,
            user_id=user.id,
            event_type="signup_cluster_flagged" if should_freeze_bonus else "signup",
            ip_hash=ip_hash,
            device_hash=device_hash,
            risk_delta=risk_score,
            details={"flags": risk_flags, "bonus_frozen": should_freeze_bonus, "otp_verified": True},
        )
        await record_security_event(
            db,
            user_id=user.id,
            event_type="email_verified",
            ip_hash=ip_hash,
            device_hash=device_hash,
            risk_delta=0,
            details={"purpose": "register_verify"},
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

        if not user.registration_benefits_granted:
            from shanaya_api.credits.service import grant_signup_bonus
            from shanaya_api.growth.service import (
                attach_referral_on_signup,
                ensure_user_referral_code,
                process_referral_on_email_verified,
            )
            await grant_signup_bonus(db, user.id)
            await ensure_user_referral_code(db, user)
            await attach_referral_on_signup(db, user, pending.referral_code)
            await process_referral_on_email_verified(db, user)
            user.registration_benefits_granted = True

        if settings.send_welcome_email:
            await queue_transactional_email(
                db,
                settings,
                recipient=user.email,
                template_key="welcome",
                variables={"display_name": user.display_name},
                user_id=user.id,
                dedupe_key=f"welcome:{user.id}",
                deliver_immediately=True,
            )

        return await new_session(
            db,
            settings,
            response,
            user=user,
            old_id=identity.session_id,
            user_agent=request.headers.get("user-agent"),
            ip_hash=ip_hash,
        )


@router.post("/register/resend-otp", response_model=PendingRegistrationOutput)
async def register_resend_otp(body: EmailInput, request: Request, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    normalized = normalize_email(body.email)
    await enforce_limit(request, "email", normalized, email=True)
    ip_hash, _ = extract_client_signals(request, settings)
    now = utcnow()
    expiry_minutes = max(1, int(settings.otp_expiry_seconds // 60))

    async with request.app.state.resources.sessions() as db, db.begin():
        pending = await db.scalar(
            select(PendingRegistration)
            .where(PendingRegistration.email_normalized == normalized, PendingRegistration.completed_at.is_(None))
            .order_by(PendingRegistration.created_at.desc())
            .with_for_update()
            .limit(1)
        )
        if pending is None or pending.expires_at <= now:
            raise ApiError(400, "pending_registration_expired", "Your registration session has expired. Please start again.")
        if pending.session_id and pending.session_id != identity.session_id:
            raise ApiError(403, "otp_session_mismatch", "Please resend from the same browser session.")

        challenge, code = await create_otp_challenge(
            db,
            settings,
            email=pending.email,
            purpose="register_verify",
            pending_registration_id=pending.id,
            session_id=identity.session_id,
            ip_hash=ip_hash,
            enforce_cooldown=True,
        )
        _, ok = await queue_transactional_email(
            db,
            settings,
            recipient=pending.email,
            template_key="register_otp",
            variables={
                "display_name": pending.display_name,
                "otp_code": code,
                "expiry_minutes": str(expiry_minutes),
            },
            otp_challenge_id=challenge.id,
            expires_at=challenge.expires_at,
            dedupe_key=f"otp:{challenge.id}",
            deliver_immediately=True,
        )
        if not ok:
            raise ApiError(429, "email_quota_reached", "Email verification is temporarily busy. Please try again later.")

        return PendingRegistrationOutput(
            pending_id=pending.id,
            email=pending.email,
            expires_in_seconds=int(settings.otp_expiry_seconds),
            resend_cooldown_seconds=int(settings.otp_resend_cooldown_seconds),
            message="A new 6-digit verification code has been sent. Please check your inbox and spam/junk folder.",
        )


@router.post("/register/change-email", response_model=PendingRegistrationOutput)
async def register_change_email(body: RegisterChangeEmailInput, request: Request, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    old_norm = normalize_email(body.current_email)
    new_norm = normalize_email(body.new_email)
    if old_norm == new_norm:
        raise ApiError(422, "same_email", "Enter a different email address.")
    await enforce_limit(request, "register", new_norm)
    if getattr(settings, "block_disposable_emails", True) and is_disposable_email(
        new_norm, getattr(settings, "disposable_email_domains", "")
    ):
        raise ApiError(400, "disposable_email_blocked", "Temporary or disposable email addresses are not permitted.")
    ip_hash, _ = extract_client_signals(request, settings)
    now = utcnow()
    expiry_minutes = max(1, int(settings.otp_expiry_seconds // 60))

    async with request.app.state.resources.sessions() as db, db.begin():
        existing = await db.scalar(select(User).where(User.email_normalized == new_norm))
        if existing and existing.status != "pending_verification":
            raise ApiError(409, "email_in_use", "An account with this email already exists.")

        filters = [PendingRegistration.email_normalized == old_norm, PendingRegistration.completed_at.is_(None)]
        if body.pending_id is not None:
            filters.append(PendingRegistration.id == body.pending_id)
        pending = await db.scalar(
            select(PendingRegistration).where(*filters).order_by(PendingRegistration.created_at.desc()).with_for_update().limit(1)
        )
        if pending is None or pending.expires_at <= now:
            raise ApiError(400, "pending_registration_expired", "Your registration session has expired. Please start again.")
        if pending.session_id and pending.session_id != identity.session_id:
            raise ApiError(403, "otp_session_mismatch", "Please update your email from the same browser session.")

        await db.execute(
            update(OtpChallenge)
            .where(
                OtpChallenge.email_normalized == old_norm,
                OtpChallenge.purpose == "register_verify",
                OtpChallenge.consumed_at.is_(None),
                OtpChallenge.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )

        pending.email = str(body.new_email).strip()
        pending.email_normalized = new_norm
        pending.canonical_email = canonicalize_email(new_norm)
        pending.updated_at = now

        challenge, code = await create_otp_challenge(
            db,
            settings,
            email=pending.email,
            purpose="register_verify",
            pending_registration_id=pending.id,
            session_id=identity.session_id,
            ip_hash=ip_hash,
            enforce_cooldown=False,
        )
        _, ok = await queue_transactional_email(
            db,
            settings,
            recipient=pending.email,
            template_key="register_otp",
            variables={
                "display_name": pending.display_name,
                "otp_code": code,
                "expiry_minutes": str(expiry_minutes),
            },
            otp_challenge_id=challenge.id,
            expires_at=challenge.expires_at,
            dedupe_key=f"otp:{challenge.id}",
            deliver_immediately=True,
        )
        if not ok:
            raise ApiError(429, "email_quota_reached", "Email verification is temporarily busy. Please try again later.")

        return PendingRegistrationOutput(
            pending_id=pending.id,
            email=pending.email,
            expires_in_seconds=int(settings.otp_expiry_seconds),
            resend_cooldown_seconds=int(settings.otp_resend_cooldown_seconds),
            message="Updated email and sent a new 6-digit verification code. Please check your inbox and spam/junk folder.",
        )


@router.post("/email/verification/request", response_model=Accepted, status_code=202)
async def request_existing_email_verification(request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    ip_hash, _ = extract_client_signals(request, settings)
    expiry_minutes = max(1, int(settings.otp_expiry_seconds // 60))
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, settings)
        if user.email_verified_at is not None:
            return Accepted(message="Your email address is already verified.")
        challenge, code = await create_otp_challenge(
            db,
            settings,
            email=user.email,
            purpose="existing_verify",
            user_id=user.id,
            session_id=identity.session_id,
            ip_hash=ip_hash,
            enforce_cooldown=True,
        )
        await queue_transactional_email(
            db,
            settings,
            recipient=user.email,
            template_key="existing_verify_otp",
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
    return Accepted(message="Verification code sent to your registered email address.")


@router.post("/email/verification/confirm", response_model=UserOutput)
async def confirm_existing_email_verification(body: ExistingVerifyConfirmInput, request: Request, identity=Depends(mutation)):
    settings = request.app.state.settings
    ip_hash, device_hash = extract_client_signals(request, settings)
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, settings)
        if user.email_verified_at is not None:
            return user_output(user)
        await verify_and_consume_otp(
            db,
            settings,
            email=user.email,
            purpose="existing_verify",
            code=body.otp,
            session_id=identity.session_id,
            user_id=user.id,
        )
        user.email_verified_at = utcnow()
        user.updated_at = utcnow()
        from shanaya_api.growth.service import process_referral_on_email_verified
        await process_referral_on_email_verified(db, user)
        await record_security_event(
            db,
            user_id=user.id,
            event_type="email_verified",
            ip_hash=ip_hash,
            device_hash=device_hash,
            risk_delta=0,
            details={"purpose": "existing_verify"},
        )
        return user_output(user)


@router.post("/email/verification/resend", response_model=Accepted, status_code=202)
async def resend_verification(body: EmailInput, request: Request, identity=Depends(csrf_guard)):
    return await request_email(request, body.email, "verify")


@router.post("/password/reset/request", response_model=Accepted, status_code=202)
async def reset_request(body: EmailInput, request: Request, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    normalized = normalize_email(body.email)
    await enforce_limit(request, "email", normalized, email=True)
    ip_hash, _ = extract_client_signals(request, settings)
    expiry_minutes = max(1, int(settings.otp_expiry_seconds // 60))

    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        if user and user.status in {"active", "deactivated"}:
            challenge, code = await create_otp_challenge(
                db,
                settings,
                email=user.email,
                purpose="password_reset",
                user_id=user.id,
                session_id=identity.session_id,
                ip_hash=ip_hash,
                enforce_cooldown=True,
            )
            await queue_transactional_email(
                db,
                settings,
                recipient=user.email,
                template_key="password_reset_otp",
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
    return Accepted()


@router.post("/password/reset/verify-otp", response_model=PasswordResetVerifyOtpOutput)
async def reset_verify_otp(body: OtpCodeInput, request: Request, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    normalized = normalize_email(body.email)
    await enforce_limit(request, "verify", normalized)
    now = utcnow()
    ttl = 600

    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        if user is None or user.status not in {"active", "deactivated"}:
            raise ApiError(400, "invalid_or_expired_otp", "Verification code is invalid or has expired.")
        challenge = await verify_and_consume_otp(
            db,
            settings,
            email=user.email,
            purpose="password_reset",
            code=body.otp,
            session_id=identity.session_id,
            user_id=user.id,
        )
        raw_reset = random_token()
        authz = PasswordResetAuthorization(
            user_id=user.id,
            otp_challenge_id=challenge.id,
            token_digest=token_digest(raw_reset),
            session_id=identity.session_id,
            expires_at=now + timedelta(seconds=ttl),
        )
        db.add(authz)
        await db.flush()
        return PasswordResetVerifyOtpOutput(reset_token=raw_reset, expires_in_seconds=ttl)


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
    settings = request.app.state.settings
    normalized = normalize_email(body.email)
    await enforce_limit(request, "login", normalized)
    ip_hash, device_hash = extract_client_signals(request, settings)
    async with request.app.state.resources.sessions() as db:
        user = await db.scalar(select(User).where(User.email_normalized == normalized))
        encoded = user.password_hash if user else None
    matched = await verify_password(body.password.get_secret_value(), encoded)
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.scalar(select(User).where(User.email_normalized == normalized).with_for_update())
        if user is not None:
            window_start = now - timedelta(minutes=15)
            recent_failures = int(
                await db.scalar(
                    select(func.count(UserSecurityEvent.id)).where(
                        UserSecurityEvent.user_id == user.id,
                        UserSecurityEvent.event_type == "login_failed",
                        UserSecurityEvent.created_at >= window_start,
                    )
                )
                or 0
            )
            if recent_failures >= int(settings.login_max_failures):
                raise ApiError(429, "too_many_failed_logins", "Too many failed sign-in attempts. Please wait a few minutes or reset your password.")

        if not matched or user is None or user.password_hash != encoded:
            if user is not None:
                user.last_failed_login_at = now
                await record_security_event(
                    db, user_id=user.id, event_type="login_failed",
                    ip_hash=ip_hash, device_hash=device_hash, risk_delta=5,
                )
            raise invalid_credentials()

        if user.status != "active":
            await record_security_event(
                db, user_id=user.id, event_type="login_blocked_suspended",
                ip_hash=ip_hash, device_hash=device_hash, risk_delta=0,
                details={"status": user.status},
            )
            raise ApiError(403, "account_suspended", "Your account is currently suspended or deactivated.")

        user.last_ip_hash = ip_hash or user.last_ip_hash
        user.last_device_hash = device_hash or user.last_device_hash
        user.last_seen_at = now
        user.last_login_at = now
        user.last_login_ip_hash = ip_hash
        await record_security_event(
            db, user_id=user.id, event_type="login_success",
            ip_hash=ip_hash, device_hash=device_hash, risk_delta=0,
            details={"remember_me": body.remember_me},
        )
        return await new_session(
            db,
            settings,
            response,
            user=user,
            old_id=identity.session_id,
            remember_me=body.remember_me,
            user_agent=request.headers.get("user-agent"),
            ip_hash=ip_hash,
        )


@router.post("/password/reset/confirm", response_model=Accepted)
async def reset_confirm(body: ResetInput, request: Request, response: Response, identity=Depends(csrf_guard)):
    settings = request.app.state.settings
    await enforce_limit(request, "reset")
    raw_pw = body.new_password.get_secret_value()
    if body.confirm_password is not None and body.confirm_password.get_secret_value() != raw_pw:
        raise ApiError(422, "password_mismatch", "Password and confirmation password do not match.")
    encoded = await hash_password(validated_password(raw_pw))
    ip_hash, device_hash = extract_client_signals(request, settings)
    raw_token = body.token.get_secret_value()
    digest = token_digest(raw_token)
    now = utcnow()

    async with request.app.state.resources.sessions() as db, db.begin():
        authz = await db.scalar(
            select(PasswordResetAuthorization)
            .where(PasswordResetAuthorization.token_digest == digest)
            .with_for_update()
        )
        if authz is not None:
            if authz.consumed_at is not None or authz.expires_at <= now:
                raise invalid_token()
            user = await db.scalar(select(User).where(User.id == authz.user_id).with_for_update())
            if user is None or user.status not in {"active", "deactivated"}:
                raise invalid_token()
            validated_password(raw_pw, user.email_normalized)
            authz.consumed_at = now
        else:
            user, token = await locked_token(db, raw_token, "reset")
            if user.status not in {"active", "deactivated"}:
                raise invalid_token()
            validated_password(raw_pw, user.email_normalized)
            token.consumed_at = now

        user.password_hash = encoded
        user.credential_version = user.credential_version + 1
        user.password_changed_at = now
        user.updated_at = now
        await revoke_all(db, user.id)
        await db.execute(update(AuthToken).where(AuthToken.user_id == user.id, AuthToken.consumed_at.is_(None)).values(revoked_at=now))
        await record_security_event(
            db,
            user_id=user.id,
            event_type="password_reset_completed",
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
    clear_cookie(response, settings)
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
