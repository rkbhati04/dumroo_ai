"""Independent service checks. Never accept a rating supplied by an agent."""
import hashlib
from .common import canonical, require


def fixture(refund=300):
    return [['S1', 'sale', 'settled', 1200], ['S2', 'sale', 'settled', 800],
            ['S2', 'sale', 'settled', 800], ['R1', 'refund', 'settled', refund],
            ['S3', 'sale', 'pending', 500]]


def version(records):
    return hashlib.sha256(canonical(records)).hexdigest()


def expected(records):
    seen, items, skipped = {}, {}, []
    for index, row in enumerate(records):
        code, kind, status, amount = row
        require(code and kind in ('sale','refund') and status in ('settled','pending')
                and type(amount) is int and 0 < amount <= 10000000, 'Invalid ledger row')
        require(code not in seen or row == seen[code], 'Conflicting duplicate ID')
        if code in seen:
            skipped.append([index, 'duplicate'])
        elif status != 'settled':
            skipped.append([index, 'pending'])
        else:
            items[code] = amount if kind == 'sale' else -amount
        seen[code] = row
    return dict(net=sum(items.values()), items=items, skipped=skipped)


def check(records, result, audit):
    truth = expected(records)
    correct = canonical(result) == canonical(truth)
    audit_ok = canonical(audit) == canonical(dict(expected=truth, approved=correct))
    return correct, audit_ok, truth


def verify_exchange(net, packet, assignment, action, role, reverse=False):
    body, signature = packet
    sender, receiver = net.authenticate(body, signature)
    require(assignment['state'] == 'open', 'Assignment closed')
    worker, lead = (receiver, sender) if reverse else (sender, receiver)
    require(worker['id'] == assignment['agent'] and role in worker['skills']
            and role == assignment.get('skill', role)
            and lead['id'] == assignment['lead'] and 'coordinate' in lead['skills'],
            'Unauthorized assignment')
    require(body['action'] == action and all(
        body['payload'].get(k) == assignment[k] for k in ('run','id','version')), 'Wrong task scope')
    net.record(body, signature)
