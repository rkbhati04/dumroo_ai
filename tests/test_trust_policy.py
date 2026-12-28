"""Trust policy regressions using the offline workflow and synthetic ledgers."""
import asyncio

import pytest

from backend.checks import fixture, version
from backend.engine import Engine
from backend.common import Refused
from backend.trust import work_key


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.delenv('DUMROO_LOCAL_MODEL', raising=False)
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    n = Engine(tmp_path / 'trust.db', delay=0)
    worker = n.create('worker', 'Worker', 'Compute', 'reconcile')
    n.create('auditor', 'Witness', 'Check', 'audit')
    yield n, worker
    n.db.close()


def run(n, lead, rows):
    rid = n.start(n.profile(lead)['owner'], lead, records=rows)
    asyncio.run(n.execute(rid))
    assert n.get(rid)['state'] == 'completed'


def test_equivalent_work_across_coordinators(team):
    n, worker = team
    first = n.create('op', 'One', 'Lead', 'coordinate')
    second = n.create('op', 'Two', 'Lead', 'coordinate')
    rows = fixture()
    renamed = [['new-' + key, *rest] for key, *rest in reversed(rows)]
    renamed.append(renamed[-1])
    assert version(renamed) != version(rows)
    assert work_key(rows) == work_key(renamed)
    run(n, first, rows)
    run(n, second, renamed)
    rating = n.reputation(worker, 'reconcile')
    assert rating['successes'] == rating['repeat_passes'] == rating['requesters'] == 1
    assert rating['score'] == pytest.approx(200 / 3)
    assert (rating['lower_bound'], rating['upper_bound']) == (20.65, 100)
    assert n.reputation(worker, 'audit')['confidence'] == 'untested'
    run(n, second, rows + [['another', 'sale', 'settled', 800]])
    assert n.reputation(worker, 'reconcile')['successes'] == 2


def test_credit_cap_and_owner_diversity(team):
    n, worker = team
    for owner, count, tier in [('one', 9, 'limited'), ('two', 8, 'developing'),
                               ('three', 4, 'established')]:
        lead = n.create(owner, 'Lead', 'Lead', 'coordinate')
        for i in range(count):
            run(n, lead, fixture(300+i))
        rating = n.reputation(worker, 'reconcile')
        assert rating['confidence'] == tier
        assert rating['capped_passes'] == 1 and rating['repeat_passes'] == 0
        if owner == 'one':
            assert rating['score'] == 90
    assert rating['evidence'] == 20 and rating['requesters'] == 3


def test_restart_backfill_preserves_jobs(team, tmp_path):
    n, worker = team
    lead = n.create('op', 'First', 'Lead', 'coordinate')
    for rows in [fixture(), fixture()[::-1], fixture(400)]:
        run(n, lead, rows)
    history = n.rows('SELECT * FROM jobs ORDER BY rowid')
    n.db.execute('DROP TABLE trust_inputs')
    n.db.close()
    for _ in range(2):
        restarted = Engine(tmp_path / 'trust.db', delay=0)
        try:
            assert restarted.rows('SELECT * FROM jobs ORDER BY rowid') == history
            assert len(restarted.rows('SELECT * FROM trust_inputs')) == 3
            rating = restarted.reputation(worker, 'reconcile')
            assert rating['successes'] == 2 and rating['repeat_passes'] == 1
        finally:
            restarted.db.close()


def test_equivalent_but_wrong_signed_version_is_rejected(team):
    n, worker = team
    lead = n.create('op', 'Lead', 'Plan', 'coordinate')
    rid = n.start('op', lead)
    job = n.assign(rid, worker, version(fixture()[::-1]))
    for passed in (True, False):
        with pytest.raises(Refused, match='version'):
            n.adjudicate(job, passed, {})
    assert n.reputation(worker, 'reconcile')['evidence'] == 0
