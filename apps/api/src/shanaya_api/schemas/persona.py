from typing import Literal
from pydantic import Field
from shanaya_api.persona.config import ResponseStyle
from shanaya_api.schemas.conversations import Mode
from shanaya_api.schemas.foundation import Schema


class PersonaState(Schema):
    selected_mode: Mode
    effective_preview_style: ResponseStyle
    decision_source: Literal['manual', 'auto', 'fallback']
    persona_version: str
    prompt_version: str
    policy_version: str
    selector_version: str
    conversation_version: int = Field(ge=1)
    source_message_sequence: int | None
    inference_status: Literal['disabled', 'ready', 'unavailable', 'busy'] = 'disabled'
