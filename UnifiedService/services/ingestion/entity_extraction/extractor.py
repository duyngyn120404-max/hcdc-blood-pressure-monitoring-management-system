from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

_TZ_ICT = timezone(timedelta(hours=7))
from typing import TYPE_CHECKING

from configs.config import ai_config, prompts
from services.ingestion.entity_extraction.completeness import check_reading_completeness
from services.ingestion.entity_extraction.rule_config import load_rulebook
from services.ingestion.schema import ExtractionResult

if TYPE_CHECKING:
    from integrations.llms.vllm import VLLMClient

_task_cfg = ai_config.get("llm", {}).get("tasks", {}).get("entity_extraction", {})
_TEMPERATURE: float = _task_cfg.get("temperature", 0.0)
_MAX_TOKENS: int = _task_cfg.get("max_tokens", 1024)
_SYSTEM_PROMPT: str = prompts.get("entity_extraction", {}).get("system", "")

_DEFAULTS = load_rulebook()
_DEFAULT_RISK_FACTORS = _DEFAULTS.risk_factors
_DEFAULT_HMOD = _DEFAULTS.hmod
_DEFAULT_CVD = _DEFAULTS.cardiovascular_disease
_DEFAULT_SIGNALS = _DEFAULTS.signals

_JSON_SCHEMA = {
    "name": "extraction_result",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "bp_readings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "systolic": {"type": "integer"},
                        "diastolic": {"type": "integer"},
                        "source": {"type": "string", "enum": ["HBPM", "OBPM", "ABPM"]},
                        "day_period": {"anyOf": [{"type": "string", "enum": ["morning", "afternoon", "evening", "night"]}, {"type": "null"}]},
                        "datetime": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                        "position": {"anyOf": [{"type": "string", "enum": ["sitting", "standing", "lying"]}, {"type": "null"}]},
                        "rested_minutes": {"anyOf": [{"type": "number"}, {"type": "null"}]},
                        "device_type": {"anyOf": [{"type": "string", "enum": ["upper_arm", "wrist"]}, {"type": "null"}]},
                        "device_name": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                        "device_validated": {"anyOf": [{"type": "boolean"}, {"type": "null"}]},
                    },
                    "required": ["systolic", "diastolic", "source", "day_period", "datetime", "position", "rested_minutes", "device_type", "device_name", "device_validated"],
                    "additionalProperties": False,
                },
            },
            "patient_info": {
                "type": "object",
                "properties": {
                    "age": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
                    "birth_year": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
                    "gender": {"anyOf": [{"type": "string", "enum": ["male", "female"]}, {"type": "null"}]},
                },
                "required": ["age", "birth_year", "gender"],
                "additionalProperties": False,
            },
            "risk_factors": {
                "type": "object",
                "properties": {k: {"type": "boolean"} for k in _DEFAULT_RISK_FACTORS},
                "required": list(_DEFAULT_RISK_FACTORS.keys()),
                "additionalProperties": False,
            },
            "hmod": {
                "type": "object",
                "properties": {k: {"type": "boolean"} for k in _DEFAULT_HMOD},
                "required": list(_DEFAULT_HMOD.keys()),
                "additionalProperties": False,
            },
            "cardiovascular_disease": {
                "type": "object",
                "properties": {k: {"type": "boolean"} for k in _DEFAULT_CVD},
                "required": list(_DEFAULT_CVD.keys()),
                "additionalProperties": False,
            },
            "symptoms": {"type": "array", "items": {"type": "string"}},
            "signals": {
                "type": "object",
                "properties": {
                    "uncertainty": {"type": "boolean"},
                    "negation": {"type": "boolean"},
                    "temporal": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["uncertainty", "negation", "temporal"],
                "additionalProperties": False,
            },
        },
        "required": ["bp_readings", "patient_info", "risk_factors", "hmod", "cardiovascular_disease", "symptoms", "signals"],
        "additionalProperties": False,
    },
}


