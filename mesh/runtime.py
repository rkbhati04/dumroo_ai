"""Service-owned limits and contracts for a single reconciliation run."""
import asyncio
import json
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict

from .agents import classify
from .checks import version
from .store import require


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)


class Action(Contract):
    name: Literal['assignment', 'result', 'baseline', 'compare', 'verdict',
                  'request_refunds', 'refunds']
    recipient: str
    run: str
    assignment: str
    version: str


class RefundRequest(Contract):
    difference: int


class Breakdown(Contract):
    refunds: dict[str, int]
    total: int


class Outcome(Contract):
    run: str
    reported: int
    net: int


def prior_outcome(network, owner, lead, digest):
    network.owned(owner, lead)
    rows = network.rows("""
        SELECT r.id, r.reported, r.report FROM runs r
        JOIN jobs j ON j.run=r.id
        WHERE r.owner=? AND r.lead=? AND r.state='completed'
          AND r.scenario='sales' AND j.version=? AND j.state='pass' AND j.skill='reconcile'
        ORDER BY r.rowid DESC LIMIT 1
    """, owner, lead, digest)
    if rows:
        row = rows[0]
        return Outcome(run=row['id'], reported=row['reported'], net=json.loads(row['report'])['net'])


# Each transition consumes one signed delivery in the indicated direction.
ROUTES = {
    'assignment': (('audit', 'reconcile'), True, None),
    'baseline': (('audit',), False, 'assignment'),
    'compare': (('audit',), True, 'baseline'),
    'verdict': (('audit',), False, 'compare'),
    'result': (('reconcile',), False, 'assignment'),
    'request_refunds': (('reconcile',), True, 'result'),
    'refunds': (('reconcile',), False, 'request_refunds'),
}


def authorize(network, action, job, reverse, data):
    run = network.active(action.run)
    roles, direction, previous = ROUTES[action.name]
    worker = network.profile(job['agent'])
    lead = network.owned(run['owner'], run['lead'])
    require(job['state'] == 'open' and job['run'] == run['id'] and job['lead'] == lead['id']
            and job['id'] == action.assignment and action.version == job['version']
            and action.version == version(json.loads(run['records'])), 'Wrong task scope')
    scopes = ('public', run['owner']) if run['scenario'] == 'sales' else (run['id'],)
    require(worker['active'] and worker['scope'] in scopes and 'coordinate' in lead['skills']
            and job['skill'] in worker['skills'] and job['skill'] in roles
            and reverse == direction and action.recipient == (worker if reverse else lead)['id'],
            'Unauthorized tool or recipient')
    if action.name == 'assignment':
        require(version(data['ledger']) == action.version, 'Input version mismatch')
    last = network.rows('SELECT action FROM deliveries WHERE job=? ORDER BY rowid DESC LIMIT 1', job['id'])
    require((last[0]['action'] if last else None) == previous, 'Unexpected action order')


class Decisions:
    """At most one plan and two specialist calls per attempt. Never share run state."""
    def __init__(self, gateway):
        self.gateway = gateway
        self.calls = 0
        self.modes = []

    async def choose(self, text):
        require(self.calls < 5, 'Decision budget exhausted')
        self.calls += 1
        try:
            async with asyncio.timeout(12):
                label = await self.gateway.choose(text)
            if label in ('unsupported', 'audit', 'reconcile'):
                self.modes.append('Local model' if self.gateway.model else 'Offline classifier')
                return label
        except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            pass
        self.modes.append('Offline classifier (model fallback)')
        return classify(text)
