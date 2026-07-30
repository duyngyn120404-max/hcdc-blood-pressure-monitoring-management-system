"""Unit tests for services/ingestion/merger.py — multi-turn state accumulation."""
from __future__ import annotations

from services.ingestion.merger import merge, state_to_extraction
from services.ingestion.schema import ExtractionResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extraction(**kwargs) -> ExtractionResult:
    defaults = dict(
        bp_readings=[],
        patient_info={"age": None, "birth_year": None, "gender": None},
        risk_factors={},
        hmod={},
        cardiovascular_disease={},
        symptoms=[],
        medications=[],
        signals={"uncertainty": False, "negation": False, "temporal": []},
        vague_mentions=[],
    )
    defaults.update(kwargs)
    return ExtractionResult(**defaults)


def _bp(systolic=120, diastolic=80, source="HBPM", day_period=None, datetime=None) -> dict:
    return {"systolic": systolic, "diastolic": diastolic, "source": source,
            "day_period": day_period, "datetime": datetime}


# ---------------------------------------------------------------------------
# First turn — no accumulated state
# ---------------------------------------------------------------------------

def test_first_turn_no_accumulated_state():
    partial = _extraction(bp_readings=[_bp(145, 92)])
    state = merge(None, partial)
    assert len(state["bp_readings"]) == 1
    assert state["bp_readings"][0]["systolic"] == 145


def test_first_turn_risk_factors_carried():
    partial = _extraction(risk_factors={"diabetes": True, "smoking": False})
    state = merge(None, partial)
    assert state["risk_factors"]["diabetes"] is True
    # merge chỉ copy field True — False bị bỏ qua, key không tồn tại trong state
    assert state["risk_factors"].get("smoking", False) is False


# ---------------------------------------------------------------------------
# BP readings — append + dedup
# ---------------------------------------------------------------------------

def test_second_turn_appends_new_bp_reading():
    turn1 = merge(None, _extraction(bp_readings=[_bp(145, 92)]))
    turn2 = merge(turn1, _extraction(bp_readings=[_bp(138, 88, source="OBPM")]))
    assert len(turn2["bp_readings"]) == 2


def test_duplicate_bp_reading_not_added_twice():
    reading = _bp(145, 92, source="HBPM")
    turn1 = merge(None, _extraction(bp_readings=[reading]))
    turn2 = merge(turn1, _extraction(bp_readings=[reading]))
    assert len(turn2["bp_readings"]) == 1


def test_same_values_different_source_not_deduped():
    turn1 = merge(None, _extraction(bp_readings=[_bp(145, 92, source="HBPM")]))
    turn2 = merge(turn1, _extraction(bp_readings=[_bp(145, 92, source="OBPM")]))
    assert len(turn2["bp_readings"]) == 2


def test_clarification_updates_day_period_on_same_reading():
    incomplete = {
        **_bp(130, 80, source="HBPM", day_period=None, datetime=None),
        "position": None,
        "rested_minutes": None,
        "device_validated": None,
    }
    complete = {
        **_bp(
            130,
            80,
            source="HBPM",
            day_period="morning",
            datetime="2026-07-27T08:00:00+07:00",
        ),
        "position": "sitting",
        "rested_minutes": 10,
        "device_validated": True,
    }

    turn1 = merge(None, _extraction(bp_readings=[incomplete]))
    turn2 = merge(turn1, _extraction(bp_readings=[complete]))

    assert len(turn2["bp_readings"]) == 1
    assert turn2["bp_readings"][0]["day_period"] == "morning"
    assert turn2["bp_readings"][0]["device_validated"] is True


def test_three_turns_accumulate_all_readings():
    t1 = merge(None, _extraction(bp_readings=[_bp(130, 85)]))
    t2 = merge(t1, _extraction(bp_readings=[_bp(135, 88)]))
    t3 = merge(t2, _extraction(bp_readings=[_bp(140, 90)]))
    assert len(t3["bp_readings"]) == 3


# ---------------------------------------------------------------------------
# Risk factors / HMOD / CVD — True wins
# ---------------------------------------------------------------------------

def test_true_risk_factor_not_overwritten_by_false():
    t1 = merge(None, _extraction(risk_factors={"diabetes": True}))
    t2 = merge(t1, _extraction(risk_factors={"diabetes": False}))
    assert t2["risk_factors"]["diabetes"] is True


def test_risk_factor_becomes_true_in_later_turn():
    t1 = merge(None, _extraction(risk_factors={"smoking": False}))
    t2 = merge(t1, _extraction(risk_factors={"smoking": True}))
    assert t2["risk_factors"]["smoking"] is True


def test_hmod_true_wins_across_turns():
    t1 = merge(None, _extraction(hmod={"kidneyDamage": False}))
    t2 = merge(t1, _extraction(hmod={"kidneyDamage": True}))
    assert t2["hmod"]["kidneyDamage"] is True


def test_cvd_true_wins_across_turns():
    t1 = merge(None, _extraction(cardiovascular_disease={"stroke": False}))
    t2 = merge(t1, _extraction(cardiovascular_disease={"stroke": True}))
    assert t2["cardiovascular_disease"]["stroke"] is True


