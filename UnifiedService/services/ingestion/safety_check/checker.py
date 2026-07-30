from __future__ import annotations

from services.ingestion.safety_check.rule_config import SafetyCheckRuleBook, load_rulebook
from services.ingestion.schema import ExtractionResult, SafetyResult

_RULEBOOK: SafetyCheckRuleBook = load_rulebook()


def check(extraction: ExtractionResult) -> SafetyResult:
    """Validate BP readings — detect values that are physiologically impossible."""
    if not extraction.bp_readings:
        return SafetyResult(is_valid=True, flags=[])

    flags: list[str] = []
    invalid_indices: list[int] = []
    v = _RULEBOOK.bp_validation

    for i, r in enumerate(extraction.bp_readings):
        sys = r.get("systolic") or 0
        dia = r.get("diastolic") or 0
        reading_invalid = False

        if sys > v.systolic_max or sys < v.systolic_min:
            flags.append(f"systolic {sys} out of range [{v.systolic_min}–{v.systolic_max}]")
            reading_invalid = True

        if dia > v.diastolic_max or dia < v.diastolic_min:
            flags.append(f"diastolic {dia} out of range [{v.diastolic_min}–{v.diastolic_max}]")
            reading_invalid = True

        if sys > 0 and dia > 0:
            if sys < dia:
                flags.append(f"systolic {sys} < diastolic {dia} — impossible")
                reading_invalid = True
            elif sys - dia < v.min_pulse_pressure:
                flags.append(f"pulse pressure {sys - dia} < {v.min_pulse_pressure} — invalid")
                reading_invalid = True

        if reading_invalid:
            invalid_indices.append(i)

    return SafetyResult(is_valid=len(flags) == 0, flags=flags, invalid_indices=invalid_indices)
