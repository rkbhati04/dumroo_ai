import os

from fastapi.testclient import TestClient

from backend.api import build
from backend.config import load_settings
from backend.gateway import Gateway


def test_settings_are_local_and_allowlisted(tmp_path, monkeypatch):
    for key in ("GEMINI_API_KEY", "DUMROO_LOCAL_MODEL", "DUMROO_GEMINI_MODEL", "OTHER_VALUE"):
        monkeypatch.delenv(key, raising=False)
    source = tmp_path / ".env"
    load_settings(source)
    assert not Gateway().configured
    source.write_text("GEMINI_API_KEY=fixture-only\nDUMROO_GEMINI_MODEL=gemini-fixture\n"
                      "DUMROO_LOCAL_MODEL=\nOTHER_VALUE=ignore-me\n", encoding="utf-8-sig")
    monkeypatch.setenv("DUMROO_GEMINI_MODEL", "gemini-process")
    load_settings(source)
    gateway = Gateway()
    assert gateway.configured and gateway.gemini_model == "gemini-process"
    assert gateway.model is None and "OTHER_VALUE" not in os.environ
    with TestClient(build(), headers={"x-mesh": "1"}) as client:
        client.post("/api/demo").raise_for_status()
        state = client.get("/api/state")
        assert state.json()["gemini"] == "gemini-process"
        assert "fixture-only" not in state.text


def test_frontend_mount_excludes_private_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with TestClient(build()) as client:
        page = client.get("/")
        assert page.status_code == 200
        for url in ("/static/js/ui.js", "/static/css/style.css", "/static/js/profile.js"):
            assert client.get(url).status_code == 200
        for url in ("/.env", "/static/.env", "/backend/config.py", "/.runtime/mesh.db"):
            assert client.get(url).status_code == 404
