import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.api import build
from backend.checks import fixture, version
from backend.engine import Engine
from backend.runtime import Decisions
from backend.memory import prior_outcome
from backend.common import Refused


@pytest.fixture
def network(monkeypatch):
    monkeypatch.delenv('DUMROO_LOCAL_MODEL', raising=False)
    n = Engine(delay=0)
    yield n, n.seed('owner')
    n.db.close()


def finish(n, lead, **options):
    run = n.start('owner', lead, **options)
    asyncio.run(n.execute(run))
    return n.get(run)


def test_pair_search(network):
    n, lead = network
    first, second = n.rank(n.peers('owner'), lead, 'reconcile')[0]
    audit = n.rank(n.peers('owner'), lead, 'audit')[0][0]
    n.enable(audit['owner'], audit['id'], False)
    n.create(first['owner'], 'Second check', 'Review', 'audit')
    r = finish(n, lead)
    assert r['state'] == 'completed'
    assert n.one("SELECT agent FROM jobs WHERE skill='reconcile'")['agent'] == second['id']
    assert n.rows("SELECT * FROM events WHERE title='Provider skipped'")
    n.enable(second['owner'], second['id'], False)
    failed = finish(n, lead)
    assert failed['state'] == 'failed'
    assert not n.rows('SELECT * FROM jobs WHERE run=?', failed['id'])


def test_credit_memory_and_branches(network):
    n, lead = network
    for _ in range(3):
        r = finish(n, lead)
        assert json.loads(r['report'])['breakdown']['total'] == 300
    assert len(n.rows('SELECT * FROM jobs')) == 6
    worker = n.one("SELECT agent FROM jobs WHERE skill='reconcile'")['agent']
    assert n.reputation(worker, 'reconcile')['successes'] == 1
    with pytest.raises(Refused):
        prior_outcome(n, 'another', lead, version(fixture()))
    changed = finish(n, lead, reported=1800)
    assert json.loads(changed['report'])['previous']['run'] == r['id']
    clean = finish(n, lead, reported=1700)
    assert n.rows("SELECT * FROM events WHERE run=? AND title='Totals match'", clean['id'])
    assert n.reputation(worker, 'reconcile')['successes'] == 1
    finish(n, lead, records=fixture(400))
    assert n.reputation(worker, 'reconcile')['successes'] == 2


def test_correction_keeps_failure(network, monkeypatch):
    from backend.agents import Reconciler
    n, lead = network
    def rank():
        return [a['id'] for a in n.rank(n.peers('owner'), lead, 'reconcile')[0]]
    a, b = rank()
    calculate = Reconciler.calculate
    monkeypatch.setattr(Reconciler, 'calculate', lambda self, data, _: calculate(self, data, True))
    r = finish(n, lead)
    assert r['state'] == 'failed'
    assert n.reputation(a, 'reconcile')['failures'] == 1
    assert n.reputation(b, 'reconcile')['failures'] == 1
    assert n.reputation(n.one("SELECT agent FROM jobs WHERE skill='audit'")['agent'], 'audit')['successes'] == 1
    monkeypatch.setattr(Reconciler, 'calculate', calculate)
    finish(n, lead)
    assert n.reputation(a, 'reconcile')['successes'] == 1
    assert n.reputation(a, 'reconcile')['failures'] == 1


def test_action_guards(network):
    n, lead = network
    run = n.start('owner', lead)
    worker = n.rank(n.peers('owner'), lead, 'reconcile')[0][0]
    job = n.assign(run, worker['id'], version(fixture()))
    with pytest.raises(ValidationError):
        n.exchange(job, 'score', {})
    for action in ['baseline', 'result']:
        with pytest.raises(Refused):
            n.exchange(job, action, {})
    with pytest.raises(Refused):
        n.exchange(job, 'assignment', {'ledger': fixture(400)}, True)
    with pytest.raises(Refused):
        n.exchange(dict(job, agent=lead), 'assignment', {'ledger': fixture()}, True)
    n.stop('owner', run)
    with pytest.raises(Refused):
        n.exchange(job, 'assignment', {'ledger': fixture()}, True)
    assert not n.rows('SELECT * FROM deliveries')


def test_timeout_and_limit(network):
    n, lead = network
    async def timeout(text):
        raise TimeoutError
    n.gateway.choose = timeout
    assert finish(n, lead)['state'] == 'completed'
    assert n.rows("SELECT * FROM events WHERE detail LIKE '%fallback%'")
    choices = Decisions(n.gateway)
    async def exhaust():
        for _ in range(5):
            await choices.choose('audit')
        with pytest.raises(Refused):
            await choices.choose('audit')
    asyncio.run(exhaust())


def test_custom_ledger(network):
    with TestClient(build(delay=0), headers={'x-mesh': '1'}) as client:
        client.post('/api/demo')
        lead = client.get('/api/state').json()['agents'][0]['id']
        sale = dict(code='x', kind='sale', status='settled', amount=900)
        refund = dict(sale, code='y', kind='refund', amount=80)
        def submit(rows):
            return client.post('/api/runs', json=dict(lead=lead, records=rows))
        assert submit([sale, dict(sale, amount=500)]).status_code == 400
        assert submit([dict(sale, amount=True)]).status_code == 422
        assert submit([sale]*251).status_code == 422
        run = submit([sale, refund, refund]).json()['id']
        for _ in range(100):
            r = client.get('/api/runs/'+run).json()
            if r['state'] != 'running':
                break
            time.sleep(.02)
        assert r['report']['net'] == 820
        assert r['report']['breakdown']['refunds'] == {'y': 80}


def test_rerank_after_one_failure(network, monkeypatch):
    from backend.agents import Reconciler
    n, lead = network
    def rank():
        return [a['id'] for a in n.rank(n.peers('owner'), lead, 'reconcile')[0]]
    a, b = rank()
    calculate = Reconciler.calculate
    calls = []
    def first_wrong(self, data, _):
        calls.append(rank())
        return calculate(self, data, len(calls) == 1)
    monkeypatch.setattr(Reconciler, 'calculate', first_wrong)
    run = finish(n, lead)
    assert run['state'] == 'completed'
    assert calls[1] == [b, a]
    assert rank() == [b, a]
    assert n.reputation(a, 'reconcile')['failures'] == 1
