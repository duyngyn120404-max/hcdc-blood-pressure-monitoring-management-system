from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------

class IngestRequest(BaseModel):
    user_id: str = Field(..., description="User ID (email) of the user this message belongs to")
    message: str = Field(..., min_length=1, description="Raw user message to ingest")
    conversation_id: str | None = Field(None, description="Conversation ID to scope ingestion state")


class ReviewDecision(BaseModel):
    table: Literal["measurement_sessions", "clinical_facts"]
    record_id: str = Field(..., description="Record ID returned by POST /ingest")
    decision: Literal["accepted", "rejected"]


# ---------------------------------------------------------------------------
# Response sub-models
# ---------------------------------------------------------------------------

class SafetyInfo(BaseModel):
    is_valid: bool
    flags: list[str] = Field(default_factory=list)


class InsertedRecords(BaseModel):
    measurement_sessions: list[str] = Field(default_factory=list)
    clinical_facts: list[str] = Field(default_factory=list)

class PendingHealthDataAction(BaseModel):
    id: str
    type: Literal["confirm_health_data"] = "confirm_health_data"
    status: Literal["pending", "accepted", "rejected"] = "pending"
    summary: str
    details: list[dict[str, str]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------

class IngestResponse(BaseModel):
    status: Literal["accepted", "pending", "needs_clarification"]
    inserted: InsertedRecords = Field(default_factory=InsertedRecords)
    extraction: dict[str, Any] = Field(default_factory=dict)
    safety: SafetyInfo | None = None
    stage1_payload: list[dict[str, Any]] = Field(default_factory=list)
    stage2_payload: dict[str, Any] = Field(default_factory=dict)
    needs_clarification: bool = False
    clarification_questions: list[str] = Field(default_factory=list)
    pending_action: PendingHealthDataAction | None = None


class ReviewResponse(BaseModel):
    status: Literal["accepted", "rejected"]
    table: Literal["measurement_sessions", "clinical_facts"]
    record_id: str
