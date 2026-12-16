"""Admin Operator & MFA management endpoints."""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.auth.security import hash_password
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import AdminUser, utcnow

router = APIRouter()


class AdminOperatorCreateInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    display_name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=4, max_length=128)
    role: Literal["super_admin", "content_editor", "support_operator", "auditor"] = "content_editor"


class AdminOperatorStatusInput(BaseModel):
    status: Literal["active", "suspended"]


def _serialize_operator(op: AdminUser) -> dict:
    return {
        "id": str(op.id),
        "email": op.email,
        "display_name": op.display_name,
        "role": op.role,
        "status": op.status,
        "mfa_enabled": bool(op.mfa_enabled),
        "failed_login_attempts": op.failed_login_attempts,
        "last_login_at": op.last_login_at.isoformat() if op.last_login_at else None,
        "created_at": op.created_at.isoformat() if op.created_at else None,
    }


@router.get("/operators")
async def list_operators(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(select(AdminUser).order_by(AdminUser.created_at.asc()))).all()
    return {"items": [_serialize_operator(op) for op in rows]}


@router.post("/operators")
async def create_operator(
    request: Request,
    payload: AdminOperatorCreateInput,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    email_norm = payload.email.strip().lower()
    pw_hash = await hash_password(payload.password)

    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            existing = await db.scalar(select(AdminUser).where(AdminUser.email_normalized == email_norm))
            if existing is not None:
                raise ApiError(409, "operator_exists", f"Operator '{email_norm}' already exists.")

            op = AdminUser(
                email=payload.email.strip(),
                email_normalized=email_norm,
                display_name=payload.display_name.strip(),
                password_hash=pw_hash,
                role=payload.role,
                status="active",
                mfa_enabled=False,
                mfa_recovery_codes=[],
            )
            db.add(op)
            await db.flush()
            await log_admin_action(
                db,
                admin=admin,
                action="admin.operator.created",
                resource_type="admin_user",
                resource_id=str(op.id),
                details={"email": op.email, "role": op.role},
                request=request,
            )
        await db.refresh(op)
    return {"item": _serialize_operator(op)}


@router.post("/operators/{operator_id}/status")
async def set_operator_status(
    request: Request,
    operator_id: UUID,
    payload: AdminOperatorStatusInput,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    if operator_id == admin.admin_id and payload.status == "suspended":
        raise ApiError(400, "cannot_suspend_self", "You cannot suspend your own active operator account.")

    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            op = await db.get(AdminUser, operator_id)
            if op is None:
                raise ApiError(404, "operator_not_found", "Operator not found.")
            op.status = payload.status
            op.updated_at = utcnow()
            await log_admin_action(
                db,
                admin=admin,
                action=f"admin.operator.{payload.status}",
                resource_type="admin_user",
                resource_id=str(op.id),
                details={"email": op.email},
                request=request,
            )
        await db.refresh(op)
    return {"item": _serialize_operator(op)}


@router.post("/operators/{operator_id}/reset-mfa")
async def reset_operator_mfa(
    request: Request,
    operator_id: UUID,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            op = await db.get(AdminUser, operator_id)
            if op is None:
                raise ApiError(404, "operator_not_found", "Operator not found.")
            op.mfa_enabled = False
            op.mfa_secret = None
            op.mfa_recovery_codes = []
            op.updated_at = utcnow()
            await log_admin_action(
                db,
                admin=admin,
                action="admin.operator.mfa_reset",
                resource_type="admin_user",
                resource_id=str(op.id),
                details={"email": op.email},
                request=request,
            )
        await db.refresh(op)
    return {"item": _serialize_operator(op)}
