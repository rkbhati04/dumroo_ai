"""Owner-approved roles and optional tools."""

TOOLS = {'coordinate': 'Discover and delegate', 'reconcile': 'Ledger calculator',
         'audit': 'Independent ledger check'}


OPTIONS = {
    'compare_reports': ('coordinate', 'Compare previous reports'),
    'refunds': ('reconcile', 'Itemize settled refunds'),
    'pending': ('audit', 'Summarize pending entries'),
}
