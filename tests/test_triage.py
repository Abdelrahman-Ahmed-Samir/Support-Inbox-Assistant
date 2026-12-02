import pytest

from backend.models import Ticket
from backend.triage import (
    parse_triage_response,
    fallback_triage,
    triage_ticket,
)

TICKET = Ticket(
    id="T-001",
    received_at="2026-06-22T08:14:00Z",
    channel="email",
    from_="marta.kovac@example.com",
    subject="Charged twice for June",
    body="I was charged $49 twice for my June subscription.",
)

VALID_LLM_JSON = """{
  "id": "T-001",
  "category": "billing",
  "priority": "high",
  "summary": "Customer charged twice for June subscription.",
  "suggested_reply": "Thanks for flagging this - we'll look into the duplicate charge.",
  "confidence": 0.9,
  "escalate": false
}"""


def test_parse_triage_response_valid_json():
    result = parse_triage_response(VALID_LLM_JSON, "T-001")
    assert result.category == "billing"
    assert result.priority == "high"
    assert 0.0 <= result.confidence <= 1.0


def test_parse_triage_response_extracts_json_from_surrounding_text():
    wrapped = "Sure, here is the JSON:\n" + VALID_LLM_JSON + "\nLet me know if you need anything else."
    result = parse_triage_response(wrapped, "T-001")
    assert result.category == "billing"


def test_parse_triage_response_clamps_out_of_range_confidence():
    raw = VALID_LLM_JSON.replace('"confidence": 0.9', '"confidence": 5')
    result = parse_triage_response(raw, "T-001")
    assert result.confidence == 1.0


def test_parse_triage_response_rejects_no_json():
    with pytest.raises(ValueError):
        parse_triage_response("not json at all", "T-001")


def test_parse_triage_response_rejects_malformed_json():
    with pytest.raises(ValueError):
        parse_triage_response("{not: valid, json}", "T-001")


def test_fallback_triage_always_escalates_with_low_confidence():
    result = fallback_triage("T-001", "boom")
    assert result.escalate is True
    assert result.confidence < 0.5
    assert result.category in ("billing", "bug", "feature_request", "account", "security", "other")


def test_triage_ticket_falls_back_when_llm_unreachable(monkeypatch):
    monkeypatch.setattr("backend.triage.call_llm", lambda ticket: None)
    result = triage_ticket("T-001", TICKET)
    assert result.escalate is True
    assert result.confidence < 0.5


def test_triage_ticket_falls_back_on_malformed_llm_output(monkeypatch):
    monkeypatch.setattr("backend.triage.call_llm", lambda ticket: "garbage, not json")
    result = triage_ticket("T-001", TICKET)
    assert result.escalate is True


def test_triage_ticket_happy_path(monkeypatch):
    monkeypatch.setattr("backend.triage.call_llm", lambda ticket: VALID_LLM_JSON)
    result = triage_ticket("T-001", TICKET)
    assert result.category == "billing"
    assert result.priority == "high"
    assert result.escalate is False
