"""Unit tests for services/ingestion/safety_check/checker.py — BP validation."""
from __future__ import annotations

from services.ingestion.safety_check.checker import check
from services.ingestion.schema import ExtractionResult


def _extraction(bp_readings: list[dict]) -> ExtractionResult:
    return ExtractionResult(bp_readings=bp_readings)


def _bp(systolic: int, diastolic: int) -> dict:
    return {"systolic": systolic, "diastolic": diastolic}


# ---------------------------------------------------------------------------
# Valid readings
# ---------------------------------------------------------------------------

def test_normal_bp_is_valid():
    result = check(_extraction([_bp(120, 80)]))
    assert result.is_valid is True
    assert result.flags == []


def test_elevated_bp_still_valid():
    result = check(_extraction([_bp(160, 100)]))
    assert result.is_valid is True


def test_high_bp_still_valid():
    result = check(_extraction([_bp(179, 110)]))
    assert result.is_valid is True


def test_no_readings_is_valid():
    result = check(_extraction([]))
    assert result.is_valid is True
    assert result.flags == []


def test_boundary_systolic_max_valid():
    result = check(_extraction([_bp(300, 80)]))
    assert result.is_valid is True


def test_boundary_systolic_min_valid():
    result = check(_extraction([_bp(50, 30)]))
    assert result.is_valid is True


# ---------------------------------------------------------------------------
# Invalid — out of range
# ---------------------------------------------------------------------------

def test_systolic_too_high():
    result = check(_extraction([_bp(301, 80)]))
    assert result.is_valid is False
    assert any("systolic" in f and "out of range" in f for f in result.flags)


def test_systolic_too_low():
    result = check(_extraction([_bp(49, 30)]))
    assert result.is_valid is False
    assert any("systolic" in f for f in result.flags)


def test_diastolic_too_high():
    result = check(_extraction([_bp(120, 201)]))
    assert result.is_valid is False
    assert any("diastolic" in f and "out of range" in f for f in result.flags)


def test_diastolic_too_low():
    result = check(_extraction([_bp(120, 29)]))
    assert result.is_valid is False
    assert any("diastolic" in f for f in result.flags)


# ---------------------------------------------------------------------------
# Invalid — physiologically impossible
# ---------------------------------------------------------------------------

def test_systolic_less_than_diastolic():
    result = check(_extraction([_bp(80, 120)]))
    assert result.is_valid is False
    assert any("systolic" in f and "diastolic" in f for f in result.flags)


def test_pulse_pressure_too_narrow():
    result = check(_extraction([_bp(110, 105)]))
    assert result.is_valid is False
    assert any("pulse pressure" in f for f in result.flags)


def test_pulse_pressure_exactly_min_valid():
    result = check(_extraction([_bp(90, 80)]))
    assert result.is_valid is True


# ---------------------------------------------------------------------------
# Multiple readings
# ---------------------------------------------------------------------------

def test_one_invalid_reading_makes_all_invalid():
    result = check(_extraction([_bp(120, 80), _bp(400, 80)]))
    assert result.is_valid is False


def test_all_valid_readings():
    result = check(_extraction([_bp(120, 80), _bp(135, 85), _bp(145, 90)]))
    assert result.is_valid is True
    assert result.flags == []


def test_multiple_flags_from_one_reading():
    result = check(_extraction([_bp(400, 5)]))
    assert result.is_valid is False
    assert len(result.flags) >= 2
