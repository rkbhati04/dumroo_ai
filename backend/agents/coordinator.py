from ..common import require


class Coordinator:
    async def plan(self, goal, gateway):
        goal = await gateway.analyze(goal)
        require(goal.intent != 'unsupported', 'Only sales reconciliation and ledger audits are supported.')
        return goal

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