def test_multiple_risk_factors_accumulate():
    t1 = merge(None, _extraction(risk_factors={"diabetes": True}))
    t2 = merge(t1, _extraction(risk_factors={"smoking": True}))
    assert t2["risk_factors"]["diabetes"] is True
    assert t2["risk_factors"]["smoking"] is True


# ---------------------------------------------------------------------------
# Patient info — last non-null wins
# ---------------------------------------------------------------------------

def test_patient_info_last_non_null_wins():
    t1 = merge(None, _extraction(patient_info={"age": 50, "birth_year": None, "gender": None}))
    t2 = merge(t1, _extraction(patient_info={"age": None, "birth_year": None, "gender": "female"}))
    assert t2["patient_info"]["age"] == 50
    assert t2["patient_info"]["gender"] == "female"


def test_patient_info_null_does_not_overwrite():
    t1 = merge(None, _extraction(patient_info={"age": 55, "birth_year": 1970, "gender": "male"}))
    t2 = merge(t1, _extraction(patient_info={"age": None, "birth_year": None, "gender": None}))
    assert t2["patient_info"]["age"] == 55
    assert t2["patient_info"]["gender"] == "male"


def test_patient_info_updated_in_later_turn():
    t1 = merge(None, _extraction(patient_info={"age": 40, "birth_year": None, "gender": None}))
    t2 = merge(t1, _extraction(patient_info={"age": 41, "birth_year": None, "gender": None}))
    assert t2["patient_info"]["age"] == 41


# ---------------------------------------------------------------------------
# Symptoms & medications — append + dedup case-insensitive
# ---------------------------------------------------------------------------

def test_symptoms_accumulated_across_turns():
    t1 = merge(None, _extraction(symptoms=["đau đầu"]))
    t2 = merge(t1, _extraction(symptoms=["chóng mặt"]))
    assert "đau đầu" in t2["symptoms"]
    assert "chóng mặt" in t2["symptoms"]


def test_duplicate_symptom_not_added_twice():
    t1 = merge(None, _extraction(symptoms=["đau đầu"]))
    t2 = merge(t1, _extraction(symptoms=["Đau Đầu"]))
    assert t2["symptoms"].count("đau đầu") + t2["symptoms"].count("Đau Đầu") == 1


def test_medications_accumulated_across_turns():
    t1 = merge(None, _extraction(medications=["amlodipine"]))
    t2 = merge(t1, _extraction(medications=["losartan"]))
    assert "amlodipine" in t2["medications"]
    assert "losartan" in t2["medications"]


def test_duplicate_medication_not_added_twice():
    t1 = merge(None, _extraction(medications=["Amlodipine"]))
    t2 = merge(t1, _extraction(medications=["amlodipine"]))
    assert len(t2["medications"]) == 1


# ---------------------------------------------------------------------------
# Signals — OR for booleans, append for temporal
# ---------------------------------------------------------------------------

def test_signals_uncertainty_or_across_turns():
    t1 = merge(None, _extraction(signals={"uncertainty": False, "negation": False, "temporal": []}))
    t2 = merge(t1, _extraction(signals={"uncertainty": True, "negation": False, "temporal": []}))
    assert t2["signals"]["uncertainty"] is True


def test_signals_uncertainty_stays_true():
    t1 = merge(None, _extraction(signals={"uncertainty": True, "negation": False, "temporal": []}))
    t2 = merge(t1, _extraction(signals={"uncertainty": False, "negation": False, "temporal": []}))
    assert t2["signals"]["uncertainty"] is True


def test_signals_temporal_appended():
    t1 = merge(None, _extraction(signals={"uncertainty": False, "negation": False, "temporal": ["hôm qua"]}))
    t2 = merge(t1, _extraction(signals={"uncertainty": False, "negation": False, "temporal": ["tuần trước"]}))
    assert "hôm qua" in t2["signals"]["temporal"]
    assert "tuần trước" in t2["signals"]["temporal"]


# ---------------------------------------------------------------------------
# Vague mentions — only from latest turn
# ---------------------------------------------------------------------------

def test_vague_mentions_only_from_latest_turn():
    t1 = merge(None, _extraction(vague_mentions=["cardiovascular_disease"]))
    t2 = merge(t1, _extraction(vague_mentions=["hmod"]))
    assert t2["vague_mentions"] == ["hmod"]
    assert "cardiovascular_disease" not in t2["vague_mentions"]


def test_vague_mentions_empty_if_latest_turn_has_none():
    t1 = merge(None, _extraction(vague_mentions=["cardiovascular_disease"]))
    t2 = merge(t1, _extraction(vague_mentions=[]))
    assert t2["vague_mentions"] == []


# ---------------------------------------------------------------------------
# state_to_extraction round-trip
# ---------------------------------------------------------------------------

def test_state_to_extraction_round_trip():
    partial = _extraction(
        bp_readings=[_bp(145, 92)],
        risk_factors={"diabetes": True},
        symptoms=["đau đầu"],
    )
    state = merge(None, partial)
    extraction = state_to_extraction(state)
    assert extraction.bp_readings[0]["systolic"] == 145
    assert extraction.risk_factors["diabetes"] is True
    assert "đau đầu" in extraction.symptoms
