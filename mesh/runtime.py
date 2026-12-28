"""Service-owned limits and contracts for a single reconciliation run."""
import asyncio
import json
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict

from .agents import classify
from .checks import version
from .store import canonical, require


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


def check_team_step(network, run, job, action, data, scopes):
    """Both scoped assignments must agree, including during replacement attempts."""
    other_role = 'audit' if job['skill'] == 'reconcile' else 'reconcile'
    others = network.rows("""
        SELECT j.id,j.agent,a.owner,a.scope,a.active
          FROM jobs j JOIN agents a ON a.id=j.agent
          JOIN permissions p ON p.agent=j.agent AND p.skill=j.skill
         WHERE j.run=? AND j.lead=? AND j.version=? AND j.skill=? AND j.state='open'
    """, run['id'], job['lead'], job['version'], other_role)
    require(len(others) == 1, 'Independent counterpart required')
    peer = others[0]
    require(peer['active'] and peer['scope'] in scopes
            and peer['owner'] != network.profile(job['agent'])['owner']
            and job['lead'] not in (peer['agent'], job['agent']),
            'Invalid team membership')

    # The per-assignment state machine alone cannot enforce ordering across roles.
    required = {'result': 'baseline', 'compare': 'result', 'verdict': 'result',
                'request_refunds': 'verdict', 'refunds': 'verdict'}.get(action.name)
    if not required:
        return
    delivered = network.rows('SELECT 1 FROM deliveries WHERE job=? AND action=?', peer['id'], required)
    require(delivered, 'Counterpart has not delivered required evidence')
    if action.name != 'compare':
        return

    # Match the comparison input to the exact signed payload accepted by the router.
    rows = network.rows("""
        SELECT body FROM messages
         WHERE sender=? AND recipient=? AND json_extract(body,'$.action')='result'
           AND json_extract(body,'$.payload.id')=? AND json_extract(body,'$.payload.run')=?
           AND json_extract(body,'$.payload.version')=?
         LIMIT 2
    """, peer['agent'], job['lead'], peer['id'], run['id'], job['version'])
    require(len(rows) == 1 and canonical(json.loads(rows[0]['body'])['payload']['data']) == canonical(data),
            'Comparison differs from the signed result')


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
    check_team_step(network, run, job, action, data, scopes)
    if action.name in ('request_refunds', 'refunds'):
        require('refunds' in worker['extras'], 'Refund tool not approved')
    if action.name == 'assignment':
        require(version(data['ledger']) == action.version, 'Input version mismatch')
    last = network.rows('SELECT action FROM deliveries WHERE job=? ORDER BY rowid DESC LIMIT 1', job['id'])
    require((last[0]['action'] if last else None) == previous, 'Unexpected action order')


class Decisions:
    """At most one plan and two specialist calls per attempt. Never share run state."""
    def __init__(self, gateway, gemini=False):
        self.gemini = gemini
        self.gateway = gateway
        self.calls = 0
        self.modes = []

    async def choose(self, text):
        require(self.calls < 5, 'Decision budget exhausted')
        self.calls += 1
        try:
            async with asyncio.timeout(12):
                classify_goal = self.gateway.gemini if self.gemini else self.gateway.choose
                label = await classify_goal(text)
            if label in ('unsupported', 'audit', 'reconcile'):
                mode = 'Local model' if self.gateway.model else 'Offline classifier'
                self.modes.append('Gemini' if self.gemini else mode)
                return label
        except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            pass
        self.modes.append('Offline classifier (Gemini fallback)' if self.gemini
                          else 'Offline classifier (model fallback)')
        return classify(text)
