from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from shanaya_api.db.models import User, Conversation, Message

pytestmark = pytest.mark.integration


async def test_mode_database_constraint(live_resources):
    async with live_resources.sessions() as db:
        user = User(email=f"{uuid4()}@example.com", email_normalized=str(uuid4()))
        db.add(user)
        await db.flush()
        db.add(Conversation(owner_id=user.id, client_request_id=uuid4(), mode="unapproved"))
        with pytest.raises(IntegrityError):
            await db.flush()
        await db.rollback()


async def test_message_owner_database_constraint(live_resources):
    async with live_resources.sessions() as db:
        first = User(email="first@example.com", email_normalized=str(uuid4()))
        second = User(email="second@example.com", email_normalized=str(uuid4()))
        db.add_all([first, second])
        await db.flush()
        conversation = Conversation(owner_id=first.id, client_request_id=uuid4())
        db.add(conversation)
        await db.flush()
        db.add(Message(conversation_id=conversation.id, owner_id=second.id,
                       sequence=1, client_message_id=uuid4(), role="user", content="test"))
        with pytest.raises(IntegrityError):
            await db.flush()
        await db.rollback()
