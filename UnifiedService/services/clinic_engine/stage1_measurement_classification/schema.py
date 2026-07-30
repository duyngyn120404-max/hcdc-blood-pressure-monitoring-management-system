"""Output schema for the Stage 1 symbolic pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MeasurementQuality:
    """Quality assessment for one BP measurement source (clinic / home / abpm_24h)."""

    source: str
    """Source identifier: 'clinic', 'home', or 'abpm_24h'."""

    quality_score: float | None
    """Numeric quality score (0–1). None when source has no data."""

    quality_level: str | None
    """Bucketed level: 'low', 'minimal', 'good', 'high'. None when source has no data."""

    usable: bool | None
    """False when quality_level == 'low' and readings should be excluded from classification."""

    flags: list[str] = field(default_factory=list)
    """Specific quality issues, e.g. 'insufficient_days', 'no_paired_sessions'."""


@dataclass
class Stage1Result:
    """Flattened output for one patient from run_symbolic_pipeline().

    All classification fields sit at the top level — no nested DataFrame.
    Quality per source is in the `measurement_quality` list (one entry per
    source that was present in the input).
    """

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------
    patient_id: str
    """Patient identifier from the input DataFrame."""

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    bp_category: str
    """Overall BP category: 'normal', 'elevated', 'hypertension', or 'unknown'."""

    bp_stage: str
    """Hypertension stage: 'stage1', 'stage2', 'none' (not hypertensive), or 'unknown'."""

    phenotype: str
    """BP phenotype: 'white_coat', 'masked', 'none', or 'unknown'."""

    tha_type: str
    """Combined THA type: 'normal', 'elevated', 'stage_1', 'stage_2', 'hypertension', or 'unknown'."""

    # ------------------------------------------------------------------
    # Source traceability
    # ------------------------------------------------------------------
    source_used_category: str | None
    """Which source drove the bp_category decision: 'clinic', 'home', 'abpm_24h', or 'unknown'."""

    source_value_used: str | None
    """Formatted 'sys / dia' string from the selected source, e.g. '145.0 / 92.5'."""

    # ------------------------------------------------------------------
    # Confidence & flags
    # ------------------------------------------------------------------
    category_confidence: str | None
    """Confidence in bp_category: 'low', 'medium', or 'high'."""

    category_quality_level: str | None
    """Quality level of the source used for category classification."""

    category_flags: list[str] = field(default_factory=list)
    """Flags affecting category confidence, e.g. 'borderline', 'quality_low'."""

    stage_confidence: str | None = None
    """Confidence in bp_stage: 'low', 'medium', or 'high'."""

    stage_quality_level: str | None = None
    """Quality level of the clinic source used for stage classification."""

    stage_flags: list[str] = field(default_factory=list)
    """Flags affecting stage confidence, e.g. 'missing_clinic', 'not_hypertension'."""

    phenotype_confidence: str | None = None
    """Confidence in phenotype: 'low', 'medium', or 'high'."""

    phenotype_quality_level: str | None = None
    """Quality level of the out-of-office source used for phenotype classification."""

    phenotype_flags: list[str] = field(default_factory=list)
    """Flags affecting phenotype confidence, e.g. 'missing_clinic', 'missing_out_of_office'."""

    # ------------------------------------------------------------------
    # Per-source averages
    # ------------------------------------------------------------------
    clinic_sys: float | None = None
    """Mean systolic from clinic (OBPM) readings used in this assessment."""

    clinic_dia: float | None = None
    """Mean diastolic from clinic (OBPM) readings used in this assessment."""

    home_sys: float | None = None
    """Mean systolic from home (HBPM) readings over the 6-day window (day 2–7)."""

    home_dia: float | None = None
    """Mean diastolic from home (HBPM) readings over the 6-day window (day 2–7)."""

    abpm_sys: float | None = None
    """Mean systolic from 24-hour ABPM window."""

    abpm_dia: float | None = None
    """Mean diastolic from 24-hour ABPM window."""

    # ------------------------------------------------------------------
    # Per-source quality
    # ------------------------------------------------------------------
    measurement_quality: list[MeasurementQuality] = field(default_factory=list)
    """Quality assessment for each source that was present in the input."""
