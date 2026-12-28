import pytest
from backend.trust import Registry
from backend.common import Refused


def test_rank_from_evidence():
    n = Registry()
    lead = n.create('op','lead','lead','coordinate')
    a,b = [n.create(i,i,i,'reconcile') for i in ('a','b')]
    n.create('a','check','check','audit')
    n.db.execute("INSERT INTO runs(id,lead,state) VALUES('r',?,'running')", (lead,))
    def ranking():
        return n.rank(n.peers('op'), lead,'reconcile')[0]
    a,b = [r['id'] for r in ranking()]
    job = n.assign('r',a,'fixture')
    assert ranking()[0]['id'] == b
    n.adjudicate(job,False,{'test':True})
    assert ranking()[0]['id'] == b and ranking()[1]['score'] == pytest.approx(100/3)
    assert n.reputation(a,'audit')['score'] == 50
    with pytest.raises(Refused):
        n.adjudicate(job,True,{})
    assert not n.rank(n.peers('op'),lead,'audit',independent_of='a')[0]
    n.enable(n.profile(b)['owner'],b,False)
    assert ranking()[0]['id'] == a
    assert n.rank(n.peers('op'),lead,'reconcile',[a])[0] == []

