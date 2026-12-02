"""API-level tests. The LLM call is monkeypatched so these run fast and
don't require Ollama to be running."""

import pytest
from fastapi.testclient import TestClient

from tests.test_triage import VALID_LLM_JSON


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("backend.triage.call_llm", lambda ticket: VALID_LLM_JSON)
    from backend.main import app
    with TestClient(app) as c:
        yield c


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["tickets_loaded"] == 30


def test_list_tickets_includes_triage_fields(client):
    res = client.get("/api/tickets")
    assert res.status_code == 200
    tickets = res.json()
    assert len(tickets) == 30
    first = tickets[0]
    for field in ("category", "priority", "summary", "suggested_reply", "confidence", "escalate", "review_status"):
        assert field in first
    assert first["review_status"] == "pending"


def test_review_approve_updates_status(client):
    res = client.patch("/api/tickets/T-001/review", json={"action": "approve", "edited_reply": "Edited."})
    assert res.status_code == 200
    body = res.json()
    assert body["review_status"] == "approved"
    assert body["edited_reply"] == "Edited."


def test_review_unknown_ticket_404(client):
    res = client.patch("/api/tickets/T-999/review", json={"action": "approve"})
    assert res.status_code == 404


def test_stats_endpoint(client):
    res = client.get("/api/stats")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 30
