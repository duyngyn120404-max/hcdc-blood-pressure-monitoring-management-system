"""Unit tests for services/ingestion/entity_extraction/extractor.py.

LLM is mocked — tests verify parsing, field merging with defaults,
birth_year derivation, reading_quality, and JSON fallback handling.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from services.ingestion.entity_extraction.extractor import extract


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_llm(payload: dict) -> MagicMock:
    """Return a mock LLM whose .chat() resolves to a vLLM-shaped response."""
    llm = MagicMock()
    llm.chat = AsyncMock(return_value={
        "choices": [{"message": {"content": json.dumps(payload)}}]
    })
    return llm


def _bp(systolic=120, diastolic=80, source="HBPM", **kwargs) -> dict:
    base = {
        "systolic": systolic, "diastolic": diastolic, "source": source,
        "day_period": None, "datetime": None, "position": None,
        "rested_minutes": None, "device_type": None, "device_validated": None,
    }
    return {**base, **kwargs}


def _full_payload(**overrides) -> dict:
    base = {
        "bp_readings": [],
        "patient_info": {"age": None, "birth_year": None, "gender": None},
        "risk_factors": {},
        "hmod": {},
        "cardiovascular_disease": {},
        "symptoms": [],
        "medications": [],
        "signals": {"uncertainty": False, "negation": False, "temporal": []},
        "vague_mentions": [],
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Basic extraction
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_extract_returns_extraction_result():
    llm = _make_llm(_full_payload())
    result = await extract("test message", llm)
    assert result is not None
    assert result.bp_readings == []
    assert result.symptoms == []


@pytest.mark.asyncio
async def test_extract_passes_message_to_llm():
    llm = _make_llm(_full_payload())
    await extract("huyết áp 145/92", llm)
    call_args = llm.chat.call_args
    messages = call_args.kwargs["messages"]
    assert any("huyết áp 145/92" in m["content"] for m in messages if m["role"] == "user")


@pytest.mark.asyncio
async def test_extract_bp_readings():
    reading = _bp(systolic=145, diastolic=92, source="HBPM", position="sitting", rested_minutes=5)
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("huyết áp 145/92", llm)
    assert len(result.bp_readings) == 1
    assert result.bp_readings[0]["systolic"] == 145
    assert result.bp_readings[0]["diastolic"] == 92


@pytest.mark.asyncio
async def test_extract_multiple_bp_readings():
    readings = [
        _bp(120, 80, source="HBPM"),
        _bp(135, 85, source="OBPM"),
    ]
    llm = _make_llm(_full_payload(bp_readings=readings))
    result = await extract("đo hai lần", llm)
    assert len(result.bp_readings) == 2


# ---------------------------------------------------------------------------
# Patient info & birth_year derivation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_extract_patient_info():
    llm = _make_llm(_full_payload(
        patient_info={"age": 55, "birth_year": None, "gender": "male"}
    ))
    result = await extract("tôi 55 tuổi", llm)
    assert result.patient_info["age"] == 55
    assert result.patient_info["gender"] == "male"


@pytest.mark.asyncio
async def test_birth_year_derived_from_age_when_missing():
    llm = _make_llm(_full_payload(
        patient_info={"age": 40, "birth_year": None, "gender": None}
    ))
    result = await extract("tôi 40 tuổi", llm)
    assert result.patient_info["birth_year"] == 2026 - 40


@pytest.mark.asyncio
async def test_birth_year_not_overwritten_when_present():
    llm = _make_llm(_full_payload(
        patient_info={"age": 40, "birth_year": 1985, "gender": None}
    ))
    result = await extract("msg", llm)
    assert result.patient_info["birth_year"] == 1985


# ---------------------------------------------------------------------------
# Risk factors — merging with defaults
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_extract_risk_factors_true():
    llm = _make_llm(_full_payload(risk_factors={"diabetes": True, "smoking": True}))
    result = await extract("tôi bị tiểu đường và hút thuốc", llm)
    assert result.risk_factors["diabetes"] is True
    assert result.risk_factors["smoking"] is True


@pytest.mark.asyncio
async def test_extract_risk_factors_missing_fields_default_to_false():
    llm = _make_llm(_full_payload(risk_factors={"diabetes": True}))
    result = await extract("msg", llm)
    assert result.risk_factors["diabetes"] is True
    assert result.risk_factors["smoking"] is False
    assert result.risk_factors["overweight"] is False


@pytest.mark.asyncio
async def test_extract_hmod_defaults():
    llm = _make_llm(_full_payload(hmod={"kidneyDamage": True}))
    result = await extract("msg", llm)
    assert result.hmod["kidneyDamage"] is True
    assert result.hmod["brainDamage"] is False


@pytest.mark.asyncio
async def test_extract_cvd_defaults():
    llm = _make_llm(_full_payload(cardiovascular_disease={"stroke": True}))
    result = await extract("msg", llm)
    assert result.cardiovascular_disease["stroke"] is True
    assert result.cardiovascular_disease["heartFailure"] is False


# ---------------------------------------------------------------------------
# Vague mentions & signals
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_extract_vague_mentions():
    llm = _make_llm(_full_payload(vague_mentions=["cardiovascular_disease", "hmod"]))
    result = await extract("tôi có bệnh tim mạch và tổn thương cơ quan", llm)
    assert "cardiovascular_disease" in result.vague_mentions
    assert "hmod" in result.vague_mentions


@pytest.mark.asyncio
async def test_extract_signals_uncertainty():
    llm = _make_llm(_full_payload(
        signals={"uncertainty": True, "negation": False, "temporal": ["hôm qua"]}
    ))
    result = await extract("msg", llm)
    assert result.signals["uncertainty"] is True
    assert result.signals["temporal"] == ["hôm qua"]


# ---------------------------------------------------------------------------
# Reading quality
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_reading_quality_complete():
    reading = _bp(
        120,
        80,
        source="HBPM",
        position="sitting",
        rested_minutes=5,
        datetime="2026-05-04T08:00:00+07:00",
        day_period="morning",
        device_validated=True,
    )
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("msg", llm)
    assert result.reading_quality[0]["status"] == "complete"
    assert result.reading_quality[0]["missing"] == []


@pytest.mark.asyncio
async def test_reading_quality_incomplete_missing_all_critical_fields():
    reading = _bp(120, 80, source=None, position=None, rested_minutes=None)
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("msg", llm)
    q = result.reading_quality[0]
    assert q["status"] == "incomplete"
    assert "source" in q["missing"]
    assert "position" in q["missing"]
    assert "rested_minutes" in q["missing"]


@pytest.mark.asyncio
async def test_reading_quality_index_matches_readings():
    readings = [_bp(), _bp(135, 85)]
    llm = _make_llm(_full_payload(bp_readings=readings))
    result = await extract("msg", llm)
    assert result.reading_quality[0]["index"] == 0
    assert result.reading_quality[1]["index"] == 1


# ---------------------------------------------------------------------------
# datetime & day_period handling
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_datetime_remains_null_for_clarification():
    reading = _bp(datetime=None)
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("msg", llm)
    assert result.bp_readings[0]["datetime"] is None


@pytest.mark.asyncio
async def test_datetime_preserved_when_present():
    reading = _bp(datetime="2026-05-04T08:00:00+00:00")
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("đo lúc 8 giờ ngày 04/05/2026", llm)
    assert result.bp_readings[0]["datetime"] == "2026-05-04T08:00:00+00:00"


@pytest.mark.asyncio
async def test_vague_morning_does_not_invent_clock_time():
    reading = _bp(
        datetime="2023-07-27T08:00:00",
        day_period="morning",
    )
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("đo sáng ngày 27/07", llm)
    assert result.bp_readings[0]["datetime"] is None
    assert result.bp_readings[0]["day_period"] == "morning"


@pytest.mark.asyncio
async def test_clarification_keeps_clock_from_user_history():
    reading = _bp(
        datetime="2023-07-27T08:00:00",
        day_period="morning",
        position="sitting",
        rested_minutes=10,
        device_validated=True,
    )
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    history = [
        {
            "role": "user",
            "content": "Tôi đo lúc 8h sáng ngày 27/07, tư thế ngồi",
        },
        {
            "role": "assistant",
            "content": "Bạn đã nghỉ bao lâu và máy đã được kiểm định chưa?",
        },
    ]
    result = await extract(
        "Tôi nghỉ 10 phút và máy đã được kiểm định",
        llm,
        history=history,
    )
    assert result.bp_readings[0]["datetime"].startswith("2026-07-27T08:00:00")


@pytest.mark.asyncio
async def test_day_period_inferred_from_datetime():
    reading = _bp(datetime="2026-05-04T08:30:00+00:00", day_period=None)
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("đo lúc 8:30 ngày 04/05/2026", llm)
    assert result.bp_readings[0]["day_period"] == "morning"


@pytest.mark.asyncio
async def test_day_period_preserved_when_present():
    reading = _bp(datetime="2026-05-04T08:30:00+00:00", day_period="evening")
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("đo lúc 8:30 ngày 04/05/2026", llm)
    assert result.bp_readings[0]["day_period"] == "evening"


@pytest.mark.asyncio
async def test_day_period_inferred_evening():
    reading = _bp(datetime="2026-05-04T19:00:00+00:00", day_period=None)
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("đo lúc 19:00 ngày 04/05/2026", llm)
    assert result.bp_readings[0]["day_period"] == "evening"


@pytest.mark.asyncio
async def test_reading_quality_requires_datetime_day_period_and_validated_device():
    reading = _bp(source="HBPM", position="sitting", rested_minutes=5,
                  datetime=None, day_period=None)
    llm = _make_llm(_full_payload(bp_readings=[reading]))
    result = await extract("msg", llm)
    assert result.reading_quality[0]["status"] == "incomplete"
    assert result.reading_quality[0]["missing"] == [
        "datetime",
        "day_period",
        "device_validated",
    ]


# ---------------------------------------------------------------------------
# Raw message preserved
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_raw_message_stored():
    llm = _make_llm(_full_payload())
    result = await extract("huyết áp buổi sáng 130/85", llm)
    assert result.raw_message == "huyết áp buổi sáng 130/85"


# ---------------------------------------------------------------------------
# JSON fallback parsing
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_extract_handles_markdown_wrapped_json():
    """LLM sometimes wraps JSON in ```json ... ``` — _parse_json must strip it."""
    payload = _full_payload(bp_readings=[_bp(150, 95)])
    raw_content = f"```json\n{json.dumps(payload)}\n```"
    llm = MagicMock()
    llm.chat = AsyncMock(return_value={
        "choices": [{"message": {"content": raw_content}}]
    })
    result = await extract("msg", llm)
    assert len(result.bp_readings) == 1
    assert result.bp_readings[0]["systolic"] == 150


@pytest.mark.asyncio
async def test_extract_handles_invalid_json_gracefully():
    """If LLM returns unparseable content, extractor returns empty ExtractionResult."""
    llm = MagicMock()
    llm.chat = AsyncMock(return_value={
        "choices": [{"message": {"content": "not json at all"}}]
    })
    result = await extract("msg", llm)
    assert result.bp_readings == []
    assert result.symptoms == []
