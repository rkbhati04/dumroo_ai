"""Trust is a view over adjudicated jobs, never an editable agent field."""
import json
from math import sqrt

from .checks import version as ledger_version
from .agents.tools import OPTIONS, TOOLS
from .common import require, uid
from .database import Network


MAX_PASSES_PER_OWNER = 8


def work_key(records):
    """Group equivalent work for credit only. Signed messages keep their exact input version."""
    # Validation has already rejected conflicting IDs. Preserve two distinct sales of
    # the same amount while collapsing repeated copies of the same transaction.
    unique = {code: (kind, status, amount) for code, kind, status, amount in records}
    return ledger_version(sorted(unique.values()))


def evidence_summary(successes, failures, requesters):
    """Describe evidence breadth and the Wilson interval of the credited pass rate."""
    n = successes + failures
    if not n:
        return dict(evidence=0, confidence='untested', lower_bound=0.0, upper_bound=100.0)
    z = 1.96
    center = successes + z*z/2
    margin = z * sqrt(successes*failures/n + z*z/4)
    scale = 100 / (n + z*z)
    confidence = 'limited'
    if n >= 20 and requesters >= 3:
        confidence = 'established'
    elif n >= 5 and requesters >= 2:
        confidence = 'developing'
    return dict(evidence=n, confidence=confidence,
                lower_bound=round(max(0.0, (center-margin)*scale), 2),
                upper_bound=round(min(100.0, (center+margin)*scale), 2))


