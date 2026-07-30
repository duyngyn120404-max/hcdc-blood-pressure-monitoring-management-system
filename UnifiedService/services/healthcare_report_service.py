"""Healthcare report service — runs clinic engine pipeline and builds structured report."""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

import pandas as pd

from observability import aspan
from repositories import AssessmentRepository
from services.clinic_engine import run_stage2_assessment, run_symbolic_pipeline
from services.clinic_engine.ml_risk.feature_builder import build_features
from services.clinic_engine.ml_risk.predictor import predict_risk
from services.clinic_engine.stage1_measurement_classification.reasoning import build_stage1_reasoning
from services.clinic_engine.stage1_measurement_classification.schema import Stage1Result

_HYPERTENSION_CATEGORY = "hypertension"
_HBPM_REQUIRED_DAYS = 7
logger = logging.getLogger(__name__)


def _current_week_bounds() -> tuple[date, date]:
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    return week_start, week_start + timedelta(days=6)


def _build_stage2_payload(
    stage1: Stage1Result,
    db_data: dict[str, Any],
    clinical_facts: dict[str, dict[str, bool]] | None = None,
) -> dict[str, Any]:
    """Assemble stage2 payload from Stage1Result, DB data, and accepted clinical facts."""
    classification = db_data.get("classification") or {}
    bp_stage = stage1.bp_stage or classification.get("bp_stage")
    facts = clinical_facts or {}

    return {
        "patientInfo": {
            "user_id": stage1.patient_id,
        },
        "bp_stage": bp_stage,
        "riskFactors": facts.get("risk_factor", {}),
        "hmod": facts.get("hmod", {}),
        "cardiovascularDisease": facts.get("cardiovascular_disease", {}),
    }


