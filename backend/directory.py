"""Authenticated, read-only agent discovery. Only operator-visible profiles enter search."""
from typing import Annotated, Literal
from unicodedata import normalize

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .agents.tools import OPTIONS, TOOLS


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: str = Field(default="", max_length=180)
    skill: Literal["coordinate", "reconcile", "audit"] | None = None
    tool: Literal["compare_reports", "refunds", "pending"] | None = None
    scope: Literal["all", "mine", "peers", "shared"] = "all"
    status: Literal["all", "active", "disabled", "busy", "idle"] = "all"
    evidence: Literal["all", "verified", "failures", "untested"] = "all"
    sort: Literal["relevance", "name", "trust", "evidence"] = "relevance"
    min_score: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    min_evidence: int = Field(default=0, ge=0, le=1000000)
    limit: int = Field(default=24, ge=1, le=60)
    offset: int = Field(default=0, ge=0, le=1000000)

    @model_validator(mode="after")
    def consistent_filters(self):
        ranked = self.sort in ("trust", "evidence") or self.min_score is not None or self.min_evidence
        if ranked and self.skill not in ("reconcile", "audit"):
            raise ValueError("Choose reconcile or audit for trust and evidence comparisons")
        if self.evidence != "all" and self.skill == "coordinate":
            raise ValueError("Coordination has no specialist evidence")
        if self.tool and self.skill and OPTIONS[self.tool][0] != self.skill:
            raise ValueError("Tool does not belong to that skill")
        return self


def fold(value):
    return normalize("NFKC", value).casefold().strip()


def candidates(network, owner, filters):
    # Never read secret keys, private messages or agents outside the directory.
    rows = network.rows("""
        SELECT a.rowid AS registered,a.id,a.name,a.purpose,a.active,a.owner,a.scope='public' AS public,
               a.owner=?1 AS mine,
               (SELECT group_concat(skill) FROM permissions WHERE agent=a.id) AS grants,
               (SELECT group_concat(tool) FROM extras WHERE agent=a.id) AS optional
          FROM agents a
         WHERE (a.scope='public' OR a.scope=?1)
           AND (?2='all' OR (?2='mine' AND a.owner=?1) OR (?2='peers' AND a.owner!=?1)
                OR (?2='shared' AND a.scope='public'))
           AND (?3='all' OR a.active=(?3!='disabled'))
           AND (?3 NOT IN ('busy','idle') OR (?3='busy')=EXISTS
                (SELECT 1 FROM jobs j WHERE j.agent=a.id AND j.state='open'))
           AND (?4 IS NULL OR EXISTS
                (SELECT 1 FROM permissions WHERE agent=a.id AND skill=?4))
           AND (?5 IS NULL OR EXISTS
                (SELECT 1 FROM extras WHERE agent=a.id AND tool=?5))
    """, owner, filters.scope, filters.status, filters.skill, filters.tool)
    for row in rows:
        row["skills"] = sorted((row.pop("grants") or "").split(","))
        row["tools"] = {s: TOOLS[s] for s in row["skills"] if s in TOOLS}
        row["extras"] = sorted(key for key in (row.pop("optional") or "").split(",")
                               if key in OPTIONS and OPTIONS[key][0] in row["skills"])
        if filters.tool and filters.tool not in row["extras"]:
            continue
        for key in ("active", "public", "mine"):
            row[key] = bool(row[key])
        yield row


def match(agent, query):
    """Every term must match. Identify hits without trusting profile text as a grant."""
    name = fold(agent["name"])
    tools = [*agent["tools"].values(), *agent["extras"],
             *(OPTIONS[key][1] for key in agent["extras"])]
    labels = {"coordinate": "coordination", "reconcile": "reconciliation", "audit": "audit"}
    fields = {
        "purpose": fold(agent["purpose"]),
        "id": agent["id"],
        "name": name,
        "skill": " ".join(agent["skills"] + [labels[s] for s in agent["tools"]]),
        "tool": fold(" ".join(tools)),
    }
    hits = set()
    for term in query.split():
        found = {key for key, value in fields.items() if term in value}
        if not found:
            return None
        hits.update(found)
    exact = query in (agent["id"], name)
    prefix = agent["id"].startswith(query) or name.startswith(query)
    return (0 if exact else 1 if prefix else 2), sorted(hits)


