"""Trust is a view over adjudicated jobs, never an editable agent field."""
import json
from .store import Network, TOOLS, require, uid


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
        CREATE TABLE IF NOT EXISTS events(run TEXT, title TEXT, detail TEXT, kind TEXT, at REAL);
        UPDATE jobs SET state='interrupted' WHERE state='open';
        UPDATE runs SET state='interrupted' WHERE state='running';
        """)

    def set_skills(self, owner, agent, skills):
        current = self.owned(owner, agent)
        require(skills and len(set(skills)) == len(skills) and set(skills) <= TOOLS.keys(),
                'Choose distinct catalog skills')
        require(not self.rows("""SELECT id FROM runs WHERE state='running' AND
                (lead=? OR id IN (SELECT run FROM jobs WHERE agent=? AND state='open'))""",
                agent, agent), 'Stop active work before changing permissions')
        primary = current['skill'] if current['skill'] in skills else skills[0]
        self.db.execute('UPDATE agents SET skill=? WHERE id=?', (primary, agent))
        self.db.execute('DELETE FROM permissions WHERE agent=?', (agent,))
        self.db.executemany('INSERT INTO permissions VALUES(?,?)', [(agent, s) for s in skills])
        self.db.execute('INSERT INTO memory VALUES(?,?)',
                        (agent, 'Approved tools updated to ' + ', '.join(TOOLS[s] for s in skills)))

    def reputation(self, agent, skill):
        counts = {r['state']: r['n'] for r in self.rows(
            """SELECT state, count(*) n FROM (
                SELECT state FROM jobs WHERE agent=?1 AND skill=?2 AND state!='pass'
                UNION ALL
                SELECT state FROM jobs WHERE agent=?1 AND skill=?2 AND state='pass'
                GROUP BY lead,version,state
            ) GROUP BY state""", agent, skill)}
        s, f = counts.get('pass', 0), counts.get('fail', 0)
        return dict(score=100*(s+1)/(s+f+2), successes=s, failures=f, busy=counts.get('open', 0))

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
        before = self.reputation(job['agent'], job['skill'])['score']
        updated = self.db.execute("""UPDATE jobs SET state=?,evidence=? WHERE id=? AND state='open'
          AND agent=? AND version=? AND run=? AND lead=? AND skill=? AND run IN (SELECT id FROM runs WHERE state='running')""",
          (state, json.dumps(evidence), job['id'], job['agent'], job['version'], job['run'], job['lead'], job['skill']))
        require(updated.rowcount == 1, 'Assignment closed')
        after = self.reputation(job['agent'], job['skill'])['score']
        note = f"{job['skill']} {state} · {before:.2f} → {after:.2f}"
        if passed and before == after:
            note += ' (repeat verification, no extra credit)'
        self.db.execute('INSERT INTO memory VALUES(?,?)', (job['agent'], note))
        return note
