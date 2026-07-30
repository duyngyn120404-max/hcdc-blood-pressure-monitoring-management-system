from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class BPReading(BaseModel):
    user_id: str
    source: str
    day_period: str | None = None
    datetime: str
    systolic: float
    diastolic: float

    model_config = {"extra": "allow"}


class GenerateReportRequest(BaseModel):
    pass


class AskReportRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User question to answer based on the latest stored report.")


class HealthcareReportRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User question to answer based on the generated report.")


class ClassificationSummary(BaseModel):
    bp_category: str | None = None
    bp_stage: str | None = None
    phenotype: str | None = None
    tha_type: str | None = None
    source_used: str | None = None
    confidence: str | None = None


class RiskSummary(BaseModel):
    risk_level: str | None = None
    recommendation: str | None = None
    explanation: str | None = None
    confidence: str | None = None


class GenerateReportResponse(BaseModel):
    report: dict[str, Any] = Field(..., description="Structured JSON healthcare report.")
    pipeline_ran: bool = Field(default=False, description="Whether the clinic engine pipeline was executed.")


class AskReportResponse(BaseModel):
    answer: str = Field(..., description="LLM answer based on the report and query.")
    report: dict[str, Any] = Field(..., description="The report used to answer the query.")


class HealthcareReportResponse(BaseModel):
    report: dict[str, Any] = Field(..., description="Structured JSON healthcare report.")
    answer: str = Field(..., description="LLM answer based on the report and query.")
    pipeline_ran: bool = Field(default=False, description="Whether the clinic engine pipeline was executed.")


class LatestReportResponse(BaseModel):
    report: dict[str, Any] | None = Field(..., description="Latest stored healthcare report, or null if none exists.")


class AssessmentComparisonResponse(BaseModel):
    session_a: dict[str, Any] = Field(..., description="Latest assessment session.")
    session_b: dict[str, Any] = Field(..., description="Previous assessment session.")
    diff: dict[str, Any] = Field(..., description="Structured diff between the two sessions.")
