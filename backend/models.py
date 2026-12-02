from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Literal, Optional


# --- Ticket Input (from dataset) ---

class Ticket(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    received_at: str
    channel: Literal["email", "webform", "chat"]
    from_: str = Field(..., alias="from")
    subject: str
    body: str


# --- Triage Output ---

Category = Literal["billing", "bug", "feature_request", "account", "security", "other"]
Priority = Literal["low", "medium", "high", "urgent"]

ALLOWED_CATEGORIES = ["billing", "bug", "feature_request", "account", "security", "other"]
ALLOWED_PRIORITIES = ["low", "medium", "high", "urgent"]


class TriageResult(BaseModel):
    id: str
    category: Category
    priority: Priority
    summary: str = Field(..., description="One concise sentence summary")
    suggested_reply: str = Field(..., description="Professional draft reply")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score 0.0 to 1.0")
    escalate: bool = Field(False, description="Whether ticket should be escalated")

    @field_validator("category")
    @classmethod
    def category_must_be_valid(cls, v):
        if v not in ALLOWED_CATEGORIES:
            raise ValueError(f"Category must be one of: {ALLOWED_CATEGORIES}")
        return v

    @field_validator("priority")
    @classmethod
    def priority_must_be_valid(cls, v):
        if v not in ALLOWED_PRIORITIES:
            raise ValueError(f"Priority must be one of: {ALLOWED_PRIORITIES}")
        return v


# --- Merged view returned to the frontend: ticket + triage + review state ---

class TicketWithTriage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    received_at: str
    channel: str
    from_: str = Field(..., alias="from")
    subject: str
    body: str

    category: Category
    priority: Priority
    summary: str
    suggested_reply: str
    confidence: float
    escalate: bool

    review_status: Literal["pending", "approved", "rejected"] = "pending"
    edited_reply: Optional[str] = None


# --- Review Action (human-in-the-loop decision) ---

class ReviewAction(BaseModel):
    action: Literal["approve", "reject", "reopen"]
    edited_reply: Optional[str] = None  # optional human-edited reply
