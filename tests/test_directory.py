import asyncio
import json
import sqlite3

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.gateway import classify
from backend.api import build
from backend.engine import Engine
from backend.common import Refused


def test_migrate_memory_and_paginate(tmp_path):
    path = tmp_path/'previous.db'
    db = sqlite3.connect(path)
    db.execute('CREATE TABLE memory(agent TEXT, note TEXT)')
    db.execute("INSERT INTO memory VALUES('old','older evidence')")
    db.commit()
    db.close()
    n = Engine(path)
    assert n.one("SELECT category FROM memory WHERE agent='old'")['category']=='Earlier notes'
    agent = n.create('user','Peer','Verify','audit')
    for i in range(55):
        n.remember(agent,'Verified work',str(i))
    first = n.recall('user',agent)
    older = n.recall('user',agent,first[-1]['id'])
    assert len(first)==50 and [m['note'] for m in older]==['4','3','2','1','0']
    with pytest.raises(Refused):
        n.recall('other',agent,first[-1]['id'])
    n.db.close()


def test_new_agent_tool_grants(monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    with TestClient(build(),headers={'x-mesh':'1'}) as c:
        c.post('/api/demo')
        data = dict(name='Nova',purpose='Review',skills=['coordinate','audit'])
        assert c.post('/api/agents',json=dict(data,extras=['refunds'])).status_code==400
        agent = c.post('/api/agents',json=dict(data,extras=['pending'])).json()['id']
        state = c.get('/api/state').json()
        assert len(state['agents'])==5 and state['agents'][-1]['extras']==['pending']
        assert not state['gemini']
        assert c.post('/api/runs',json=dict(lead=agent,gemini=True)).status_code==400
        assert c.get('/api/agents/'+agent+'/private').json()['memory'][0]['category']=='Permissions'
        c.post('/api/demo')
        assert c.get('/api/agents/'+agent+'/private').status_code==400


def test_optional_tools(monkeypatch):
    monkeypatch.delenv('DUMROO_LOCAL_MODEL',raising=False)
    n=Engine(delay=0)
    lead=n.create('a','Plan','Plan','coordinate')
    worker=n.create('b','Sales','Compute','reconcile')
    auditor=n.create('c','Review','Audit','audit')
    with n.db:
        n.set_skills('b',worker,['reconcile'],[])
        n.set_skills('c',auditor,['audit'],['pending'])
    def finish(reported):
        run=n.start('a',lead,reported=reported)
        asyncio.run(n.execute(run))
        return json.loads(n.get(run)['report'])
    report=finish(2000)
    assert report['pending']=={'S3':500} and 'breakdown' not in report
    assert not n.rows("SELECT * FROM deliveries WHERE action='refunds'")
    with n.db:
        n.set_skills('a',lead,['coordinate'],[])
        n.set_skills('b',worker,['reconcile'],['refunds'])
        n.set_skills('c',auditor,['audit'],[])
    report=finish(2100)
    assert report['breakdown']['total']==300 and 'previous' not in report and 'pending' not in report
    n.db.close()


@pytest.mark.parametrize('failure',[False,True])
def test_shared_gemini_is_opt_in_and_isolated(monkeypatch,failure):
    monkeypatch.setenv('GEMINI_API_KEY','test-placeholder')
    monkeypatch.delenv('DUMROO_LOCAL_MODEL',raising=False)
    seen=[]
    async def post(client,url,headers,json):
        assert url.startswith('https://generativelanguage.googleapis.com/v1beta/models/')
        assert 'test-placeholder' not in url and headers['x-goog-api-key']=='test-placeholder'
        assert len(json['contents'])==1 and 'memory-marker' not in str(json)
        assert 'S1' not in str(json) and 'test-placeholder' not in str(json)
        text=json['contents'][0]['parts'][0]['text']
        seen.append((id(client),text))
        answer = classify(text)
        if 'responseSchema' in json['generationConfig']:
            answer = '{"intent":"reconcile","refunds":false,"pending":false,"compare_reports":false}'
        result={'finishReason':'STOP','content':{'parts':[{'text':answer}]}}
        return httpx.Response(200,request=httpx.Request('POST',url),
                              json={'candidates':[] if failure else [result]})
    monkeypatch.setattr(httpx.AsyncClient,'post',post)
    async def exercise():
        n=Engine(delay=0)
        lead=n.seed('operator')
        n.remember(lead,'Earlier notes','memory-marker')
        await n.execute(n.start('operator',lead))
        assert not seen
        run=n.start('operator',lead)
        await n.execute(run,gemini=True)
        assert n.get(run)['state']=='completed'
        assert len(seen)==3 and len(set(c for c,_ in seen))==1
        assert len(set(t for _,t in seen))==3
        log=str(n.rows('SELECT detail FROM events WHERE run=?',run))
        assert 'Gemini' in log and ('fallback' in log)==failure and 'test-placeholder' not in log
        await n.gateway.close()
        n.db.close()
    asyncio.run(exercise())
