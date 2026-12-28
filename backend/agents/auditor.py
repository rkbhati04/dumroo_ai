from ..common import canonical
from .specialist import Specialist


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

    def pending(self, records):
        return {code: amount for code, _, status, amount in records if status == 'pending'}

    def evaluate(self, result):
        return dict(expected=self.baseline, approved=canonical(result)==canonical(self.baseline))
