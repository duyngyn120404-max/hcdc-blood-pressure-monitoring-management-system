"""Build the 27-feature input vector for the LightGBM risk prediction model."""
from __future__ import annotations

from typing import Any

from services.clinic_engine.stage1_measurement_classification.schema import Stage1Result

# Ordered clinical fact keys from risk_model_artifacts.pkl
_CLINICAL_FACT_KEYS = [
    "ckd", "cvd", "diabetes", "dyslipidemia", "family_history_htn",
    "high_salt_diet", "obesity", "sedentary_lifestyle", "sleep_apnea", "smoking",
]

# Feature order must match model training (feature_names in .txt header)
_FEATURE_ORDER = [
    "systolic", "diastolic", "pulse_pressure", "rested_minutes", "device_validated",
    "num_risk_facts", "map",
    "day_period_evening", "day_period_morning", "day_period_night",
    "position_sitting", "position_standing",
    "device_type_manual", "device_type_microlife", "device_type_omron",
    "bp_source_clinic", "bp_source_manual",
    "fact_ckd", "fact_cvd", "fact_diabetes", "fact_dyslipidemia",
    "fact_family_history_htn", "fact_high_salt_diet", "fact_obesity",
    "fact_sedentary_lifestyle", "fact_sleep_apnea", "fact_smoking",
]


def build_features(
    stage1: Stage1Result,
    clinical_facts: dict[str, dict[str, bool]] | None,
    readings: list[dict[str, Any]],
) -> list[float]:
    """Build ordered feature vector from Stage1Result, clinical facts, and raw readings.

    Uses the most recent accepted reading for measurement context features.
    Returns a list of 27 floats in model feature order.
    """
        # DB stores clinical fact keys in camelCase; model expects snake_case aliases
    _KEY_MAP = {
        "kidneyDamage": "ckd",
        "ckdStage3": "ckd", "ckdStage4": "ckd", "ckdStage5": "ckd",
        "coronaryArteryDisease": "cvd", "heartFailure": "cvd", "stroke": "cvd",
        "peripheralVascularDisease": "cvd", "atrialFibrillation": "cvd",
        "diabetes": "diabetes",
        "highLDLOrTriglyceride": "dyslipidemia",
        "familialHypercholesterolemia": "dyslipidemia",
        "familyHistoryOfHypertension": "family_history_htn",
        "overweight": "obesity",
        "sedentaryLifestyle": "sedentary_lifestyle",
        "smoking": "smoking",
    }

    facts_flat: dict[str, bool] = {}
    for group_facts in (clinical_facts or {}).values():
        for raw_key, val in group_facts.items():
            mapped = _KEY_MAP.get(raw_key, raw_key)
            # OR-combine: if any source key maps to same target, True wins
            facts_flat[mapped] = facts_flat.get(mapped, False) or bool(val)

    num_risk_facts = sum(1 for k in _CLINICAL_FACT_KEYS if facts_flat.get(k, False))

    # Use most recent reading for measurement context
    last = readings[-1] if readings else {}
    systolic = float(last.get("systolic") or stage1.clinic_sys or 0)
    diastolic = float(last.get("diastolic") or stage1.clinic_dia or 0)
    pulse_pressure = systolic - diastolic
    map_val = diastolic + (pulse_pressure / 3)
    rested_minutes = float(last.get("rested_minutes") or 0)
    device_validated = float(bool(last.get("device_validated", False)))

    day_period = str(last.get("day_period") or "").lower()
    position = str(last.get("position") or "").lower()
    device_type = str(last.get("device_type") or "").lower()
    source = str(last.get("source") or stage1.source_used_category or "").lower()

    features = {
        "systolic": systolic,
        "diastolic": diastolic,
        "pulse_pressure": pulse_pressure,
        "rested_minutes": rested_minutes,
        "device_validated": device_validated,
        "num_risk_facts": float(num_risk_facts),
        "map": map_val,
        "day_period_evening": float(day_period == "evening"),
        "day_period_morning": float(day_period == "morning"),
        "day_period_night": float(day_period == "night"),
        "position_sitting": float(position == "sitting"),
        "position_standing": float(position == "standing"),
        "device_type_manual": float(device_type == "manual"),
        "device_type_microlife": float(device_type == "microlife"),
        "device_type_omron": float(device_type == "omron"),
        "bp_source_clinic": float(source == "clinic"),
        "bp_source_manual": float(source == "manual"),
    }

    for key in _CLINICAL_FACT_KEYS:
        features[f"fact_{key}"] = float(facts_flat.get(key, False))

    return [features[f] for f in _FEATURE_ORDER]
