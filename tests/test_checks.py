import pytest
from backend.database import Network
from backend.common import Refused
from backend.checks import fixture, expected, check, verify_exchange, version


def test_impersonation():
    n = Network()
    victim, rogue, lead = [n.create(i, i, i, 'reconcile') for i in ['victim', 'fake', 'lead']]
    with pytest.raises(Refused, match='Signature'):
        n.deliver(*n.sign(rogue, lead, 'ping', {}, claim=victim))
    assert n.inbox('lead', lead) == []


def test_fake_reviews():
    n = Network()
    target = n.create('owner', 'target', 'target', 'audit')
    for name in ['fake1','fake2','fake3']:
        fake = n.create(name, name, name, 'reconcile')
        with pytest.raises(Refused, match='permissions'):
            n.deliver(*n.sign(fake, target, 'review', {'rating':5}))
    assert n.inbox('owner', target) == []


def test_bad_work():
    data = fixture()
    good = expected(data)
    assert good['net'] == 1700
    assert expected(fixture(400))['net'] == 1600
    bad = dict(good, net=2000)
    assert check(data, bad, dict(expected=good, approved=False))[:2] == (False, True)
    assert check(data, bad, dict(expected=good, approved=True))[:2] == (False, False)
    with pytest.raises(Refused):
        expected(data + [['S2','sale','settled',666]])


def test_assignment_and_replay():
    n = Network()
    lead = n.create('a','Lead','Plan','coordinate')
    worker = n.create('b','Worker','Compute','reconcile')
    scope = dict(id='task', run='run', version=version(fixture()))
    job = dict(scope, lead=lead, agent=worker, state='open')
    def send(payload):
        return n.sign(worker, lead, 'result', payload)
    with pytest.raises(Refused, match='scope'):
        verify_exchange(n, send(dict(scope, run='other')), job, 'result', 'reconcile')
    packet = send(scope)
    verify_exchange(n, packet, job, 'result', 'reconcile')
    with pytest.raises(Refused, match='Replay'):
        verify_exchange(n, packet, job, 'result', 'reconcile')
