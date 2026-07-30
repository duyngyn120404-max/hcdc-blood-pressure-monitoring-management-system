"""Output schema for the Stage 2 risk assessment pipeline."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Stage2Result:
    """Return value of run_stage2_assessment()."""
    risk_level: str
    recommendation: str
    explanation: str
    confidence: str
