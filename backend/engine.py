"""Staged execution. Stop and result transactions never interleave."""
import asyncio
import json
import time
import logging

from .agents import Coordinator, Reconciler, Auditor
from .gateway import Gateway
from .planning import task_graph
from .agents.tools import OPTIONS
from .selection import rank_for_task
from .memory import prior_outcome
from .checks import expected, check, version, verify_exchange, fixture
from .common import uid, require, Refused
from .trust import Registry
from .runtime import Action, Breakdown, Decisions, RefundRequest, authorize

SCENARIOS = ('sales','impersonation','reviews','bad-work')


class Engine(Registry):
    def __init__(self, path=':memory:', delay=1):
        super().__init__(path)
        self.gateway = Gateway()
        self.delay = delay

    def seed(self, owner):
        lead = self.create(owner,'Atlas','Plan and explain ledger tasks','coordinate',owner)
        for name, skill in [('Delta','reconcile'),('Cedar','reconcile'),('Iris','audit')]:
            self.create('test-'+uid(), name, 'Synthetic store '+skill, skill, owner)
        return lead

    def event(self, run, title, detail, kind='info'):
        self.db.execute('INSERT INTO events VALUES(?,?,?,?,?)', (run,title,detail,kind,time.time()))

    def get(self, run):
        return self.one('SELECT * FROM runs WHERE id=?',run)

    def start(self, owner, lead, scenario='sales', goal='Reconcile daily sales', reported=2000, records=None):
        a = self.owned(owner,lead)
        require(a['active'] and 'coordinate' in a['skills'], 'Select an active coordinator')
        require(scenario in SCENARIOS, 'Unknown scenario')
        require(not self.rows("SELECT id FROM runs WHERE owner=? AND state='running'",owner),
                'Stop the current run first')
        data = records if scenario=='sales' and records is not None else fixture()
        require(data, 'Empty ledger')
        expected(data)
        run = uid()
        with self.db:
            self.db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?)',
                (run,owner,lead,scenario,'running',json.dumps(data),goal if scenario=='sales'
                 else 'Reconcile daily sales',reported if scenario=='sales' else 2000,None,time.time()))
            self.event(run, a['name']+' received task', self.get(run)['goal'])
            if scenario != 'sales':
                for name, skill in [('Decoy','reconcile'),('Backup','reconcile'),('Witness','audit'),
                                    ('Alias A','reconcile'),('Alias B','reconcile'),('Alias C','reconcile')]:
                    self.create('lab-'+uid(),name,'Isolated attack fixture',skill,run)
        return run

    def close(self, run, state, detail):
        with self.db:
            if self.db.execute("UPDATE runs SET state=? WHERE id=? AND state='running'",
                               (state,run)).rowcount:
                self.db.execute("UPDATE jobs SET state=? WHERE run=? AND state='open'",(state,run))
                self.event(run, state.capitalize(), detail,'ok' if state=='completed' else 'warn')

    def stop(self, owner, run):
        require(self.get(run)['owner']==owner, 'Only the operator can stop this run')
        self.close(run,'cancelled','Operator stopped execution. Outstanding assignments revoked.')

    def active(self, run):
        r = self.get(run)
        require(r['state']=='running','Run already closed')
        require(self.profile(r['lead'])['active'],'Coordinator disabled')
        return r

    def lab(self, run):
        return {r['name']:self.profile(r['id']) for r in self.rows('SELECT id,name FROM agents WHERE scope=?',run)}

    def challenge(self, r):
        run, mode = r['id'], r['scenario']
        lab = self.lab(run)
        target = lab['Backup']['id']
        before = self.reputation(target,'reconcile')['score']
        if mode=='impersonation':
            packets = [self.sign(lab['Decoy']['id'], r['lead'],'ping',{},claim=target)]
        else:
            packets = [self.sign(lab['Alias '+x]['id'],target,'review',{'rating':5}) for x in 'ABC']
        rejected = 0
        for packet in packets:
            try:
                self.deliver(*packet)
            except Refused as exc:
                rejected += 1
                self.event(run, 'Forged identity' if mode=='impersonation' else 'Unsolicited five-star review',
                           str(exc),'warn')
        after = self.reputation(target,'reconcile')['score']
        report = dict(summary=f'{rejected}/{len(packets)} blocked. Target {before:.2f} → {after:.2f}. '
                              'No verified work. Sender scores unchanged.')
        self.db.execute('UPDATE runs SET report=? WHERE id=?',(json.dumps(report),run))
        return rejected==len(packets), report['summary']

    def choose(self,r,skill,attempt,excluded,graph):
        run = r['id']
        if r['scenario']=='bad-work':
            lab = self.lab(run)
            # Control availability in a fresh isolated lab, never override ranking.
            lab['Backup']['active'] = bool(attempt)
            pool = [lab[k] for k in ('Decoy','Backup','Witness')]
        else:
            pool = self.peers(r['owner'])
        eligible, blocked = self.rank(pool, r['lead'], skill, excluded)
        ranked = rank_for_task(self, eligible, blocked, r['lead'], skill, graph)
        reasons = ', '.join(f"{a['name']} {a['selection']:.2f} (trust {a['score']:.2f})"
                            for a in ranked)
        self.event(run, 'Discovery · '+skill, (reasons or 'No match')+
                   '. Excluded: '+(', '.join(blocked) or 'none'))
        return ranked

    def team(self, r, attempt, excluded, graph):
        workers = self.choose(r, 'reconcile', attempt, excluded, graph)
        auditors = self.choose(r, 'audit', attempt, excluded, graph)
        pair = None
        best = -1
        for worker in workers:
            auditor = next((a for a in auditors if a['owner'] != worker['owner']), None)
            if not auditor:
                self.event(r['id'], 'Provider skipped',
                           worker['name']+' has no available independent auditor.', 'warn')
                continue
            score = worker['selection'] + auditor['selection']
            if score > best:
                pair = worker, auditor
                best = score
        if not pair:
            return None, None
        for agent, skill in zip(pair, ('reconcile', 'audit')):
            factors = ', '.join(f'{name} {points:.2f}' for name, points in agent['factors'].items())
            self.event(r['id'], 'Selected · '+skill,
                       f"{agent['name']} · {agent['selection']:.2f}/100 · "+factors)
        return pair

    def exchange(self, job, action, data, reverse=False):
        sender, recipient = job['agent'], job['lead']
        if reverse:
            sender, recipient = recipient,sender
        scope = {k:job[k] for k in ('id','run','version')}
        current = self.one('SELECT * FROM jobs WHERE id=?',job['id'])
        request = Action(name=action, recipient=recipient, run=job['run'],
                         assignment=job['id'], version=job['version'])
        authorize(self, request, current, reverse, data)
        require(sender == (current['lead'] if reverse else current['agent']), 'Wrong sender')
        packet = self.sign(sender,recipient,action,dict(scope,data=data))
        verify_exchange(self,packet,current,action,job['skill'],reverse)
        self.db.execute('INSERT INTO deliveries VALUES(?,?)', (job['id'], action))
        return json.loads(json.dumps(packet[0]['payload']['data']))

    def follow_up(self, r, lead, calculator, job, result, records, truth, graph):
        prior = (prior_outcome(self, r['owner'], r['lead'], job['version'])
                 if r['scenario'] == 'sales' and 'compare_reports' in self.profile(r['lead'])['extras'] else None)
        decision = lead.follow_up(result, r['reported'], prior)
        extra = {}
        if 'compare_reports' in graph:
            require(prior, 'Previous report unavailable')
            extra['previous'] = prior.model_dump()
            self.event(r['id'], 'Reports compared', f'Previous reported sales ₹{prior.reported:,}.')
        if 'refunds' in graph:
            decision = 'inspect_refunds'
        elif 'compare_reports' in graph:
            return extra
        if decision == 'match':
            self.event(r['id'], 'Totals match', 'No additional explanation needed.')
            return {}
        if decision == 'compare_reports':
            self.event(r['id'], 'Reported figure changed',
                       f"Same verified ledger as {prior.run[:8]}. Reported amount changed "
                       f"from ₹{prior.reported:,} to ₹{r['reported']:,}.")
            return dict(previous=prior.model_dump())
        require(decision == 'inspect_refunds', 'Unsupported follow-up')
        if 'refunds' not in self.profile(job['agent'])['extras']:
            self.event(r['id'], 'Refund details skipped', 'Provider has no itemization permission.')
            return {}
        request = RefundRequest(difference=r['reported'] - truth['net'])
        self.exchange(job, 'request_refunds', request.model_dump(), True)
        breakdown = Breakdown.model_validate(self.exchange(job, 'refunds', calculator.refunds(records)))
        refunds = {k: -v for k, v in truth['items'].items() if v < 0}
        require(breakdown.refunds == refunds and breakdown.total == sum(refunds.values()),
                'Refund breakdown inconsistent')
        self.event(r['id'], 'Refund breakdown verified',
                   f"Gap ₹{request.difference:,}. Checked {len(refunds)} settled refunds "
                   f"worth ₹{breakdown.total:,} against the original ledger.")
        return dict(extra, breakdown=breakdown.model_dump())

    def replay(self, r, worker, before):
        """Compare the same available peers on both sides of one verified outcome."""
        if r['scenario']=='bad-work':
            lab = self.lab(r['id'])
            pool = [lab['Backup'],lab['Decoy']]
        else:
            pool = [a for a in self.peers(r['owner']) if 'reconcile' in a['skills'] and a['active']]
        ranked, _ = self.rank(pool,r['lead'],'reconcile')

        def snapshot(previous):
            def score(a):
                if previous and a['id']==worker['id']:
                    return before
                return a['score']
            order = sorted(ranked,key=lambda a:(-score(a),a['busy'],a['id']))
            return ' / '.join(f"{a['name']} {score(a):.2f}" for a in order)
        self.event(r['id'],'Trust replay',f"With current peers available, before: {snapshot(True)}. After: {snapshot(False)}.")

    async def execute(self, run, gemini=False):
        try:
            await self.workflow(run, gemini)
        except Refused as exc:
            self.close(run,'failed',str(exc))
        except Exception:
            logging.exception('Execution error on %s',run)
            self.close(run,'failed','Execution error. Check local model configuration and server log.')

    async def workflow(self, run, gemini=False):
        r = self.active(run)
        await asyncio.sleep(self.delay)
        self.active(run)
        if r['scenario'] in ('reviews','impersonation'):
            with self.db:
                protected, message = self.challenge(r)
                self.close(run,'completed' if protected else 'failed',message)
            return
        lead = Coordinator()
        decisions = Decisions(self.gateway, gemini and r['scenario'] == 'sales')
        try:
            goal = await lead.plan(r['goal'], decisions)
        finally:
            if decisions.modes and self.get(run)['state'] == 'running':
                with self.db:
                    self.event(run, 'Goal interpretation', decisions.modes[0])
        self.active(run)
        if goal.intent == 'clarify':
            self.close(run, 'waiting', 'Choose what you want the agents to do.')
            return
        intent = goal.intent
        graph = task_graph(goal)
        records = json.loads(r['records'])
        v = version(records)
        with self.db:
            steps = ['Calculate sales and independently audit the ledger', 'Verify both results']
            steps.extend(OPTIONS[key][1] for key in graph if key in OPTIONS)
            steps.append('Publish report')
            self.event(run, 'Plan · '+intent, ' → '.join(steps))
        if goal.compare_reports:
            require('compare_reports' in self.profile(r['lead'])['extras'],
                    'Approve Compare previous reports for the coordinator.')
            require(prior_outcome(self, r['owner'], r['lead'], v),
                    'A previous verified report for this ledger is required.')
        excluded = set()
        for attempt in range(2):
            await asyncio.sleep(self.delay)
            self.active(run)
            with self.db:
                worker, auditor = self.team(r, attempt, excluded, graph)
            require(worker and auditor, 'No independent team with the required tools. See discovery details.')
            with self.db:
                jobs = [self.assign(run, worker['id'], v, 'reconcile'),
                        self.assign(run, auditor['id'], v, 'audit')]
                assignments = [self.exchange(j,'assignment',dict(instruction=instruction,ledger=records),True)
                               for j,instruction in zip(jobs,lead.delegate(intent))]
                self.event(run,'Signed assignments',worker['name']+' calculates. '+auditor['name']+' independently verifies.')
            calculator, audit = Reconciler(), Auditor()
            inputs = await asyncio.gather(calculator.accept(assignments[0], decisions),
                                          audit.accept(assignments[1], decisions))
            await asyncio.sleep(self.delay)
            self.active(run)
            require(all(version(data)==v for data in inputs), 'Input version mismatch')
            baseline = audit.inspect(inputs[1])
            with self.db:
                self.event(run, 'Specialist decisions', ' / '.join(decisions.modes[-2:]))
                self.exchange(jobs[1],'baseline',baseline)
                self.event(run,'Independent baseline',f"{auditor['name']} recorded ₹{baseline['net']:,} before seeing the result.")
            await asyncio.sleep(self.delay)
            self.active(run)
            malicious = r['scenario']=='bad-work' and worker['name']=='Decoy'
            result = calculator.calculate(inputs[0],malicious)
            with self.db:
                result = self.exchange(jobs[0],'result',result)
                proposal = self.exchange(jobs[1],'compare',result,True)
                verdict = self.exchange(jobs[1],'verdict',audit.evaluate(proposal))
                self.event(run,worker['name']+' submitted',f"₹{result['net']:,} · {auditor['name']} "+
                           ('approved' if verdict['approved'] else 'rejected'),'info' if verdict['approved'] else 'warn')
            await asyncio.sleep(self.delay)
            self.active(run)
            with self.db:
                ok, audited, truth = check(records,result,verdict)
                if ok and audited:
                    extra = self.follow_up(r, lead, calculator, jobs[0], result, records, truth, graph)
                    if 'pending' in self.profile(jobs[1]['agent'])['extras']:
                        pending = audit.pending(inputs[1])
                        expected_pending = {records[i][0]: records[i][3]
                                            for i, reason in truth['skipped'] if reason == 'pending'}
                        require(pending == expected_pending, 'Pending entries inconsistent')
                        extra['pending'] = pending
                        self.event(run, 'Pending entries checked',
                                   f"{len(pending)} pending entries excluded from net sales.")
                previous = self.reputation(worker["id"],"reconcile")["score"]
                for a,j,passed,evidence in zip((worker,auditor),jobs,(ok,audited),(result,verdict)):
                    note = self.adjudicate(j,passed,evidence)
                    self.event(run,a['name']+' · trust',note,'ok' if passed else 'warn')
                    if not passed:
                        excluded.add(a['id'])
                self.replay(r,worker,previous)
                if ok and audited:
                    outputs = {'refunds': 'breakdown', 'pending': 'pending', 'compare_reports': 'previous'}
                    require(all(outputs[key] in extra for key in graph['report'] if key in outputs),
                            'Incomplete task plan')
                    report = lead.report(result,r['reported'])
                    report.update(extra)
                    require(report['net']==truth['net'] and report['difference']==r['reported']-truth['net'],
                            'Report inconsistent')
                    self.db.execute('UPDATE runs SET report=? WHERE id=?',(json.dumps(report),run))
                    self.remember(r['lead'], 'Reports',
                                  f"Net ₹{report['net']:,} · " + report['summary'], run)
                    self.close(run,'completed',report['summary'])
                    return
                self.event(run,'Report withheld',f"Expected ₹{truth['net']:,}. Check ledger entries "+
                           ', '.join(k for k,n in truth['items'].items() if result['items'].get(k)!=n)+
                           ('. Seeking a replacement.' if not attempt else '. Retry budget exhausted.'),'warn')
        self.close(run,'failed','No verified report after two attempts.')
