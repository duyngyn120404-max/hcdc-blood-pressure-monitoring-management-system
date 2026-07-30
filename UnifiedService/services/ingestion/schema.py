"""Shared result/schema types for the ingestion pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class ExtractionResult:
    bp_readings: list[dict] = field(default_factory=list)
    patient_info: dict = field(default_factory=dict)
    risk_factors: dict = field(default_factory=dict)
    hmod: dict = field(default_factory=dict)
    cardiovascular_disease: dict = field(default_factory=dict)
    symptoms: list[str] = field(default_factory=list)
    signals: dict = field(default_factory=dict)
    raw_message: str = ""
    reading_quality: list[dict] = field(default_factory=list)
    # Each entry: {"index": int, "status": "complete"|"incomplete", "missing": [str]}


@dataclass
class SafetyResult:
    is_valid: bool
    flags: list[str] = field(default_factory=list)
    invalid_indices: list[int] = field(default_factory=list)


@dataclass
class LabelResult:
    status: Literal["accepted", "pending"]
    reason: str = ""


@dataclass
class CurationResult:
    stage1_payload: list[dict] = field(default_factory=list)
    stage2_payload: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)


@dataclass
class ClarificationRequest:
    questions: list[str]
    missing_per_reading: list[dict] = field(default_factory=list)


@dataclass
class IngestionResult:
    extraction: ExtractionResult
    safety: SafetyResult | None
    label: LabelResult | None
    curation: CurationResult | None
    needs_clarification: bool = False
    clarification: ClarificationRequest | None = None
