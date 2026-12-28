import asyncio
import json
import time

from fastapi.testclient import TestClient
from backend.api import build
from backend.engine import Engine
from backend.planning import Goal, task_graph


def test_clarification_resumes_same_run_once():
    with TestClient(build(delay=0), headers={'x-mesh': '1'}) as client:
        client.post('/api/demo')
        lead = client.get('/api/state').json()['agents'][0]['id']
        run = client.post('/api/runs', json=dict(lead=lead, goal='testing task 1')).json()['id']
        url = '/api/runs/' + run

        def finished():
            for _ in range(100):
                result = client.get(url).json()
                if result['state'] != 'running':
                    return result
                time.sleep(.01)
            raise AssertionError('Timed out')

        waiting = finished()
        assert waiting['state'] == 'waiting' and not waiting['jobs']
        assert client.post(url+'/clarify/refunds').json()['id'] == run
        assert client.post(url+'/clarify/refunds').status_code == 400
        result = finished()
        assert result['report']['breakdown']['total'] == 300
        assert result['records'] == waiting['records']


def test_tool_requirements_and_combined_plan():
    n = Engine(delay=0)
    lead = n.seed('owner')

    def execute(goal):
        run = n.start('owner', lead, goal=goal, reported=1700)
        asyncio.run(n.execute(run))
        return n.get(run)

    assert execute('Reconcile sales')['state'] == 'completed'
    goal = 'Audit pending entries, itemize refunds and compare the previous report'
    blocked = execute(goal)
    assert blocked['state'] == 'failed'
    assert not n.rows('SELECT * FROM jobs WHERE run=?', blocked['id'])
    auditor = n.create('independent', 'Reviewer', 'Review', 'audit')
    n.set_skills('independent', auditor, ['audit'], ['pending'])
    completed = execute(goal)
    report = json.loads(completed['report'])
    assert report['pending'] == {'S3': 500}
    assert report['previous']['net'] == 1700
    assert report['breakdown']['total'] == 300
    assert n.one("SELECT agent FROM jobs WHERE run=? AND skill='audit'", completed['id'])['agent'] == auditor


def test_structured_plan_dependencies():
    goal = Goal(intent='audit', refunds=True, pending=True, compare_reports=False)
    graph = task_graph(goal)
    assert graph['verify'] == ['reconcile', 'audit']
    assert graph['report'] == ['refunds', 'pending']
    assert 'compare_reports' not in graph
