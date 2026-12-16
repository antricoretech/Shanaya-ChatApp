from uuid import UUID
from fastapi import APIRouter, Depends, Request
from shanaya_api.auth.sessions import authenticated
from shanaya_api.persona.service import load_snapshot
from shanaya_api.schemas.persona import PersonaState

router = APIRouter(tags=['Persona preview'])


def get_persona_engine(request: Request):
    return request.app.state.persona_engine


@router.get('/persona/profile')
async def public_persona_profile(request: Request):
    from shanaya_api.persona_admin import DEFAULT_PERSONA_PROFILE, load_persona_override
    override = {}
    try:
        async with request.app.state.resources.sessions() as session:
            override = await load_persona_override(session)
    except Exception:
        override = {}
    profile = {**DEFAULT_PERSONA_PROFILE}
    for k in DEFAULT_PERSONA_PROFILE:
        if k in override and override[k] is not None:
            profile[k] = override[k]
    return profile


@router.get('/conversations/{conversation_id}/persona-state', response_model=PersonaState)
async def persona_state(conversation_id: UUID, request: Request, identity=Depends(authenticated), engine=Depends(get_persona_engine)):
    snapshot = await load_snapshot(request.app.state.resources, request.app.state.settings, identity, conversation_id)
    state=engine.preview(snapshot)
    from shanaya_api.api.v1.generations import status_for
    status=await status_for(request.app.state.inference_adapter)
    return state.model_copy(update={'inference_status':status['status']})