async def extract(message: str, llm: "VLLMClient", history: list[dict] | None = None) -> ExtractionResult:
    """Extract BP readings, patient profile, risk factors, and signals from free-text message."""
    response = await llm.chat(
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            *(history or []),
            {"role": "user", "content": message},
        ],
        temperature=_TEMPERATURE,
        max_tokens=_MAX_TOKENS,
        response_format={"type": "json_schema", "json_schema": _JSON_SCHEMA},
    )
    raw = response["choices"][0]["message"]["content"]
    parsed = _parse_json(raw)
    raw_patient_info = parsed.get("patient_info", {})
    # derive birth_year from age if only age is present
    if raw_patient_info.get("birth_year") is None and raw_patient_info.get("age") is not None:
        raw_patient_info["birth_year"] = 2026 - raw_patient_info["age"]

    temporal = parsed.get("signals", {}).get("temporal", [])
    user_context = " ".join(
        str(item.get("content", ""))
        for item in (history or [])
        if item.get("role") == "user"
    )
    temporal_source = f"{user_context} {message}".strip()
    bp_readings = [
        _fill_reading_defaults(r, temporal, raw_message=temporal_source)
        for r in parsed.get("bp_readings", [])
    ]
    return ExtractionResult(
        bp_readings=bp_readings,
        patient_info=raw_patient_info,
        risk_factors={**_DEFAULT_RISK_FACTORS, **parsed.get("risk_factors", {})},
        hmod={**_DEFAULT_HMOD, **parsed.get("hmod", {})},
        cardiovascular_disease={**_DEFAULT_CVD, **parsed.get("cardiovascular_disease", {})},
        symptoms=parsed.get("symptoms", []),
        signals={**_DEFAULT_SIGNALS, **parsed.get("signals", {})},
        raw_message=message,
        reading_quality=check_reading_completeness(bp_readings),
    )


_PRESENT_TEMPORALS = {"hôm nay", "vừa", "vừa đo", "lúc nãy", "mới đo", "today", "just now"}

def _is_past_temporal(temporal_list: list[str]) -> bool:
    """Return True if any temporal expression refers to a time other than now/today."""
    if not temporal_list:
        return False
    return any(t.lower().strip() not in _PRESENT_TEMPORALS for t in temporal_list)


def _infer_day_period(dt: datetime) -> str:
    hour = dt.astimezone(_TZ_ICT).hour
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 18:
        return "afternoon"
    if 18 <= hour < 22:
        return "evening"
    return "night"


def _has_explicit_clock(value: str) -> bool:
    return bool(
        re.search(
            r"\b(?:[01]?\d|2[0-3])(?::[0-5]\d|h(?:[0-5]\d)?| giờ(?: [0-5]?\d(?: phút)?)?)\b",
            value.lower(),
        )
    )


def _has_explicit_year(value: str) -> bool:
    return bool(re.search(r"\b(?:19|20)\d{2}\b", value))


def _fill_reading_defaults(
    reading: dict,
    temporal: list[str] | None = None,
    *,
    raw_message: str = "",
) -> dict:
    reading = dict(reading)
    reading.setdefault("device_name", None)
    if reading.get("datetime") is not None:
        if not _has_explicit_clock(raw_message):
            # A vague period such as "sáng" must not be fabricated as 08:00.
            reading["datetime"] = None
        else:
            dt = datetime.fromisoformat(reading["datetime"])
            if not _has_explicit_year(raw_message):
                dt = dt.replace(year=datetime.now(_TZ_ICT).year)
            # User-entered measurement times are interpreted in Vietnam time.
            # Never pass a naive datetime to asyncpg/PostgreSQL, where the
            # server/session timezone could silently shift the instant.
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=_TZ_ICT)
            reading["datetime"] = dt.isoformat()
    if reading.get("day_period") is None and reading.get("datetime") is not None:
        # Only infer the period from an explicitly extracted datetime.
        # Missing datetime remains null so clarification can ask the user.
        if not _is_past_temporal(temporal or []):
            dt = datetime.fromisoformat(reading["datetime"])
            reading["day_period"] = _infer_day_period(dt)
    return reading


def _parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return {}