def matches_evidence(rating, mode):
    count = rating["successes"] + rating["failures"]
    if mode == "failures":
        return rating["failures"] > 0
    return count > 0 if mode == "verified" else count == 0


def search(network, owner, filters):
    query = fold(filters.q)
    results = []
    facets = dict(active=0, mine=0, skills=dict.fromkeys(TOOLS, 0))
    rank_all = filters.sort in ("trust", "evidence") or filters.min_score is not None or filters.min_evidence
    for agent in candidates(network, owner, filters):
        registered = agent.pop("registered")
        hit = match(agent, query)
        if hit is None:
            continue
        priority, agent["matched"] = hit
        key = (fold(agent["name"]), agent["id"])
        agent["ratings"] = {}
        if filters.evidence != "all":
            roles = [filters.skill] if filters.skill else agent["tools"]
            ratings = {role: network.reputation(agent["id"], role)
                       for role in roles if role != "coordinate"}
            agent["ratings"].update(ratings)
            if not any(matches_evidence(r, filters.evidence) for r in ratings.values()):
                continue
        if rank_all:
            rating = agent["ratings"].get(filters.skill) or network.reputation(agent["id"], filters.skill)
            evidence = rating["successes"] + rating["failures"]
            if filters.min_score is not None and rating["score"] < filters.min_score:
                continue
            if evidence < filters.min_evidence:
                continue
            agent["ratings"][filters.skill] = rating
            if filters.sort == "trust":
                key = (-rating["score"], rating["busy"], agent["id"])
            elif filters.sort == "evidence":
                key = (-evidence, -rating["score"], agent["id"])
        if filters.sort == "relevance":
            key = (priority, not agent["active"], *key) if query else (registered,)
        results.append((key, agent))
        facets["active"] += int(agent["active"])
        facets["mine"] += int(agent["mine"])
        for skill in agent["tools"]:
            facets["skills"][skill] += 1

    results.sort(key=lambda item: item[0])
    end = filters.offset + filters.limit
    page = []
    for _, agent in results[filters.offset:end]:
        for skill in agent["tools"]:
            if skill not in agent["ratings"]:
                agent["ratings"][skill] = network.reputation(agent["id"], skill)
        page.append(agent)
    return dict(agents=page, total=len(results), facets=facets,
                next_offset=end if end < len(results) else None)


def relationships(network, owner, agent, limit):
    """Operator-visible, adjudicated collaborations only. Counts are assignments, not credit."""
    return network.rows("""
        SELECT j.lead, j.agent, j.skill, count(*) AS assignments,
               sum(j.state='pass') AS passed, sum(j.state='fail') AS failed,
               max(r.created) AS latest_run_started
          FROM jobs j JOIN runs r ON r.id=j.run
          JOIN agents l ON l.id=j.lead AND l.owner=r.owner
          JOIN agents a ON a.id=j.agent
         WHERE r.owner=? AND r.scenario='sales' AND r.lead=j.lead
           AND (a.scope='public' OR a.scope=r.owner)
           AND j.state IN ('pass','fail') AND (j.agent=? OR j.lead=?)
         GROUP BY j.lead,j.agent,j.skill
         ORDER BY latest_run_started DESC,j.lead,j.agent,j.skill LIMIT ?
    """, owner, agent, agent, limit)


def directory_router(network, operator):
    router = APIRouter(prefix="/api/directory")

    @router.get("")
    async def directory(filters: Annotated[Search, Query()], owner=Depends(operator)):
        return search(network, owner, filters)

    @router.get("/{agent}/relationships")
    async def history(agent: Annotated[str, Path(pattern="^[0-9a-f]{32}$")], owner=Depends(operator),
                      limit: Annotated[int, Query(ge=1, le=100)] = 25):
        return {"relationships": relationships(network, owner, agent, limit)}

    return router
