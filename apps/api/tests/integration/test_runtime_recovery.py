"""Intentional faults against isolated services; never changes the real LM runtime."""
import asyncio
from datetime import timedelta
import json
import logging
import os
import sys
from pathlib import Path
from uuid import UUID, uuid4
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import update

from test_generations import ai_app, ai, prepare, events
from shanaya_api.db.models import Generation, utcnow
from shanaya_api.db.migrations import API_ROOT
from shanaya_api.generations import service

pytestmark=pytest.mark.integration


async def test_unavailable_before_reservation_preserves_user_and_health(ai, ai_app, monkeypatch):
    path,body,_=await prepare(ai,ai_app)
    adapter=ai_app.state.inference_adapter;original=adapter.probe
    monkeypatch.setattr(adapter,'probe',AsyncMock(return_value={'status':'unavailable','reason':'model_not_ready','model_label':None}))
    response=await ai.post(path+'/generations',json=body)
    assert response.status_code==503 and response.json()['error']['code']=='model_unavailable'
    assert (await ai.get('/v1/health')).status_code==200
    assert (await ai.get('/v1/ready')).status_code==200
    assert (await ai.get(path+'/generations')).json()['items']==[]
    assert len((await ai.get(path+'/messages')).json()['items'])==1
    assert ai_app.state.mock['executions']==0
    monkeypatch.setattr(adapter,'probe',original)
    gen=(await ai.post(path+'/generations',json=body)).json()
    assert events(await ai.post(path+'/generations/'+gen['id']+'/stream'))[-1]['type']=='generation_completed'
    assert ai_app.state.mock['executions']==1


class BrokenStream(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b'data: {"choices":[{"delta":{"content":"Synthetic unapproved partial"}}]}\n\n'
        raise httpx.ReadError('sensitive provider exception')


@pytest.mark.parametrize('fault',['connection_loss','mid_generation'])
async def test_transport_interruption_fails_closed_and_only_explicit_retry_runs(ai,ai_app,fault):
    path,body,_=await prepare(ai,ai_app)
    adapter=ai_app.state.inference_adapter;original=adapter.client;executions=[]
    def handle(request):
        if request.method=='GET':return httpx.Response(200,json={'data':[{'id':'mock-qwen'}]})
        executions.append(1)
        if fault=='connection_loss':raise httpx.ConnectError('sensitive provider exception')
        return httpx.Response(200,headers={'content-type':'text/event-stream'},stream=BrokenStream())
    async with httpx.AsyncClient(base_url='http://localhost:1234/v1/',transport=httpx.MockTransport(handle)) as broken:
        adapter.client=broken
        gen=(await ai.post(path+'/generations',json=body)).json();url=path+'/generations/'+gen['id']
        frames=events(await ai.post(url+'/stream'))
        assert frames[-1]['type']=='generation_failed'
        assert not any(v['type']=='text_delta' for v in frames)
        assert 'Synthetic unapproved' not in json.dumps(frames)
        assert (await ai.get(url)).json()['status']=='failed'
        assert len((await ai.get(path+'/messages')).json()['items'])==1
        assert events(await ai.post(url+'/stream'))[-1]['type']=='generation_failed'
        assert len(executions)==1 and ai_app.state.mock['executions']==0
    adapter.client=original
    retry={**body,'client_generation_id':str(uuid4()),'retry_of_generation_id':gen['id']}
    response=await ai.post(path+'/generations',json=retry);assert response.status_code==201
    new_url=path+'/generations/'+response.json()['id']
    assert events(await ai.post(new_url+'/stream'))[-1]['type']=='generation_completed'
    assert events(await ai.post(new_url+'/stream'))[-1]['type']=='generation_completed'
    assert ai_app.state.mock['executions']==1
    messages=(await ai.get(path+'/messages')).json()['items']
    assert len(messages)==2 and sum(m['role']=='assistant' for m in messages)==1


async def test_restarted_worker_reaps_expired_producer_and_never_replays(ai,ai_app):
    path,body,identity=await prepare(ai,ai_app)
    gen=(await ai.post(path+'/generations',json=body)).json()
    resources=ai_app.state.resources
    state,snapshot,token=await service.claim(resources,ai_app.state.settings,identity,
        UUID(gen['conversation_id']),UUID(gen['id']),ai_app.state.persona_engine,ai_app.state.inference_adapter.profile)
    test_env_path=Path(os.environ.get('SHANAYA_TEST_ENV_FILE',API_ROOT/'.env.test')).resolve()
    environment={**os.environ,'SHANAYA_ENV_FILE':str(test_env_path)}
    async def cycle():
        process=await asyncio.create_subprocess_exec(sys.executable,'-m','shanaya_api.workers','--once',
            cwd=API_ROOT,env=environment,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        stdout,stderr=await asyncio.wait_for(process.communicate(),20)
        assert process.returncode==0, 'Isolated worker cycle failed (raw diagnostics withheld)'
        return process.pid
    pid1=await cycle()
    async with resources.sessions() as db,db.begin():
        await db.execute(update(Generation).where(Generation.id==UUID(gen['id'])).values(
            lease_expires_at=utcnow()-timedelta(seconds=1)))
    pid2=await cycle()
    assert pid1!=pid2
    value=(await ai.get(path+'/generations/'+gen['id'])).json()
    assert value['status']=='failed' and value['error_code']=='generation_interrupted'
    assert ai_app.state.mock['executions']==0
    response=await ai.post(path+'/generations',json={**body,'client_generation_id':str(uuid4()),'retry_of_generation_id':gen['id']})
    assert response.status_code==201
    assert events(await ai.post(path+'/generations/'+response.json()['id']+'/stream'))[-1]['type']=='generation_completed'
    assert len((await ai.get(path+'/messages')).json()['items'])==2


async def test_commit_timing_is_emitted_after_atomic_persistence(ai,ai_app,caplog):
    path,body,_=await prepare(ai,ai_app)
    logger=logging.getLogger('shanaya_api');logger.addHandler(caplog.handler)
    try:
        gen=(await ai.post(path+'/generations',json=body)).json()
        assert events(await ai.post(path+'/generations/'+gen['id']+'/stream'))[-1]['type']=='generation_completed'
        records=[r for r in caplog.records if r.getMessage()=='generation_timing' and getattr(r,'generation_id',None)==gen['id']]
        assert len(records)==1
        timings=records[0].timings
        assert 0<=timings['database_commit_seconds']<=timings['database_persistence_seconds']
        assert timings['safety_validation_seconds']>=0 and timings['context_preparation_seconds']>=0
        assert timings['provider_input_tokens']==150 and timings['provider_output_tokens']==10
        assert (await ai.get(path+'/generations/'+gen['id'])).json()['assistant_message']
    finally:logger.removeHandler(caplog.handler)
