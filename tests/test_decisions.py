import asyncio

from backend.engine import Engine
from backend.gateway import Gateway, classify


def test_three_decisions_and_replay():
    n = Engine(delay=0)
    base = n.seed('owner')
    instructions = []

    async def model(text):
        instructions.append(text)
        return classify(text)

    n.gateway.choose = model
    run = n.start('owner',base,goal='Verify receipts and check duplicates')
    asyncio.run(n.execute(run))
    assert n.get(run)['state']=='completed'
    assert [classify(i) for i in instructions]==['audit','reconcile','audit']
    bad = n.start('owner',base,'bad-work')
    asyncio.run(n.execute(bad))
    event = n.one("SELECT detail FROM events WHERE run=? AND title='Trust replay' ORDER BY rowid",bad)
    assert 'After: Backup 50.00 / Decoy 33.33' in event['detail']


def test_unsupported_goal():
    n = Engine(delay=0)
    n.gateway.model = None
    run = n.start('owner',n.seed('owner'),goal='Send email')
    asyncio.run(n.execute(run))
    assert n.get(run)['state']=='failed'
    assert not n.rows('SELECT * FROM jobs')


def test_interrupted_run(tmp_path):
    path = tmp_path/'net.db'
    n = Engine(path)
    run = n.start('owner',n.seed('owner'))
    n.db.close()
    n = Engine(path)
    assert n.get(run)['state']=='interrupted'
    n.db.close()


def test_optional_local_model_contract(monkeypatch):
    import httpx
    monkeypatch.setenv('DUMROO_LOCAL_MODEL','fixture-model')

    async def stub(self,url,json):
        assert url=='http://127.0.0.1:11434/api/chat'
        assert json['messages'][-1]['content']=='Calculate net sales'
        return httpx.Response(200,request=httpx.Request('POST',url),
                              json={'message':{'content':'reconcile'}})

    monkeypatch.setattr(httpx.AsyncClient,'post',stub)
    assert asyncio.run(Gateway().choose('Calculate net sales'))=='reconcile'
