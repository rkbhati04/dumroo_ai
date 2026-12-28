import asyncio
import json
import pytest

from backend.engine import Engine, SCENARIOS
from backend.checks import fixture
from backend.common import Refused


def setup():
    n = Engine(delay=0)
    n.gateway.model = None
    lead = n.seed('me')
    return n,lead


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_scenarios(scenario):
    n,lead = setup()
    run = n.start('me',lead,scenario, records=fixture(400))
    asyncio.run(n.execute(run))
    r = n.get(run)
    assert r['state']=='completed'
    report = json.loads(r['report'])
    jobs = n.rows('SELECT * FROM jobs WHERE run=?',run)
    if scenario=='sales':
        assert report['net']==1600 and len(jobs)==2
        assert len({j['agent'] for j in jobs}|{lead})==3
    elif scenario=='bad-work':
        assert report['net']==1700
        assert [j['state'] for j in jobs]==['fail','pass','pass','pass']
        assert jobs[0]['agent']!=jobs[2]['agent']
    else:
        assert 'blocked' in report['summary'] and not jobs
    print(scenario,ascii(report['summary']))


def test_stop_during_work():
    async def exercise():
        n,lead = setup()
        run = n.start('me',lead)
        future = asyncio.create_task(n.execute(run))
        for _ in range(6):
            await asyncio.sleep(0)
            if n.rows('SELECT * FROM jobs'):
                break
        job = n.one('SELECT * FROM jobs LIMIT 1')
        with pytest.raises(Refused):
            n.stop('other',run)
        n.stop('me',run)
        await future
        assert n.get(run)['state']=='cancelled'
        with pytest.raises(Refused):
            n.adjudicate(job, True,{})
        assert not n.rows('SELECT * FROM memory')
    asyncio.run(exercise())


def test_discovery_and_failure():
    n,lead = setup()
    def run():
        rid = n.start('me',lead)
        asyncio.run(n.execute(rid))
        return n.get(rid)['state']
    assert run()=='completed'
    winner = n.one("SELECT agent FROM jobs WHERE skill='reconcile'")['agent']
    n.enable(n.profile(winner)['owner'],winner,False)
    assert run()=='completed'
    assert len(n.rows("SELECT DISTINCT agent FROM jobs WHERE skill='reconcile'"))==2
    auditor = next(a for a in n.peers('me') if a['skill']=='audit')
    n.enable(auditor['owner'],auditor['id'],False)
    assert run()=='failed'

