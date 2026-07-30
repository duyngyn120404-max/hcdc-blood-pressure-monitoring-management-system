"""Integration tests for Stage 1: run_symbolic_pipeline.

Each test case is driven by tests/data/stage1_test_cases.csv.
Rows sharing the same test_case_id are grouped into one patient DataFrame
and fed into run_symbolic_pipeline(). The result is validated against the
expected_* columns in the CSV.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from services.clinic_engine.stage1_measurement_classification.pipeline import (
    run_symbolic_pipeline,
)

# ---------------------------------------------------------------------------
# Load and group CSV into (test_case_id, description, df, expectations) tuples
# ---------------------------------------------------------------------------
_CSV_PATH = Path(__file__).parent / "data" / "stage1_test_cases.csv"

_EXPECTED_COLS = [
    "expected_bp_category",
    "expected_bp_stage",
    "expected_phenotype",
    "expected_tha_type",
]


def _load_cases() -> list[tuple[str, str, pd.DataFrame, dict[str, str]]]:
    raw = pd.read_csv(_CSV_PATH)
    cases: list[tuple[str, str, pd.DataFrame, dict[str, str]]] = []

    for tc_id, group in raw.groupby("test_case_id", sort=False):
        description = group["description"].iloc[0]
        expectations = {col: group[col].iloc[0] for col in _EXPECTED_COLS}

        pipeline_cols = [
            c for c in group.columns
            if c not in _EXPECTED_COLS + ["test_case_id", "description"]
        ]
        df = group[pipeline_cols].reset_index(drop=True)

        cases.append((tc_id, description, df, expectations))

    return cases


_CASES = _load_cases()


def _case_ids() -> list[str]:
    return [f"{tc}_{desc[:40]}" for tc, desc, _, _ in _CASES]


@pytest.mark.parametrize("tc_id,description,df,expectations", _CASES, ids=_case_ids())
def test_stage1_pipeline(
    tc_id: str,
    description: str,
    df: pd.DataFrame,
    expectations: dict[str, str],
) -> None:
    """Run symbolic pipeline for one test case and assert expected outputs."""
    results = run_symbolic_pipeline(df)

    assert len(results) >= 1, f"[{tc_id}] Expected at least 1 Stage1Result"

    r = results[0]

    assert r.bp_category == expectations["expected_bp_category"], (
        f"[{tc_id}] bp_category mismatch: got={r.bp_category!r} expected={expectations['expected_bp_category']!r}"
    )
    assert r.bp_stage == expectations["expected_bp_stage"], (
        f"[{tc_id}] bp_stage mismatch: got={r.bp_stage!r} expected={expectations['expected_bp_stage']!r}"
    )
    assert r.phenotype == expectations["expected_phenotype"], (
        f"[{tc_id}] phenotype mismatch: got={r.phenotype!r} expected={expectations['expected_phenotype']!r}"
    )
    assert r.tha_type == expectations["expected_tha_type"], (
        f"[{tc_id}] tha_type mismatch: got={r.tha_type!r} expected={expectations['expected_tha_type']!r}"
    )


def test_stage1_multi_patient_returns_correct_count() -> None:
    """TC_S1_16: When two distinct patients are in the same DataFrame, pipeline returns 2 results."""
    raw = pd.read_csv(_CSV_PATH)
    tc16 = raw[raw["test_case_id"] == "TC_S1_16"].copy()

    second = tc16.copy()
    second["patient_id"] = "P016B"
    combined = pd.concat([tc16, second], ignore_index=True)

    pipeline_cols = [c for c in combined.columns if c not in _EXPECTED_COLS + ["test_case_id", "description"]]
    results = run_symbolic_pipeline(combined[pipeline_cols])

    assert len(results) == 2, f"Expected 2 Stage1Results, got {len(results)}"


def test_stage1_pipeline_output_fields() -> None:
    """Pipeline output must always populate required fields on Stage1Result."""
    raw = pd.read_csv(_CSV_PATH)
    tc = raw[raw["test_case_id"] == "TC_S1_01"].copy()
    pipeline_cols = [c for c in tc.columns if c not in _EXPECTED_COLS + ["test_case_id", "description"]]
    results = run_symbolic_pipeline(tc[pipeline_cols])

    assert len(results) >= 1
    r = results[0]
    assert r.patient_id is not None
    assert r.bp_category is not None
    assert r.bp_stage is not None
    assert r.phenotype is not None
    assert r.tha_type is not None
    assert isinstance(r.measurement_quality, list)


def test_stage1_pipeline_raises_without_source_column() -> None:
    """Pipeline must raise ValueError when the 'source' column is missing."""
    df = pd.DataFrame({"patient_id": ["P999"], "systolic": [145], "diastolic": [92]})
    with pytest.raises(ValueError, match="source"):
        run_symbolic_pipeline(df)
