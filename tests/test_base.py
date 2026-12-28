import pytest
from backend.database import Network
from backend.common import Refused


def test_lifecycle(tmp_path):
    path = tmp_path / 'network.db'
    n = Network(path)
    with n.db:
        _, a = n.login('operator', 'example-one', True)
        _, b = n.login('tester', 'example-two', True)
        x = n.create(a, 'Planner', 'Plan', 'coordinate')
        y = n.create(b, 'Worker', 'Compute', 'reconcile')
        n.create(a, 'Auditor', 'Audit', 'audit')
        n.deliver(*n.sign(x, y, 'ping', 'hello'))
    n.db.close()
    n = Network(path)
    assert n.login('operator', 'example-one')[1] == a
    assert n.inbox(b, y)[0]['payload'] == 'hello'
    with pytest.raises(Refused):
        n.login('tester', 'wrong-password')
    for operation in [lambda: n.inbox(a, y), lambda: n.enable(a, y, False), lambda: n.recall(a, y)]:
        with pytest.raises(Refused):
            operation()
    n.enable(b, y, False)
    with pytest.raises(Refused, match='disabled'):
        n.deliver(*n.sign(x, y, 'ping', 'late'))
    n.db.close()
