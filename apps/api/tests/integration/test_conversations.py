import asyncio
from uuid import uuid4
import httpx
import pytest
from test_auth import auth_app, client, signup

pytestmark = pytest.mark.integration


async def create(client, **kwargs):
    response = await client.post('/v1/conversations', json={'client_request_id': str(uuid4()), **kwargs})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.asyncio
async def test_owner_isolation_and_forged_roles(client, auth_app):
    await signup(client, auth_app)
    value = await create(client)
    assert value['mode'] == 'auto'
    path = f'/v1/conversations/{value["id"]}'
    assert (await client.post(path+'/messages', json={'client_message_id': str(uuid4()), 'content': 'hello', 'role': 'assistant'})).status_code == 422
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url='http://test', headers={'Origin': 'http://localhost:3000'}) as other:
        await signup(other, auth_app)
        for suffix in ('', '/messages'):
            assert (await other.get(path+suffix)).status_code == 404
        assert (await other.patch(path, json={'expected_version': 1, 'mode': 'playful'})).status_code == 404
        assert (await other.delete(path)).status_code == 404
        assert (await other.post(path+'/messages', json={'client_message_id': str(uuid4()), 'content': 'forbidden'})).status_code == 404
        assert (await other.get('/v1/conversations')).json()['items'] == []


@pytest.mark.asyncio
async def test_concurrent_sequence_retry_and_conflict(client, auth_app):
    await signup(client, auth_app)
    value = await create(client)
    path = f'/v1/conversations/{value["id"]}/messages'
    identifier = str(uuid4())
    responses = await asyncio.gather(*[client.post(path, json={'client_message_id': identifier, 'content': 'single message'}) for _ in range(5)])
    assert sorted(r.status_code for r in responses) == [200, 200, 200, 200, 201]
    assert len({r.json()['id'] for r in responses}) == 1
    responses = await asyncio.gather(*[client.post(path, json={'client_message_id': str(uuid4()), 'content': f'private {i}'}) for i in range(8)])
    assert all(r.status_code == 201 for r in responses)
    history = (await client.get(path)).json()
    assert [m['sequence'] for m in history['items']] == list(range(1, 10))
    assert all(m['role'] == 'user' for m in history['items'])
    assert (await client.post(path, json={'client_message_id': identifier, 'content': 'different'})).status_code == 409


@pytest.mark.asyncio
async def test_modes_versions_archival_and_delete(client, auth_app):
    await signup(client, auth_app)
    value = await create(client)
    path = f'/v1/conversations/{value["id"]}'
    response = await client.patch(path, json={'expected_version': 1, 'mode': 'deep_connection'})
    assert response.status_code == 200 and response.json()['mode'] == 'deep_connection'
    assert (await client.patch(path, json={'expected_version': 1, 'mode': 'romantic'})).status_code == 409
    response = await client.patch(path, json={'expected_version': 2, 'archived': True})
    assert response.json()['archived_at']
    assert (await client.post(path+'/messages', json={'client_message_id': str(uuid4()), 'content': 'blocked'})).status_code == 409
    assert (await client.patch(path, json={'expected_version': 3, 'archived': False})).status_code == 200
    assert (await client.delete(path)).status_code == 204
    assert (await client.get(path)).status_code == 404


@pytest.mark.asyncio
async def test_bounded_stable_pagination_and_creation_retries(client, auth_app):
    await signup(client, auth_app)
    retry = str(uuid4())
    body = {'client_request_id': retry, 'title': 'Stable title'}
    response = await client.post('/v1/conversations', json=body)
    value = response.json()
    assert (await client.post('/v1/conversations', json=body)).status_code == 200
    assert (await client.post('/v1/conversations', json={**body, 'title': 'different'})).status_code == 409
    for _ in range(3):
        await create(client)
    first = (await client.get('/v1/conversations?limit=2')).json()
    await create(client)
    second = (await client.get('/v1/conversations', params={'limit': 2, 'cursor': first['next_cursor']})).json()
    assert len({v['id'] for v in first['items']+second['items']}) == 4
    assert (await client.get('/v1/conversations?limit=101')).status_code == 422
    assert (await client.get('/v1/conversations?cursor=bad')).status_code == 400
    path = f'/v1/conversations/{value["id"]}/messages'
    for i in range(5):
        await client.post(path, json={'client_message_id': str(uuid4()), 'content': str(i)})
    page = (await client.get(path+'?limit=2')).json()
    assert [v['sequence'] for v in page['items']] == [4, 5]
    next_page = (await client.get(path, params={'limit': 2, 'before_sequence': page['next_before_sequence']})).json()
    assert [v['sequence'] for v in next_page['items']] == [2, 3]


@pytest.mark.asyncio
async def test_account_deletion_cascades_private_records(client, auth_app):
    from sqlalchemy import select
    from shanaya_api.db.models import User, UserPreferences, Acknowledgement, Session, AuthToken, EmailOutbox, Conversation, Message
    from shanaya_api.workers import cleanup
    _, account, _ = await signup(client, auth_app)
    value = await create(client)
    assert (await client.post(f'/v1/conversations/{value["id"]}/messages', json={'client_message_id': str(uuid4()), 'content': 'erase this private record'})).status_code == 201
    deleted = await client.delete('/v1/me')
    assert deleted.status_code == 202 and deleted.json()['status'] == 'pending'
    assert (await client.get(f'/v1/conversations/{value["id"]}')).status_code == 401
    await cleanup(auth_app.state.resources, auth_app.state.settings)
    async with auth_app.state.resources.sessions() as db:
        assert await db.get(User, account['user']['id']) is None
        for model, column in [(UserPreferences, UserPreferences.user_id), (Acknowledgement, Acknowledgement.user_id),
                              (Session, Session.user_id), (AuthToken, AuthToken.user_id), (EmailOutbox, EmailOutbox.user_id),
                              (Conversation, Conversation.owner_id), (Message, Message.owner_id)]:
            assert await db.scalar(select(model).where(column == account['user']['id'])) is None
