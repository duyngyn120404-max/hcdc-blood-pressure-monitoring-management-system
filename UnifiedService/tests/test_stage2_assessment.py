"""Integration tests for Stage 2: run_stage2_assessment.

Each test case is driven by tests/data/stage2_test_cases.csv.
Each row is a self-contained patient payload. The test builds the dict
payload directly from CSV columns and calls run_stage2_assessment(),
asserting the expected_risk_level column.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from services.clinic_engine.stage2_comprehensive_assessment.assessment import (
    run_stage2_assessment,
)

# ---------------------------------------------------------------------------
# Load CSV
# ---------------------------------------------------------------------------
_CSV_PATH = Path(__file__).parent / "data" / "stage2_test_cases.csv"

_RISK_FACTORS = [
    "ageOver65", "male", "heartRateOver80", "overweight", "highLDLOrTriglyceride",
    "familyHistoryOfHypertension", "earlyMenopause", "smoking",
    "environmentalSocioeconomicFactors", "menopause", "sedentaryLifestyle",
    "diabetes", "familialHypercholesterolemia",
]

_HMOD = [
    "leftVentricularHypertrophy", "brainDamage", "heartDamage", "kidneyDamage",
    "vascularDamage", "ckdStage3", "pulsePressureOver60",
]

_CVD = [
    "coronaryArteryDisease", "heartFailure", "stroke", "peripheralVascularDisease",
    "atrialFibrillation", "ckdStage4", "ckdStage5",
]


def _bool(val: object) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, float) and val != val:  # NaN
        return False
    return str(val).strip().lower() in {"true", "1", "yes"}


def _row_to_payload(row: pd.Series) -> dict:
    return {
        "patientInfo": {
            "age": int(row["age"]) if pd.notna(row.get("age")) else None,
            "gender": str(row.get("gender", "unknown")),
        },
        "bp_stage": str(row["bp_stage"]),
        "riskFactors": {f: _bool(row.get(f, False)) for f in _RISK_FACTORS},
        "hmod": {f: _bool(row.get(f, False)) for f in _HMOD},
        "cardiovascularDisease": {f: _bool(row.get(f, False)) for f in _CVD},
    }


def _load_cases() -> list[tuple[str, str, dict, str]]:
    raw = pd.read_csv(_CSV_PATH)
    cases = []
    for _, row in raw.iterrows():
        tc_id = str(row["test_case_id"])
        desc = str(row["description"])
        payload = _row_to_payload(row)
        expected = str(row["expected_risk_level"])
        cases.append((tc_id, desc, payload, expected))
    return cases


_CASES = _load_cases()


def _case_ids() -> list[str]:
    return [f"{tc}_{desc[:40]}" for tc, desc, _, _ in _CASES]


@pytest.mark.parametrize("tc_id,description,payload,expected_risk", _CASES, ids=_case_ids())
def test_stage2_risk_level(
    tc_id: str,
    description: str,
    payload: dict,
    expected_risk: str,
) -> None:
    """run_stage2_assessment returns expected risk_level for each test case."""
    result = run_stage2_assessment(payload)

    assert "risk_level" in result, f"[{tc_id}] Missing 'risk_level' in result"
    assert result["risk_level"] == expected_risk, (
        f"[{tc_id}] risk_level mismatch: got={result['risk_level']!r} expected={expected_risk!r}"
    )


@pytest.mark.parametrize("tc_id,description,payload,expected_risk", _CASES, ids=_case_ids())
def test_stage2_output_keys(
    tc_id: str,
    description: str,
    payload: dict,
    expected_risk: str,
) -> None:
    """run_stage2_assessment always returns all required output keys."""
    result = run_stage2_assessment(payload)
    for key in ("risk_level", "recommendation", "explanation", "confidence"):
        assert key in result, f"[{tc_id}] Missing key '{key}' in result"


def test_stage2_accepts_dict_directly() -> None:
    """run_stage2_assessment accepts a plain dict without touching the filesystem."""
    payload = {
        "patientInfo": {"age": 60, "gender": "male"},
        "bp_stage": "stage1",
        "riskFactors": {"ageOver65": False, "male": True, "smoking": True, "ageOver65": False},
        "hmod": {},
        "cardiovascularDisease": {"coronaryArteryDisease": True},
    }
    result = run_stage2_assessment(payload)
    assert result["risk_level"] == "high"


def test_stage2_missing_cvd_all_false_no_rf_prehyp_is_low() -> None:
    """No RF, no CVD, no HMOD + prehyp 120-129 → low."""
    payload = {
        "patientInfo": {"age": 45, "gender": "female"},
        "bp_stage": "prehypertension_120_129_70_79",
        "riskFactors": {},
        "hmod": {},
        "cardiovascularDisease": {},
    }
    result = run_stage2_assessment(payload)
    assert result["risk_level"] == "low"


def test_stage2_confidence_is_string() -> None:
    """confidence field must be a non-empty string."""
    payload = {
        "patientInfo": {"age": 60, "gender": "male"},
        "bp_stage": "stage2",
        "riskFactors": {"ageOver65": True, "male": True, "smoking": True},
        "hmod": {},
        "cardiovascularDisease": {},
    }
    result = run_stage2_assessment(payload)
    assert isinstance(result["confidence"], str)
    assert len(result["confidence"]) > 0


def test_stage2_explanation_is_string() -> None:
    """explanation field must be a non-empty string."""
    payload = {
        "patientInfo": {"age": 70, "gender": "male"},
        "bp_stage": "stage2",
        "riskFactors": {"ageOver65": True, "male": True},
        "hmod": {"ckdStage3": True},
        "cardiovascularDisease": {},
    }
    result = run_stage2_assessment(payload)
    assert isinstance(result["explanation"], str)
    assert len(result["explanation"]) > 0
