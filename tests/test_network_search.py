import asyncio

import pytest
from fastapi.testclient import TestClient

from backend.api import build
from backend.engine import Engine
from backend.common import Refused


def test_visible_search_and_relationships(monkeypatch):
    monkeypatch.delenv("DUMROO_LOCAL_MODEL", raising=False)
    with TestClient(build(delay=0), headers={"x-mesh":"1"}) as c:
        def search(**params):
            response = c.get("/api/directory", params=params)
            assert response.status_code == 200, response.text
            return response.json()

        assert c.get("/api/directory").status_code == 401
        c.post("/api/demo")
        first = search(limit=2)
        assert first["total"] == 4 and first["next_offset"] == 2
        assert len({a["id"] for a in first["agents"] + search(offset=2)["agents"]}) == 4
        lead = search(scope="mine")["agents"][0]["id"]
        assert search(q=lead.upper())["total"] == 1
        assert search(q="Del ledger", status="idle", tool="refunds")["total"] == 1
        assert search(skill="audit", evidence="untested")["total"] == 1
        assert search(status="busy")["total"] == 0
        assert search(q="%")["total"] == 0
        assert c.get("/api/directory?sort=trust").status_code == 422
        assert c.get("/api/directory?limit=61").status_code == 422
        assert c.get("/api/directory?owner=other").status_code == 422
        assert "secret" not in str(first) and "messages" not in str(first)
        run=c.post("/api/runs",json={"lead":lead}).json()["id"]
        for _ in range(100):
            r=c.get("/api/runs/"+run).json()
            if r["state"]!="running":
                break
        assert r["state"]=="completed"
        ranked=search(skill="reconcile",sort="trust",min_score=51,min_evidence=1)
        assert ranked["total"]==1
        edges="/api/directory/"+lead+"/relationships"
        assert len(c.get(edges).json()["relationships"])==2
        c.post("/api/demo")
        assert search(q=lead)["total"]==0
        assert c.get(edges).json()["relationships"]==[]


def test_changed_comparison_is_withheld(monkeypatch):
    monkeypatch.delenv("DUMROO_LOCAL_MODEL",raising=False)
    n=Engine(delay=0)
    run=n.start("user",n.seed("user"))
    exchange=n.exchange

    def change(job, action, data, reverse=False):
        if action=="compare":
            data=dict(data,net=1)
        return exchange(job, action, data, reverse)

    monkeypatch.setattr(n,"exchange",change)
    with pytest.raises(Refused,match="signed result"):
        asyncio.run(n.workflow(run))
    assert not n.rows("SELECT id FROM jobs WHERE state IN ('pass','fail')")
    n.db.close()
