"""Bounded agents. Model choices cannot grant permissions or determine scores."""
import asyncio
from collections import Counter
import math
import os
import re

import httpx

from .store import canonical, require


TRAIN = {
    'reconcile': ['reconcile daily sales refunds ledger', 'compare net sales with reported amount',
                  'calculate revenue after refunds', 'explain discrepancy in store totals'],
    'audit': ['verify independent audit records', 'check ledger for errors and duplicates',
              'audit receipts sales totals', 'validate submitted calculation'],
    'unsupported': ['send email transfer money publish message', 'schedule meeting write software',
                    'delete files execute command', 'weather news forecast']
}


def words(text):
    return re.findall('[a-z]+', text.lower())


COUNTS = {label: Counter(words(' '.join(examples))) for label, examples in TRAIN.items()}
VOCAB = set().union(*COUNTS.values())


def classify(text):
    """Multinomial naive Bayes with uniform priors and add-one smoothing."""
    tokens = [t for t in words(text) if t in VOCAB]
    if not tokens:
        return 'unsupported'
    def likelihood(label):
        c = COUNTS[label]
        return sum(math.log((c[w]+1)/(c.total()+len(VOCAB))) for w in tokens)
    return max(COUNTS, key=likelihood)


class Gateway:
    def __init__(self):
        self.model = os.getenv('DUMROO_LOCAL_MODEL')
        self.slots = asyncio.Semaphore(2)

    async def choose(self, instruction):
        if not self.model:
            return classify(instruction)
        async with self.slots:
            async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
                response = await client.post('http://127.0.0.1:11434/api/chat', json={
                    'model': self.model, 'stream': False, 'options': {'temperature': 0, 'num_predict': 12},
                    'messages': [
                        {'role':'system','content':'Classify the task. Reply with one word only: reconcile for sales calculation, audit for independent verification, unsupported otherwise.'},
                        {'role':'user','content':instruction}]})
                response.raise_for_status()
                return response.json()['message']['content'].strip().lower()


class Coordinator:
    async def plan(self, goal, gateway):
        intent = await gateway.choose(goal)
        require(intent in ('audit','reconcile'), 'Provide a sales reconciliation or audit goal')
        return intent

    def delegate(self, intent):
        compute = 'Calculate net revenue after refunds and reconcile sales'
        review = 'Independently audit receipts and validate submitted calculation'
        if intent == 'audit':
            review = 'Check records for errors and duplicates and verify receipts'
        return compute, review

    def follow_up(self, result, reported, prior):
        gap = reported - result['net']
        if not gap:
            return 'match'
        if prior and prior.net == result['net'] and prior.reported != reported:
            return 'compare_reports'
        return 'inspect_refunds'

    def report(self, result, reported):
        net = result['net']
        difference = reported-net
        refunds = -sum(n for n in result['items'].values() if n < 0)
        reason = 'Reported total matches the ledger.'
        if difference:
            direction = 'above' if difference > 0 else 'below'
            reason = f'Reported sales are ₹{abs(difference):,} {direction} verified net sales.'
            if difference == refunds:
                reason += ' The gap equals settled refunds.'
        return dict(net=net, difference=difference, details=result, summary=reason)


class Specialist:
    async def accept(self, assignment, gateway):
        """Each participant interprets its own signed instruction before using its tool."""
        intent = await gateway.choose(assignment['instruction'])
        require(intent == self.skill, 'Specialist declined an incompatible instruction')
        return assignment['ledger']


class Reconciler(Specialist):
    skill = 'reconcile'

    def refunds(self, records):
        amounts = {code: n for code, kind, status, n in records
                   if kind == 'refund' and status == 'settled'}
        return dict(refunds=amounts, total=sum(amounts.values()))

    def calculate(self, records, omit_refund=False):
        items, skipped, seen = {}, [], set()
        for i, (code, kind, status, amount) in enumerate(records):
            if code in seen:
                skipped.append([i, 'duplicate'])
            elif status == 'pending':
                skipped.append([i, 'pending'])
            elif not (omit_refund and kind == 'refund'):
                items[code] = amount * (1 if kind == 'sale' else -1)
            seen.add(code)
        return dict(net=sum(items.values()), items=items, skipped=skipped)


class Auditor(Specialist):
    skill = 'audit'

    def inspect(self, records):
        first = {}
        skipped = []
        for i, row in enumerate(records):
            if first.setdefault(row[0], i) != i:
                skipped.append([i,'duplicate'])
            elif row[2] == 'pending':
                skipped.append([i,'pending'])
        settled = [records[i] for i in first.values() if records[i][2]=='settled']
        amounts = {code: (-n if kind=='refund' else n) for code,kind,_,n in settled}
        self.baseline = dict(net=sum(amounts.values()), items=amounts, skipped=skipped)
        return self.baseline

    def evaluate(self, result):
        return dict(expected=self.baseline, approved=canonical(result)==canonical(self.baseline))