def _build_report(
    user_id: str,
    stage1: Stage1Result | None,
    stage2_result: dict[str, Any] | None,
    db_data: dict[str, Any],
    clinical_facts: dict[str, dict[str, bool]] | None = None,
    ml_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the structured healthcare report JSON."""
    classification = db_data.get("classification") or {}
    evaluations = db_data.get("measurement_evaluations") or []
    clinical_reasoning = db_data.get("clinical_reasoning")
    risk_assessment = db_data.get("risk_assessment")
    risk_reasoning = db_data.get("risk_reasoning")

    pipeline_ran = stage1 is not None

    live_classification: dict[str, Any] = {}
    if stage1:
        live_classification = {
            "bp_category": stage1.bp_category,
            "bp_stage": stage1.bp_stage,
            "phenotype": stage1.phenotype,
            "tha_type": stage1.tha_type,
            "source_used": stage1.source_used_category,
            "source_value": stage1.source_value_used,
            "confidence": stage1.category_confidence,
            "flags": {
                "category": stage1.category_flags,
                "stage": stage1.stage_flags,
                "phenotype": stage1.phenotype_flags,
            },
            "averages": {
                "clinic": {"sys": stage1.clinic_sys, "dia": stage1.clinic_dia},
                "home": {"sys": stage1.home_sys, "dia": stage1.home_dia},
                "abpm": {"sys": stage1.abpm_sys, "dia": stage1.abpm_dia},
            },
            "measurement_quality": [
                {
                    "source": q.source,
                    "quality_score": q.quality_score,
                    "quality_level": q.quality_level,
                    "usable": q.usable,
                    "flags": q.flags,
                }
                for q in stage1.measurement_quality
            ],
        }

    live_risk: dict[str, Any] = {}
    if stage2_result:
        live_risk = {
            "risk_level": stage2_result.get("risk_level"),
            "recommendation": stage2_result.get("recommendation"),
            "explanation": stage2_result.get("explanation"),
            "confidence": stage2_result.get("confidence"),
        }

    if live_classification:
        classification_data_source = "live"
        classification_data_timestamp = None
    elif classification:
        classification_data_source = "cached"
        classification_data_timestamp = classification.get("created_at")
    else:
        classification_data_source = "none"
        classification_data_timestamp = None

    if live_risk:
        risk_data_source = "live"
        risk_data_timestamp = None
    elif risk_assessment:
        risk_data_source = "cached"
        risk_data_timestamp = risk_assessment.get("created_at")
    else:
        risk_data_source = "none"
        risk_data_timestamp = None

    week_start, week_end = _current_week_bounds()

    return {
        "user_id": user_id,
        "week_start": week_start.isoformat(),
        "week_end": week_end.isoformat(),
        "classification": {
            **(live_classification or {
                "bp_category": classification.get("bp_category"),
                "bp_stage": classification.get("bp_stage"),
                "phenotype": classification.get("phenotype"),
                "source_used": classification.get("source_used"),
                "confidence": classification.get("confidence"),
            }),
            "data_source": classification_data_source,
            "data_timestamp": classification_data_timestamp,
        },
        "clinical_reasoning": clinical_reasoning,
        "risk": {
            **(live_risk or (
                {
                    "risk_level": risk_assessment.get("risk_level"),
                    "recommendation": risk_reasoning.get("recommendation") if risk_reasoning else None,
                    "explanation": risk_reasoning.get("explanation") if risk_reasoning else None,
                    "confidence": risk_reasoning.get("confidence") if risk_reasoning else None,
                }
                if risk_assessment
                else {}
            )),
            "data_source": risk_data_source,
            "data_timestamp": risk_data_timestamp,
        } if (live_risk or risk_assessment) else None,
        "clinical_facts": clinical_facts or {},
        "ml_risk": ml_result,
        "protocol_check": _build_protocol_check(readings=db_data.get("_report_readings") or []),
        "pipeline_ran": pipeline_ran,
    }


def _build_protocol_check(readings: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize home BP protocol completion for patient-facing guidance."""
    home_by_day: dict[str, set[str]] = {}
    for reading in readings:
        source = str(reading.get("source") or "").lower()
        if source not in {"home", "hbpm"}:
            continue
        measured_at = reading.get("datetime")
        if not measured_at:
            continue
        try:
            measured_date = pd.to_datetime(measured_at).date().isoformat()
        except Exception:
            continue
        period = str(reading.get("day_period") or "").lower()
        home_by_day.setdefault(measured_date, set()).add(period)

    completed_days = sum(
        1 for periods in home_by_day.values()
        if {"morning", "evening"}.issubset(periods)
    )
    morning_days = sum(1 for periods in home_by_day.values() if "morning" in periods)
    evening_days = sum(1 for periods in home_by_day.values() if "evening" in periods)
    missing_days = max(_HBPM_REQUIRED_DAYS - completed_days, 0)
    is_complete = completed_days >= _HBPM_REQUIRED_DAYS

    if is_complete:
        message = "Bạn đã hoàn thành đủ 7 ngày đo tại nhà với dữ liệu sáng và tối."
    elif completed_days == 0:
        message = "Bạn chưa có ngày nào đủ cả lần đo sáng và tối. Hãy đo sáng và tối mỗi ngày trong 7 ngày."
    else:
        message = f"Bạn đã hoàn thành {completed_days}/7 ngày đủ sáng và tối. Cần thêm {missing_days} ngày đo đầy đủ."

    return {
        "source": "HBPM",
        "required_days": _HBPM_REQUIRED_DAYS,
        "completed_days": completed_days,
        "missing_days": missing_days,
        "morning_days": morning_days,
        "evening_days": evening_days,
        "total_days": len(home_by_day),
        "is_complete": is_complete,
        "message": message,
    }


class HealthcareReportService:
    def __init__(self, repo: AssessmentRepository) -> None:
        self._repo = repo

    async def generate(
        self,
        user_id: str,
        readings: list[dict[str, Any]],
        clinical_facts: dict[str, dict[str, bool]] | None = None,
    ) -> dict[str, Any]:
        """Run clinic engine pipeline and return structured healthcare report.

        Flow:
          1. Stage 1 — BP measurement classification from provided readings
          2. Check if bp_category == 'hypertension'
             - Yes → Stage 2 — cardiovascular risk assessment using clinical_facts
             - No  → skip Stage 2
          3. Fetch existing DB data for context
          4. Build and return structured JSON report
        """
        async with aspan(
            "healthcare_report.generate",
            as_type="chain",
            input={"user_id": user_id, "readings_count": len(readings)},
            metadata={"user_id": user_id},
        ) as root:
            stage1: Stage1Result | None = None
            stage2_result: dict[str, Any] | None = None
            ml_result: dict[str, Any] | None = None

            async with aspan("healthcare_report.fetch_db", as_type="span") as s_db:
                db_data = await self._repo.fetch_healthcare_data(user_id)
                if clinical_facts is None:
                    clinical_facts = await self._repo.fetch_accepted_clinical_facts(user_id)
                if not readings:
                    readings = await self._repo.fetch_accepted_bp_readings(user_id)
                db_data["_report_readings"] = readings
                s_db.update(output={"has_classification": bool(db_data.get("classification")), "has_risk": bool(db_data.get("risk_assessment")), "readings_from_db": len(readings)})

            if not readings:
                raise ValueError("Cannot generate healthcare report: no accepted blood pressure readings found.")

            async with aspan(
                "healthcare_report.stage1",
                as_type="span",
                input={"readings_count": len(readings), "user_id": user_id},
            ) as s1:
                df = pd.DataFrame(readings)
                if "user_id" in df.columns and "patient_id" not in df.columns:
                    df = df.rename(columns={"user_id": "patient_id"})

                results = run_symbolic_pipeline(df)
                stage1 = results[0] if results else None

                has_hypertension = stage1 is not None and stage1.bp_category == _HYPERTENSION_CATEGORY
                s1.update(output={
                    "bp_category": stage1.bp_category if stage1 else None,
                    "bp_stage": stage1.bp_stage if stage1 else None,
                    "phenotype": stage1.phenotype if stage1 else None,
                    "has_hypertension": has_hypertension,
                    "confidence": stage1.category_confidence if stage1 else None,
                })

                if stage1:
                    classification_id = await self._repo.persist_stage1(user_id, _stage1_to_summary(stage1))
                    reasoning = build_stage1_reasoning(stage1)
                    await self._repo.persist_clinical_reasoning(user_id, classification_id, reasoning)

                    async with aspan("healthcare_report.ml_risk", as_type="span") as s_ml:
                        try:
                            features = build_features(stage1, clinical_facts, readings)
                            ml_result = predict_risk(features)
                            await self._repo.persist_ml_risk(user_id, classification_id, ml_result)
                            s_ml.update(output={"risk_score": ml_result["risk_score"], "risk_label": ml_result["risk_label"]})
                        except Exception as exc:
                            ml_result = None
                            s_ml.update(output={"error": str(exc)[:300]})

                if has_hypertension and stage1:
                    facts_summary = {
                        grp: list(keys.keys())
                        for grp, keys in (clinical_facts or {}).items()
                        if keys
                    }
                    async with aspan(
                        "healthcare_report.stage2",
                        as_type="span",
                        input={
                            "bp_stage": stage1.bp_stage,
                            "clinical_facts_groups": facts_summary,
                        },
                    ) as s2:
                        stage2_payload = _build_stage2_payload(stage1, db_data, clinical_facts)
                        _src = stage1.source_used_category
                        _sys_map = {"clinic": stage1.clinic_sys, "home": stage1.home_sys, "abpm_24h": stage1.abpm_sys}
                        _dia_map = {"clinic": stage1.clinic_dia, "home": stage1.home_dia, "abpm_24h": stage1.abpm_dia}
                        stage2_result = run_stage2_assessment(
                            stage2_payload,
                            stage1_confidence=stage1.category_confidence,
                            stage1_sys=_sys_map.get(_src),
                            stage1_dia=_dia_map.get(_src),
                            stage1_source=_src,
                        )
                        await self._repo.persist_stage2(user_id, classification_id, stage2_result)
                        s2.update(output={
                            "risk_level": stage2_result.get("risk_level") if stage2_result else None,
                            "confidence": stage2_result.get("confidence") if stage2_result else None,
                            "recommendation": str(stage2_result.get("recommendation", ""))[:300] if stage2_result else None,
                        })

            if stage1 is None:
                raise ValueError("Cannot generate healthcare report: blood pressure readings could not be classified.")

            report = _build_report(user_id, stage1, stage2_result, db_data, clinical_facts, ml_result)

            if report.get("pipeline_ran"):
                try:
                    report_id = await self._repo.persist_healthcare_report(
                        user_id,
                        report,
                        readings_count=len(readings),
                    )
                    persisted_report = await self._repo.fetch_healthcare_report_by_id(user_id, report_id)
                    if persisted_report:
                        report = persisted_report
                    else:
                        report["id"] = report_id
                except Exception:
                    logger.exception("Failed to persist healthcare report for user=%s", user_id)
                    raise

            root.update(output=report)

        return report


def _stage1_to_summary(stage1: Stage1Result) -> dict[str, Any]:
    """Convert Stage1Result to the dict format expected by AssessmentRepository.persist_stage1."""
    summary: dict[str, Any] = {
        "bp_category": stage1.bp_category,
        "bp_stage": stage1.bp_stage,
        "phenotype": stage1.phenotype,
        "source_used_category": stage1.source_used_category,
        "source_value_used": stage1.source_value_used,
        "category_confidence": stage1.category_confidence,
        "category_flags": stage1.category_flags,
        "stage_flags": stage1.stage_flags,
        "phenotype_flags": stage1.phenotype_flags,
    }
    for q in stage1.measurement_quality:
        src_key = "abpm" if q.source == "abpm_24h" else q.source
        summary[f"{src_key}_quality_score"] = q.quality_score
        summary[f"{src_key}_quality_level"] = q.quality_level
        summary[f"{src_key}_quality_usable"] = q.usable
        summary[f"{src_key}_quality_flags"] = q.flags
    return summary
