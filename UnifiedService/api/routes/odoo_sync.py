"""Internal Odoo sync endpoints."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request

from configs.config import settings
from repositories.notifications import NotificationRepository

router = APIRouter()
_VALID_STATES = {"new", "in_review", "reviewed", "cancelled"}
_RISK_LABELS = {
    "normal": "Bình thường",
    "need_attention": "Cần lưu ý",
    "urgent": "Khẩn cấp",
    "critical": "Nguy kịch",
    "low": "Thấp",
    "moderate": "Trung bình",
    "medium": "Trung bình",
    "high": "Cao",
    "very_high": "Rất cao",
}
_DECISION_LABELS = {
    "agree_with_ai": "Đồng ý với đánh giá",
    "change_risk": "Điều chỉnh mức nguy cơ",
    "false_alarm": "Cảnh báo không phù hợp",
    "need_immediate_exam": "Cần khám ngay",
}
_REFERRAL_DEPARTMENT_LABELS = {
    "emergency": "Cấp cứu",
    "cardiology": "Tim mạch",
    "respiratory": "Hô hấp",
    "endocrinology": "Nội tiết",
    "general_checkup": "Khám tổng quát",
    "home_monitoring": "Theo dõi tại nhà",
}


def _assert_internal_api_key(x_internal_api_key: str | None) -> None:
    if not x_internal_api_key or x_internal_api_key != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid internal API key")


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return value


def _rows(rows: list[Any]) -> list[dict[str, Any]]:
    return [_json_value(dict(row)) for row in rows]


def _optional_str(payload: dict[str, Any], key: str) -> str | None:
    value = payload.get(key)
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail=f"{key} must be a string")
    return value


def _required_str(payload: dict[str, Any], key: str) -> str:
    value = _optional_str(payload, key)
    if not value:
        raise HTTPException(status_code=400, detail=f"{key} is required")
    return value


def _optional_date(payload: dict[str, Any], key: str) -> datetime | None:
    raw = _optional_str(payload, key)
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"{key} must be an ISO date string") from exc


@router.get("/odoo/sync-data")
async def get_odoo_sync_data(
    request: Request,
    x_internal_api_key: str | None = Header(default=None, alias="X-Internal-Api-Key"),
) -> dict[str, Any]:
    _assert_internal_api_key(x_internal_api_key)
    db = request.app.state.db_pool

    patients = await db.fetch(
        """
        SELECT id::text AS id,
               full_name,
               email,
               phone_number,
               gender,
               metadata,
               height,
               weight,
               age,
               ARRAY(
                   SELECT fact_key
                     FROM clinical_facts
                    WHERE user_id = users.id
                      AND status = 'accepted'
                      AND value = true
                      AND fact_group = 'risk_factor'
                    ORDER BY fact_key
               ) AS risk_factors,
               ARRAY(
                   SELECT fact_key
                     FROM clinical_facts
                    WHERE user_id = users.id
                      AND status = 'accepted'
                      AND value = true
                      AND fact_group = 'hmod'
                    ORDER BY fact_key
               ) AS hmod_items,
               ARRAY(
                   SELECT fact_key
                     FROM clinical_facts
                    WHERE user_id = users.id
                      AND status = 'accepted'
                      AND value = true
                      AND fact_group = 'cardiovascular_disease'
                    ORDER BY fact_key
               ) AS cardiovascular_diseases,
               created_at,
               updated_at
          FROM users
         ORDER BY created_at, id
        """
    )

    health_records = await db.fetch(
        """
        WITH session_readings AS (
            SELECT measurement_sessions.id,
                   measurement_sessions.user_id,
                   measurement_sessions.measured_at,
                   measurement_sessions.day_period,
                   measurement_sessions.source,
                   measurement_sessions.position,
                   measurement_sessions.rested_minutes,
                   measurement_sessions.device_type,
                   measurement_sessions.device_name,
                   measurement_sessions.device_validated,
                   measurement_sessions.status,
                   AVG(bp_readings.systolic)::integer AS systolic_bp,
                   AVG(bp_readings.diastolic)::integer AS diastolic_bp,
                   COUNT(bp_readings.id) AS readings_count
              FROM measurement_sessions
              LEFT JOIN bp_readings
                ON bp_readings.session_id = measurement_sessions.id
             GROUP BY measurement_sessions.id
        )
        SELECT id::text AS id,
               user_id::text AS patient_id,
               measured_at,
               systolic_bp,
               diastolic_bp,
               null::integer AS heart_rate,
               null::numeric AS temperature,
               null::numeric AS spo2,
               null::numeric AS glucose,
               null::numeric AS bmi,
               null::text AS ai_risk_level,
               null::numeric AS ai_confidence,
               'BP measurement session'::text AS ai_label,
               null::text AS ai_summary,
               null::text AS ai_reason,
               null::timestamptz AS classified_at,
               concat_ws(
                   E'\\n',
                   'Source: ' || coalesce(source, 'unknown'),
                   'Day period: ' || coalesce(day_period, 'unknown'),
                   'Position: ' || coalesce(position, 'unknown'),
                   'Rested minutes: ' || coalesce(rested_minutes::text, 'unknown'),
                   'Device: ' || coalesce(device_type, 'unknown'),
                   'Device name: ' || coalesce(device_name, 'unknown'),
                   'Validated device: ' || coalesce(device_validated::text, 'unknown'),
                   'Status: ' || coalesce(status, 'unknown'),
                   'Readings count: ' || readings_count::text
               ) AS raw_note
          FROM session_readings
         ORDER BY measured_at, id
        """
    )

    report_records = await db.fetch(
        """
        SELECT ('report:' || id::text) AS id,
               user_id::text AS patient_id,
               coalesce(updated_at, created_at) AS measured_at,
               coalesce(home_sys, clinic_sys, abpm_sys)::integer AS systolic_bp,
               coalesce(home_dia, clinic_dia, abpm_dia)::integer AS diastolic_bp,
               null::integer AS heart_rate,
               null::numeric AS temperature,
               null::numeric AS spo2,
               null::numeric AS glucose,
               null::numeric AS bmi,
               risk_level AS ai_risk_level,
               risk_confidence AS ai_confidence,
               concat_ws(' ', bp_category, bp_stage, phenotype) AS ai_label,
               risk_recommendation AS ai_summary,
               risk_explanation AS ai_reason,
               coalesce(updated_at, created_at) AS classified_at,
               concat_ws(
                   E'\\n',
                   'Healthcare report',
                   'Week: ' || week_start::text || ' to ' || week_end::text,
                   'BP category: ' || coalesce(bp_category, 'unknown'),
                   'BP stage: ' || coalesce(bp_stage, 'unknown'),
                   'Phenotype: ' || coalesce(phenotype, 'unknown'),
                   'Readings count: ' || readings_count::text
               ) AS raw_note,
               id::text AS report_id
          FROM healthcare_reports
         ORDER BY coalesce(updated_at, created_at), id
        """
    )

    report_rows = _rows(report_records)
    return {
        "patients": _rows(patients),
        "health_records": _rows(health_records) + report_rows,
        "classifications": [row for row in report_rows if row.get("ai_risk_level")],
    }


@router.post("/doctor-review-cases")
async def upsert_doctor_review_case(
    request: Request,
    payload: dict[str, Any],
    x_internal_api_key: str | None = Header(default=None, alias="X-Internal-Api-Key"),
) -> dict[str, Any]:
    _assert_internal_api_key(x_internal_api_key)

    odoo_case_id = payload.get("odooCaseId")
    if not isinstance(odoo_case_id, int) or odoo_case_id <= 0:
        raise HTTPException(status_code=400, detail="odooCaseId must be a positive integer")

    state = _required_str(payload, "state")
    if state not in _VALID_STATES:
        raise HTTPException(status_code=400, detail="state is invalid")

    user_id = _required_str(payload, "userId")
    db = request.app.state.db_pool
    await db.execute(
        """
        INSERT INTO users (id)
        VALUES ($1::uuid)
        ON CONFLICT (id) DO NOTHING
        """,
        user_id,
    )

    row = await db.fetchrow(
        """
        INSERT INTO doctor_review_cases (
            odoo_case_id,
            odoo_case_name,
            external_classification_id,
            healthcare_report_id,
            user_id,
            external_health_record_id,
            state,
            ai_risk_level,
            final_risk_level,
            doctor_decision,
            review_note,
            assigned_doctor_name,
            reviewed_by_name,
            reviewed_at,
            is_referred,
            referral_department,
            referral_reason,
            referred_by_name,
            referred_at
        ) VALUES (
            $1, $2, $3, $4::uuid, $5::uuid, $6, $7, $8, $9, $10,
            $11, $12, $13, $14, $15, $16, $17, $18, $19
        )
        ON CONFLICT (odoo_case_id) DO UPDATE SET
            odoo_case_name = EXCLUDED.odoo_case_name,
            external_classification_id = EXCLUDED.external_classification_id,
            healthcare_report_id = EXCLUDED.healthcare_report_id,
            user_id = EXCLUDED.user_id,
            external_health_record_id = EXCLUDED.external_health_record_id,
            state = EXCLUDED.state,
            ai_risk_level = EXCLUDED.ai_risk_level,
            final_risk_level = EXCLUDED.final_risk_level,
            doctor_decision = EXCLUDED.doctor_decision,
            review_note = EXCLUDED.review_note,
            assigned_doctor_name = EXCLUDED.assigned_doctor_name,
            reviewed_by_name = EXCLUDED.reviewed_by_name,
            reviewed_at = EXCLUDED.reviewed_at,
            is_referred = EXCLUDED.is_referred,
            referral_department = EXCLUDED.referral_department,
            referral_reason = EXCLUDED.referral_reason,
            referred_by_name = EXCLUDED.referred_by_name,
            referred_at = EXCLUDED.referred_at
        RETURNING
            id::text,
            odoo_case_id,
            healthcare_report_id::text,
            user_id::text,
            state,
            doctor_decision,
            final_risk_level,
            reviewed_at,
            is_referred,
            updated_at
        """,
        odoo_case_id,
        _optional_str(payload, "odooCaseName"),
        _optional_str(payload, "externalClassificationId"),
        _optional_str(payload, "healthcareReportId"),
        user_id,
        _optional_str(payload, "externalHealthRecordId"),
        state,
        _optional_str(payload, "aiRiskLevel"),
        _optional_str(payload, "finalRiskLevel"),
        _optional_str(payload, "doctorDecision"),
        _optional_str(payload, "reviewNote"),
        _optional_str(payload, "assignedDoctorName"),
        _optional_str(payload, "reviewedByName"),
        _optional_date(payload, "reviewedAt"),
        bool(payload.get("isReferred")),
        _optional_str(payload, "referralDepartment"),
        _optional_str(payload, "referralReason"),
        _optional_str(payload, "referredByName"),
        _optional_date(payload, "referredAt"),
    )
    if state == "reviewed" or bool(payload.get("isReferred")):
        reviewer = _optional_str(payload, "reviewedByName") or _optional_str(payload, "assignedDoctorName") or "Bác sĩ"
        final_risk = _optional_str(payload, "finalRiskLevel")
        decision = _optional_str(payload, "doctorDecision")
        review_note = _optional_str(payload, "reviewNote")
        is_referred = bool(payload.get("isReferred"))
        referral_department = _optional_str(payload, "referralDepartment")
        referral_reason = _optional_str(payload, "referralReason")

        body_parts = [f"{reviewer} đã hoàn tất đánh giá hồ sơ của bạn."]
        if final_risk:
            body_parts.append(
                f"Mức nguy cơ sau đánh giá: {_RISK_LABELS.get(final_risk, final_risk)}."
            )
        if decision:
            body_parts.append(
                f"Quyết định: {_DECISION_LABELS.get(decision, decision)}."
            )
        if review_note:
            body_parts.append(f"Ghi chú: {review_note}")
        if is_referred:
            referral_text = "Bác sĩ đã chuyển tuyến/giới thiệu theo dõi thêm"
            if referral_department:
                referral_text += (
                    f" tại {_REFERRAL_DEPARTMENT_LABELS.get(referral_department, referral_department)}"
                )
            if referral_reason:
                referral_text += f" vì {referral_reason}"
            body_parts.append(referral_text + ".")

        notification_repo = NotificationRepository(db)
        await notification_repo.create(
            user_id,
            type="doctor_review",
            title="Bác sĩ đã đánh giá báo cáo",
            body=" ".join(body_parts),
            severity="success" if state == "reviewed" else "info",
            source="odoo_review",
            metadata={
                "reviewCaseId": str(row["id"]),
                "odooCaseId": odoo_case_id,
                "state": state,
                "doctorDecision": decision,
                "aiRiskLevel": _optional_str(payload, "aiRiskLevel"),
                "finalRiskLevel": final_risk,
                "reviewNote": review_note,
                "reviewedByName": reviewer,
                "reviewedAt": _json_value(row["reviewed_at"]),
                "isReferred": is_referred,
                "referralDepartment": referral_department,
                "referralReason": referral_reason,
                "healthcareReportId": _optional_str(payload, "healthcareReportId"),
            },
        )
    return _json_value(dict(row))
