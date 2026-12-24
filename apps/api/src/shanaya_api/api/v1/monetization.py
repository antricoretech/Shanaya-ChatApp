"""User-facing effective Access & Monetization policy endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from shanaya_api.auth.sessions import current_identity
from shanaya_api.monetization.policy import resolve_all_features_for_user

router = APIRouter(prefix="/monetization", tags=["monetization"])


@router.get("/effective")
async def get_effective_monetization_policy(
    request: Request,
    identity=Depends(current_identity),
):
    user_id = identity.user_id if identity else None
    async with request.app.state.resources.sessions() as db:
        return await resolve_all_features_for_user(db, user_id)
