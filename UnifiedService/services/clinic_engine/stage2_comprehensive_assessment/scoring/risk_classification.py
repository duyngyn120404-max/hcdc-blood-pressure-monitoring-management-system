from __future__ import annotations

from typing import Any

from services.clinic_engine.stage2_comprehensive_assessment.rules.rule_config import (
    Stage2RuleBook,
    load_rulebook,
)

_RULEBOOK: Stage2RuleBook = load_rulebook()


def _normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "y"}
    try:
        return bool(int(value))
    except (TypeError, ValueError):
        return False


def _normalize_bp_stage(bp_stage: str | None) -> str:
    if not bp_stage:
        return "unknown"

    normalized = bp_stage.strip().lower()
    for canonical, aliases in _RULEBOOK.bp_stage_aliases.items():
        if normalized in aliases:
            return canonical

    # substring fallback
    if "120-129" in normalized and "70-79" in normalized:
        return "prehypertension_120_129_70_79"
    if "130-139" in normalized and "80-89" in normalized:
        return "prehypertension_130_139_80_89"

    return "unknown"


def _count_non_special_risk_factors(risk_factors: dict[str, Any]) -> int:
    fields = _RULEBOOK.fields["regular_risk_factors"]
    return sum(_normalize_bool(risk_factors.get(field, False)) for field in fields)


def _resolve_outcome(outcomes: Any, bp_stage: str) -> str:
    stage_value = getattr(outcomes, bp_stage, None)
    if stage_value is not None:
        return stage_value
    return outcomes.default


def classify_risk_level(processed_data: dict[str, Any]) -> str:
    """Classify risk level according to the active stage2 rulebook."""
    risk_factors = processed_data.get("riskFactors", {}) or {}
    special = processed_data.get("special", {}) or {}
    hmod = processed_data.get("hmod", {}) or {}
    cardiovascular_disease = processed_data.get("cardiovascularDisease", {}) or {}
    bp_stage = _normalize_bp_stage(processed_data.get("bp_stage"))

    non_special_risk_count = _count_non_special_risk_factors(risk_factors)

    special_rf_fields = _RULEBOOK.fields["special_risk_factors"]
    has_diabetes = _normalize_bool(risk_factors.get("diabetes", False)) or _normalize_bool(
        special.get("diabetes", False)
    )
    has_fh = _normalize_bool(risk_factors.get("familialHypercholesterolemia", False)) or _normalize_bool(
        special.get("familialHypercholesterolemia", False)
    )

    hmod_fields = _RULEBOOK.fields["hmod_fields"]
    has_ckd_stage3 = _normalize_bool(hmod.get("ckdStage3", False))
    has_any_hmod = any(_normalize_bool(hmod.get(f, False)) for f in hmod_fields)

    cvd_fields = _RULEBOOK.fields["cardiovascular_disease_fields"]
    cardiovascular_disease_count = sum(
        _normalize_bool(cardiovascular_disease.get(f, False)) for f in cvd_fields
    )

    rules = _RULEBOOK.risk_rules

    # Rule 3: CVD present
    if cardiovascular_disease_count >= 1:
        return _resolve_outcome(rules.rule3_cvd.outcomes, bp_stage)

    # Rule 2: complex risk profile
    if non_special_risk_count >= 3 or has_diabetes or has_fh or has_ckd_stage3 or has_any_hmod:
        return _resolve_outcome(rules.rule2_complex.outcomes, bp_stage)

    # Rule 1: 1-2 risk factors
    if 1 <= non_special_risk_count <= 2:
        return _resolve_outcome(rules.rule1_mild.outcomes, bp_stage)

    # Default
    return _resolve_outcome(rules.default.outcomes, bp_stage)
