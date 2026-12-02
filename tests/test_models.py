import pytest
from pydantic import ValidationError

from backend.models import Ticket, TriageResult


def test_ticket_accepts_json_alias_and_field_name():
    # Data loaded from tickets.json uses the key "from"; our own code
    # constructs Ticket(from_=...). Both must work.
    t1 = Ticket(id="T-001", received_at="2026-06-22T08:14:00Z", channel="email",
                **{"from": "a@example.com"}, subject="s", body="b")
    t2 = Ticket(id="T-001", received_at="2026-06-22T08:14:00Z", channel="email",
                from_="a@example.com", subject="s", body="b")
    assert t1.from_ == t2.from_ == "a@example.com"


def test_triage_result_valid():
    tr = TriageResult(id="T-001", category="billing", priority="high",
                       summary="summary", suggested_reply="reply",
                       confidence=0.8, escalate=True)
    assert tr.category == "billing"
    assert tr.escalate is True


@pytest.mark.parametrize("field,value", [("category", "invalid"), ("priority", "invalid")])
def test_triage_result_rejects_invalid_enum(field, value):
    kwargs = dict(id="T-001", category="billing", priority="high",
                  summary="s", suggested_reply="r", confidence=0.5, escalate=False)
    kwargs[field] = value
    with pytest.raises(ValidationError):
        TriageResult(**kwargs)


@pytest.mark.parametrize("confidence", [-0.1, 1.5])
def test_triage_result_confidence_out_of_range(confidence):
    with pytest.raises(ValidationError):
        TriageResult(id="T-001", category="billing", priority="high",
                     summary="s", suggested_reply="r", confidence=confidence, escalate=False)
