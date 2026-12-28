"""Agent-private notes and task-specific recall of verified outcomes."""
import json
import time

from pydantic import BaseModel, ConfigDict


class MemoryMixin:
    def remember(self, agent, category, note, run=None):
        self.db.execute('INSERT INTO memory(agent,note,category,created,run) VALUES(?,?,?,?,?)',
                        (agent, note, category, time.time(), run))

    def recall(self, owner, agent, before=None):
        self.owned(owner, agent)
        return self.rows("""SELECT rowid AS id,category,created,note,run FROM memory
            WHERE agent=? AND (? IS NULL OR rowid<?) ORDER BY rowid DESC LIMIT 50""",
            agent, before, before)


class Outcome(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)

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
