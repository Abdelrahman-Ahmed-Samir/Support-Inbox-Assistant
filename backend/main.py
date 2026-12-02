import os
import sys

# Ensure the project root is in the Python path so the package can be found
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List

from .models import Ticket, TriageResult, ReviewAction, TicketWithTriage
from .triage import triage_ticket, load_tickets

# In-memory storage (fine for a take-home demo; not meant to survive a restart)
tickets_db: Dict[str, Ticket] = {}
triage_results: Dict[str, TriageResult] = {}
review_actions: Dict[str, ReviewAction] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the 30 tickets from data/tickets.json and triage each one.

    triage_ticket() already falls back to a safe default on any LLM error,
    so a single bad ticket (or the LLM being unreachable) can't block startup.
    """
    for ticket in load_tickets():
        tickets_db[ticket.id] = ticket
        triage_results[ticket.id] = triage_ticket(ticket.id, ticket)
    print(f"Initialized {len(tickets_db)} tickets and triaged all of them.")
    yield


app = FastAPI(title="Support Inbox Assistant", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _merge(ticket: Ticket, result: TriageResult) -> TicketWithTriage:
    review = review_actions.get(ticket.id)
    if review is None:
        review_status = "pending"
        edited_reply = None
    elif review.action == "approve":
        review_status = "approved"
        edited_reply = review.edited_reply
    elif review.action == "reject":
        review_status = "rejected"
        edited_reply = review.edited_reply
    else:  # reopen
        review_status = "pending"
        edited_reply = None

    return TicketWithTriage(
        id=ticket.id,
        received_at=ticket.received_at,
        channel=ticket.channel,
        from_=ticket.from_,
        subject=ticket.subject,
        body=ticket.body,
        category=result.category,
        priority=result.priority,
        summary=result.summary,
        suggested_reply=result.suggested_reply,
        confidence=result.confidence,
        escalate=result.escalate,
        review_status=review_status,
        edited_reply=edited_reply,
    )


# ── API Endpoints ─────────────────────────────────────────────────────

@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok", "tickets_loaded": len(tickets_db)}


@app.get("/api/tickets", response_model=List[TicketWithTriage])
def list_tickets():
    """List all tickets merged with their triage result and review state."""
    return [_merge(tickets_db[tid], triage_results[tid]) for tid in tickets_db]


@app.get("/api/tickets/{ticket_id}", response_model=TicketWithTriage)
def get_ticket(ticket_id: str):
    """Get a single ticket merged with its triage result and review state."""
    if ticket_id not in tickets_db:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _merge(tickets_db[ticket_id], triage_results[ticket_id])


@app.post("/api/tickets/{ticket_id}/triage", response_model=TriageResult)
def do_triage(ticket_id: str, force: bool = False):
    """Run triage on a ticket. Cached unless force=true (used by 'Reopen')."""
    if ticket_id not in tickets_db:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if not force and ticket_id in triage_results:
        return triage_results[ticket_id]

    result = triage_ticket(ticket_id, tickets_db[ticket_id])
    triage_results[ticket_id] = result
    return result


@app.patch("/api/tickets/{ticket_id}/review", response_model=TicketWithTriage)
def review_ticket(ticket_id: str, action: ReviewAction):
    """Record a human review decision (approve / reject / reopen) on a ticket."""
    if ticket_id not in tickets_db:
        raise HTTPException(status_code=404, detail="Ticket not found")

    review_actions[ticket_id] = action

    if action.action == "reopen":
        # Re-run triage so "reopen" actually gives the agent a fresh result.
        triage_results[ticket_id] = triage_ticket(ticket_id, tickets_db[ticket_id])

    return _merge(tickets_db[ticket_id], triage_results[ticket_id])


@app.get("/api/stats")
def stats():
    """Aggregate stats across all triaged tickets."""
    total = len(triage_results)
    if total == 0:
        return {"total": 0, "by_category": {}, "by_priority": {}, "escalated": 0, "reviewed": 0}

    by_category: Dict[str, int] = {}
    by_priority: Dict[str, int] = {}
    escalated = 0

    for result in triage_results.values():
        by_category[result.category] = by_category.get(result.category, 0) + 1
        by_priority[result.priority] = by_priority.get(result.priority, 0) + 1
        if result.escalate:
            escalated += 1

    reviewed = sum(1 for a in review_actions.values() if a.action in ("approve", "reject"))

    return {
        "total": total,
        "by_category": by_category,
        "by_priority": by_priority,
        "escalated": escalated,
        "reviewed": reviewed,
    }