class Registry(Network):
    def __init__(self, path=':memory:'):
        super().__init__(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(
          id TEXT PRIMARY KEY,owner TEXT,lead TEXT,scenario TEXT,state TEXT,records TEXT,
          goal TEXT,reported INTEGER,report TEXT,created REAL);
        CREATE TABLE IF NOT EXISTS jobs(
          id TEXT PRIMARY KEY,run TEXT REFERENCES runs(id),lead TEXT,agent TEXT,
          skill TEXT,version TEXT,state TEXT,evidence TEXT);
        CREATE TABLE IF NOT EXISTS deliveries(
          job TEXT REFERENCES jobs(id), action TEXT, PRIMARY KEY(job,action));
        CREATE INDEX IF NOT EXISTS by_agent ON jobs(agent,skill,state);
        CREATE TABLE IF NOT EXISTS trust_inputs(
          run TEXT PRIMARY KEY REFERENCES runs(id), work_key TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(run TEXT, title TEXT, detail TEXT, kind TEXT, at REAL);
        UPDATE jobs SET state='interrupted' WHERE state='open';
        UPDATE runs SET state='interrupted' WHERE state='running';
        """)
        # Backfill existing passed runs once, without changing their signed records or history.
        with self.db:
            for row in self.db.execute("""
                SELECT r.id, r.records FROM runs r
                WHERE r.records IS NOT NULL AND NOT EXISTS
                    (SELECT 1 FROM trust_inputs t WHERE t.run=r.id)
                AND r.id IN (SELECT run FROM jobs WHERE state='pass')
            """):
                self._index_work(row['id'], row['records'])

    def _index_work(self, run, records):
        self.db.execute('INSERT OR IGNORE INTO trust_inputs VALUES(?,?)',
                        (run, work_key(json.loads(records))))

    def set_skills(self, owner, agent, skills, extras=None):
        current = self.owned(owner, agent)
        require(skills and len(set(skills)) == len(skills) and set(skills) <= TOOLS.keys(),
                'Choose distinct catalog skills')
        require(not self.rows("""SELECT id FROM runs WHERE state='running' AND
                (lead=? OR id IN (SELECT run FROM jobs WHERE agent=? AND state='open'))""",
                agent, agent), 'Stop active work before changing permissions')
        if extras is None:
            extras = [key for key in current['extras'] if OPTIONS[key][0] in skills]
        require(len(set(extras)) == len(extras) and
                all(key in OPTIONS and OPTIONS[key][0] in skills for key in extras),
                'Choose tools for approved skills only')
        primary = current['skill'] if current['skill'] in skills else skills[0]
        self.db.execute('UPDATE agents SET skill=? WHERE id=?', (primary, agent))
        self.db.execute('DELETE FROM permissions WHERE agent=?', (agent,))
        self.db.executemany('INSERT INTO permissions VALUES(?,?)', [(agent, s) for s in skills])
        self.db.execute('DELETE FROM extras WHERE agent=?', (agent,))
        self.db.executemany('INSERT INTO extras VALUES(?,?)', [(agent, key) for key in extras])
        names = [TOOLS[s] for s in skills] + [OPTIONS[key][1] for key in extras]
        self.remember(agent, 'Permissions', 'Approved tools · ' + ', '.join(names))

    def reputation(self, agent, skill):
        groups = self.rows("""
            SELECT COUNT(CASE WHEN j.state='pass' THEN 1 END) AS passes,
                   COUNT(DISTINCT CASE WHEN j.state='pass' THEN t.work_key END) AS distinct_work,
                   COUNT(CASE WHEN j.state='fail' THEN 1 END) AS failures,
                   COUNT(CASE WHEN j.state='open' THEN 1 END) AS busy
              FROM jobs j JOIN runs r ON r.id=j.run
              JOIN agents requester ON requester.id=r.lead
              LEFT JOIN trust_inputs t ON t.run=j.run
             WHERE j.agent=? AND j.skill=? AND j.state IN ('pass','fail','open')
             GROUP BY requester.owner
        """, agent, skill)
        s = sum(min(row['distinct_work'], MAX_PASSES_PER_OWNER) for row in groups)
        f = sum(row['failures'] for row in groups)
        requesters = sum(1 for row in groups if row['distinct_work'] or row['failures'])
        return dict(score=100*(s+1)/(s+f+2), successes=s, failures=f,
                    busy=sum(row['busy'] for row in groups), requesters=requesters,
                    repeat_passes=sum(row['passes']-row['distinct_work'] for row in groups),
                    capped_passes=sum(row['distinct_work'] for row in groups)-s,
                    **evidence_summary(s, f, requesters))

    def peers(self, owner):
        return [self.profile(r['id']) for r in self.rows(
            "SELECT id FROM agents WHERE scope='public' OR scope=? ORDER BY rowid", owner)]

    def rank(self, pool, lead, skill, excluded=(), independent_of=None):
        candidates, rejected = [], []
        for a in pool:
            reason = None
            if not a['active']:
                reason = 'disabled'
            elif skill not in a['skills']:
                reason = 'skill mismatch'
            elif a['id'] == lead or a['id'] in excluded:
                reason = 'already involved'
            elif a['owner'] == independent_of:
                reason = 'same owner as provider'
            if reason:
                rejected.append(f"{a['name']} ({reason})")
            else:
                candidates.append({**a, **self.reputation(a['id'], skill)})
        candidates.sort(key=lambda a: (-a['score'], a['busy'], a['id']))
        return candidates, rejected

    def assign(self, run, agent, version, skill=None):
        parent = self.one("SELECT * FROM runs WHERE id=? AND state='running'", run)
        worker = self.profile(agent)
        require(worker['active'] and self.profile(parent['lead'])['active'], 'Agent disabled')
        skill = skill or worker['skill']
        require(skill in worker['skills'] and skill in ('reconcile', 'audit')
                and parent['lead'] != agent, 'Unapproved assignment')
        require(not self.rows("""SELECT j.id FROM jobs j JOIN agents a ON a.id=j.agent
            WHERE j.run=? AND j.state='open' AND (j.skill=? OR a.owner=?)""",
            run, skill, worker['owner']), 'Independent assignments required')
        job = dict(id=uid(), run=run, lead=parent['lead'], agent=agent,
                   skill=skill, version=version, state='open')
        self.db.execute('INSERT INTO jobs VALUES(:id,:run,:lead,:agent,:skill,:version,:state,NULL)', job)
        return job

    def adjudicate(self, job, passed, evidence):
        """Called only by the service verifier inside the result transaction."""
        state = 'pass' if passed else 'fail'
        require(self.profile(job['agent'])['active'], 'Agent disabled')
        before = self.reputation(job['agent'], job['skill'])
        parent = self.one('SELECT records FROM runs WHERE id=? AND lead=?',
                          job['run'], job['lead'])
        if parent['records'] is not None:
            require(ledger_version(json.loads(parent['records'])) == job['version'],
                    'Unverified ledger version')
        elif passed:
            require(False, 'Missing ledger for positive credit')
        updated = self.db.execute("""UPDATE jobs SET state=?,evidence=? WHERE id=? AND state='open'
          AND agent=? AND version=? AND run=? AND lead=? AND skill=? AND run IN (SELECT id FROM runs WHERE state='running')""",
          (state, json.dumps(evidence), job['id'], job['agent'], job['version'], job['run'], job['lead'], job['skill']))
        require(updated.rowcount == 1, 'Assignment closed')
        if passed:
            self._index_work(job['run'], parent['records'])
        after = self.reputation(job['agent'], job['skill'])
        note = f"{job['skill']} {state} · {before['score']:.2f} → {after['score']:.2f}"
        if after['repeat_passes'] > before['repeat_passes']:
            note += ' (equivalent work for this owner, no extra credit)'
        elif after['capped_passes'] > before['capped_passes']:
            note += f' (owner limit of {MAX_PASSES_PER_OWNER} credits reached)'
        note += f" · Scored outcomes {after['evidence']} · Requesting owners {after['requesters']}"
        self.remember(job['agent'], 'Verified work', note, job['run'])
        return note
