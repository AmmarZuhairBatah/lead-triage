from fastapi.testclient import TestClient

import app.main as main
from tests.fake_llm import FakeClient


def make_client(monkeypatch, llm=None, api_key="secret", limit=2):
    monkeypatch.setattr(main, "API_KEY", api_key)
    monkeypatch.setattr(main, "DEMO_DAILY_LIMIT", limit)
    monkeypatch.setattr(main, "llm_client", lambda: llm)
    main._demo_counts.clear()
    return TestClient(main.app)


def test_health(monkeypatch):
    assert make_client(monkeypatch).get("/health").json()["status"] == "ok"


def test_triage_without_llm_uses_rules(monkeypatch):
    c = make_client(monkeypatch)
    r = c.post("/triage", json={"message": "I want to sell my villa in Mirdif"})
    assert r.status_code == 200
    assert r.json()["intent"] == "sell" and r.json()["model"] == "rules"


def test_triage_with_llm(monkeypatch):
    llm = FakeClient({"intent": "rent", "area": "JLT", "bedrooms": 0, "reply_draft": "Hi"})
    r = make_client(monkeypatch, llm).post("/triage", json={"message": "studio to rent in JLT"})
    assert r.json()["intent"] == "rent" and r.json()["fields"]["bedrooms"] == 0 and r.json()["method"] == "llm"


def test_demo_limit_but_not_for_api_key(monkeypatch):
    c = make_client(monkeypatch, limit=2)
    body = {"message": "rent a studio"}
    assert [c.post("/triage", json=body).status_code for _ in range(3)] == [200, 200, 429]
    assert c.post("/triage", json=body, headers={"X-API-Key": "secret"}).status_code == 200


def test_validation(monkeypatch):
    assert make_client(monkeypatch).post("/triage", json={"message": ""}).status_code == 422


def test_demo_page(monkeypatch):
    assert "Lead Triage" in make_client(monkeypatch).get("/").text
