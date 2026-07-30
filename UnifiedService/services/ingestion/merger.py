"""Merge an accumulated ingestion state with a new partial ExtractionResult.

Merge strategies per field:
- bp_readings           : append, deduplicate by (systolic, diastolic, source)
- risk_factors/hmod/cvd : true wins — a True from any message is never overwritten by False
- patient_info          : last non-null wins per sub-field
- symptoms              : append + deduplicate (case-insensitive)
- signals.temporal      : append
- signals.uncertainty/negation : OR (True from any message wins)
"""
from __future__ import annotations

from services.ingestion.schema import ExtractionResult


def _dedup_readings(readings: list[dict]) -> list[dict]:
    """Merge readings with the same (systolic, diastolic, source).

    Clarification turns usually contain only one or two newly supplied fields.
    Preserve previously collected values and overwrite only fields that are
    explicitly non-null in the newer extraction.
    """
    seen: dict[tuple, dict] = {}
    for r in readings:
        key = (r.get("systolic"), r.get("diastolic"), r.get("source"))
        existing = seen.get(key, {})
        seen[key] = {
            **existing,
            **{field: value for field, value in r.items() if value is not None},
        }
    return list(seen.values())


def _merge_bool_dict(accumulated: dict, partial: dict) -> dict:
    """True wins: keep True from either side, never downgrade to False."""
    merged = dict(accumulated)
    for k, v in partial.items():
        if v is True:
            merged[k] = True
    return merged


def _merge_patient_info(accumulated: dict, partial: dict) -> dict:
    """Last non-null wins per sub-field."""
    merged = dict(accumulated)
    for k, v in partial.items():
        if v is not None:
            merged[k] = v
    return merged


def _dedup_list(existing: list[str], incoming: list[str]) -> list[str]:
    seen = {s.lower() for s in existing}
    result = list(existing)
    for item in incoming:
        if item.lower() not in seen:
            seen.add(item.lower())
            result.append(item)
    return result


def merge(accumulated: dict | None, partial: ExtractionResult) -> dict:
    """Return a merged state dict from accumulated state + new partial extraction.

    accumulated is None on the first message of a session.
    """
    if accumulated is None:
        accumulated = {}

    bp_readings = _dedup_readings(
        accumulated.get("bp_readings", []) + partial.bp_readings
    )

    risk_factors = _merge_bool_dict(
        accumulated.get("risk_factors", {}), partial.risk_factors
    )
    hmod = _merge_bool_dict(
        accumulated.get("hmod", {}), partial.hmod
    )
    cardiovascular_disease = _merge_bool_dict(
        accumulated.get("cardiovascular_disease", {}), partial.cardiovascular_disease
    )

    patient_info = _merge_patient_info(
        accumulated.get("patient_info", {}), partial.patient_info
    )

    symptoms = _dedup_list(
        accumulated.get("symptoms", []), partial.symptoms
    )

    prev_signals = accumulated.get("signals", {})
    signals = {
        "uncertainty": prev_signals.get("uncertainty", False) or partial.signals.get("uncertainty", False),
        "negation": prev_signals.get("negation", False) or partial.signals.get("negation", False),
        "temporal": prev_signals.get("temporal", []) + partial.signals.get("temporal", []),
    }

    return {
        "bp_readings": bp_readings,
        "patient_info": patient_info,
        "risk_factors": risk_factors,
        "hmod": hmod,
        "cardiovascular_disease": cardiovascular_disease,
        "symptoms": symptoms,
        "signals": signals,
    }


def state_to_extraction(state: dict) -> ExtractionResult:
    """Convert a merged state dict back to an ExtractionResult for the pipeline."""
    return ExtractionResult(
        bp_readings=state.get("bp_readings", []),
        patient_info=state.get("patient_info", {}),
        risk_factors=state.get("risk_factors", {}),
        hmod=state.get("hmod", {}),
        cardiovascular_disease=state.get("cardiovascular_disease", {}),
        symptoms=state.get("symptoms", []),
        signals=state.get("signals", {}),
    )
