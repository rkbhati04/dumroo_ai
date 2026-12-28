from .specialist import Specialist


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
