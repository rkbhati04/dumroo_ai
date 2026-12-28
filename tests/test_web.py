import time
from fastapi.testclient import TestClient
from backend.api import build


def test_web(monkeypatch):
    monkeypatch.delenv('DUMROO_LOCAL_MODEL',raising=False)
    with TestClient(build(delay=.12)) as c:
        assert c.get('/').status_code==200
        assert c.get('/api/state').status_code==401
        assert c.post('/api/demo').status_code==403
        c.headers.update({'x-mesh':'1'})
        assert c.post('/api/demo').status_code==200
        initial = c.get('/api/state').json()
        assert len(initial['agents'])==4 and 'secret' not in str(initial)
        lead = initial['agents'][0]['id']
        task = {'lead':lead}
        run = c.post('/api/runs',json=task).json()['id']
        assert c.post('/api/runs/'+run+'/stop').is_success
        assert c.get('/api/runs/'+run).json()['state']=='cancelled'
        for mode in ('sales','impersonation','reviews','bad-work'):
            run = c.post('/api/runs',json=dict(task,scenario=mode)).json()['id']
            for _ in range(250):
                r = c.get('/api/runs/'+run).json()
                if r['state']!='running':
                    break
                time.sleep(.01)
            assert r['state']=='completed'
            if mode == 'sales':
                assert r['lead_name'] == initial['agents'][0]['name']
                deliveries = {job['skill']: [entry['action'] for entry in r['deliveries']
                                             if entry['job'] == job['id']]
                              for job in r['jobs']}
                assert deliveries['reconcile'][:2] == ['assignment', 'result']
                assert deliveries['audit'] == ['assignment', 'baseline', 'compare', 'verdict']
        assert c.post('/api/logout').is_success
        account = dict(name='operator',password='demo-only-test',signup=True)
        assert c.post('/api/login',json=account).is_success
        assert c.get('/api/runs/'+run).status_code==400
        assert c.post('/api/agents/'+lead+'/status',json=dict(active=False)).status_code==400
        new = c.post('/api/agents',json=dict(name='Nova',purpose='Check work',skill='audit')).json()['id']
        assert c.post('/api/agents/'+new+'/ping',json=dict(recipient=lead,message='Private')).status_code==400
        assert c.post('/api/logout').is_success
        assert c.post('/api/login',json=dict(account,signup=False)).is_success
        assert c.get('/api/agents/'+new+'/private').is_success

