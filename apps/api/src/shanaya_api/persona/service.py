from uuid import UUID
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.auth.sessions import valid_session
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import Conversation, Message, Session, User
from shanaya_api.persona.config import PersonaConfig
from shanaya_api.persona.context import ContextBudget, HistoryMessage, Snapshot, build_context, decision_for
from shanaya_api.schemas.conversations import Mode
from shanaya_api.schemas.persona import PersonaState


async def load_snapshot(resources, settings, identity, conversation_id: UUID) -> Snapshot:
    # One bounded read-only snapshot prevents mixing an old mode/version with
    # newer messages. No transaction survives context construction or future I/O.
    async with resources.engine.connect() as connection:
        connection = await connection.execution_options(isolation_level='REPEATABLE READ')
        async with connection.begin(), AsyncSession(bind=connection) as db:
            await connection.execute(text('SET TRANSACTION READ ONLY'))
            session = await db.get(Session, identity.session_id)
            user = await db.get(User, identity.user_id)
            if (not valid_session(session, settings) or session.user_id != identity.user_id
                    or user is None or user.status != 'active'):
                raise ApiError(401, 'authentication_required', 'Please sign in again.')
            conversation = await db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.owner_id == identity.user_id))
            if conversation is None:
                raise ApiError(404, 'not_found', 'Resource not found.')
            rows = (await db.scalars(select(Message).where(Message.conversation_id == conversation_id, Message.owner_id == identity.user_id)
                                    .order_by(Message.sequence.desc()).limit(settings.persona_history_messages))).all()
            return Snapshot(conversation_id=conversation.id, owner_id=identity.user_id, selected_mode=Mode(conversation.mode),
                            conversation_version=conversation.version, messages=tuple(HistoryMessage(id=m.id, sequence=m.sequence,
                            role=m.role, content=m.content, created_at=m.created_at) for m in reversed(rows)))


class PersonaEngine:
    def __init__(self, config: PersonaConfig):
        self.config = config

    def preview(self, snapshot: Snapshot) -> PersonaState:
        decision = decision_for(snapshot, self.config)
        sequence = next((m.sequence for m in reversed(snapshot.messages) if m.role == 'user'), None)
        return PersonaState(selected_mode=snapshot.selected_mode, effective_preview_style=decision.style,
                            decision_source=decision.source, persona_version=self.config.persona_version,
                            prompt_version=self.config.prompt_version, policy_version=self.config.policy_version,
                            selector_version=self.config.selector_version, conversation_version=snapshot.conversation_version,
                            source_message_sequence=sequence)

    def assemble(self, snapshot: Snapshot, settings, *, model=None, counter=None, current=None, language='follow_user'):
        window = settings.persona_context_tokens
        if model is not None:
            window = min(window, model.loaded_context_tokens, model.trained_context_tokens)
        budget = ContextBudget(window_tokens=window, output_tokens=settings.persona_output_tokens,
                               safety_tokens=settings.persona_safety_tokens, max_bytes=settings.persona_context_bytes)
        return build_context(snapshot, self.config, budget, counter, current, language,
            default_language=snapshot.language_preference)
