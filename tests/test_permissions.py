import asyncio

import pytest
from fastapi.testclient import TestClient

from backend.api import build
from backend.engine import Engine
from backend.common import Refused


def test_permissions_and_skill_isolation(tmp_path, monkeypatch):
    monkeypatch.delenv('DUMROO_LOCAL_MODEL', raising=False)
    path = tmp_path/'network.db'
    n = Engine(path, delay=0)
    lead = n.create('op', 'Plan', 'Lead', 'coordinate')
    peer = n.create('owner', 'Flex', 'Review sales', 'audit')
    other = n.create('other', 'Check', 'Verify', 'audit')
    with n.db:
        n.set_skills('owner', peer, ['audit', 'reconcile', 'coordinate'])
    run = n.start('op', lead)
    asyncio.run(n.execute(run))
    assert n.get(run)['state'] == 'completed'
    assert n.reputation(peer, 'reconcile')['successes'] == 1
    assert n.reputation(peer, 'audit')['score'] == 50
    assert n.reputation(other, 'audit')['successes'] == 1
    with n.db:
        n.set_skills('owner', peer, ['audit'])
    assert not n.rank(n.peers('op'), lead, 'reconcile')[0]
    n.db.close()
    n = Engine(path)
    assert n.profile(peer)['skills'] == ['audit']
    assert n.profile(peer)['purpose'] == 'Review sales'
    with n.db:
        n.set_skills('owner', peer, ['reconcile'])
    assert n.reputation(peer, 'reconcile')['successes'] == 1
    n.db.close()


def test_shared_worker_cancellation_and_revocation(monkeypatch):
    monkeypatch.delenv('DUMROO_LOCAL_MODEL', raising=False)
    async def exercise():
        n = Engine(delay=.01)
        peer = n.create('peer','Shared','Compute','reconcile')
        n.create('auditor','Check','Audit','audit')
        leads = [n.create(owner,'Lead','Plan','coordinate',owner) for owner in ('a','b')]
        runs = [n.start(owner, lead) for owner, lead in zip(('a','b'),leads)]
        tasks = [asyncio.create_task(n.execute(run)) for run in runs]
        for _ in range(100):
            if len(n.rows('SELECT id FROM jobs')) == 4:
                break
            await asyncio.sleep(.002)
        assert n.reputation(peer,'reconcile')['busy'] == 2
        with pytest.raises(Refused):
            n.set_skills('peer',peer,['audit'])
        with pytest.raises(Refused):
            n.set_skills('a',peer,['audit'])
        n.stop('a',runs[0])
        await asyncio.gather(*tasks)
        assert [n.get(run)['state'] for run in runs] == ['cancelled','completed']
        assert n.reputation(peer,'reconcile')['successes'] == 1
        assert not n.rows("SELECT id FROM jobs WHERE state='open'")
        n.db.close()
    asyncio.run(exercise())


def test_permissions_api():
    with TestClient(build(), headers={'x-mesh':'1'}) as c:
        c.post('/api/demo')
        lead, peer = c.get('/api/state').json()['agents'][:2]
        def update(agent, skills):
            return c.post('/api/agents/'+agent['id']+'/skills',json={'skills':skills})
        assert update(peer,['audit']).status_code == 400
        assert update(lead,['execute']).status_code == 400
        assert update(lead,['audit','audit']).status_code == 400
        assert update(lead,[]).status_code == 422
        assert update(lead,['coordinate','audit']).is_success
        profile = c.get('/api/state').json()['agents'][0]
        assert set(profile['ratings']) == {'coordinate','audit'}
        assert profile['id'] == lead['id']
