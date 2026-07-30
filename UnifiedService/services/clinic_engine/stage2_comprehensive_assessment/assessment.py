import json
from pathlib import Path
from typing import Any, Union

from .input.data_processing import process_payload
from .output.confidence_calculator import calculate_confidence
from .output.explanation_builder import build_explanation
from .output.recommendation_builder import build_recommendation
from .scoring.risk_classification import classify_risk_level


def load_patient_input(path: Union[Path, str]) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Input JSON file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError("Stage 2 input JSON must produce a mapping at the top level.")
    return payload


def run_stage2_assessment(
    path: Union[Path, str, dict[str, Any]],
    stage1_confidence: str | None = None,
    stage1_sys: float | None = None,
    stage1_dia: float | None = None,
    stage1_source: str | None = None,
) -> dict[str, Any]:
    if isinstance(path, dict):
        payload = path
    else:
        payload = load_patient_input(path)

    processed_data = process_payload(payload)
    risk_level = classify_risk_level(processed_data)
    explanation = build_explanation(processed_data, risk_level, stage1_sys, stage1_dia, stage1_source)
    recommendation = build_recommendation(risk_level, processed_data["bp_stage"])
    confidence = calculate_confidence(processed_data, stage1_confidence)

    return {
        "risk_level": risk_level,
        "recommendation": recommendation,
        "explanation": explanation,
        "confidence": confidence,
    }
