# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from datetime import datetime, timezone

from odoo import _, fields, models
from odoo.exceptions import UserError


class MedicalSupabaseConnector(models.AbstractModel):
    _name = "medical.supabase.connector"
    _description = "Medical App Backend Sync Connector"

    def test_connection(self):
        data = self.env["medical.app_backend.client"].fetch_sync_data()
        return {
            "patients_count": len(data.get("patients") or []),
            "health_records_count": len(data.get("health_records") or []),
            "classifications_count": len(data.get("classifications") or []),
            "checked_at": fields.Datetime.now(),
        }

    def _fetch_supabase_rows(self):
        data = self.env["medical.app_backend.client"].fetch_sync_data()
        return (
            data.get("patients") or [],
            data.get("health_records") or [],
            data.get("classifications") or [],
        )

    def _odoo_datetime(self, value):
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if value and value.tzinfo:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def _float_value(self, value):
        return float(value) if value is not None else False

    def _confidence_value(self, value):
        if value is None:
            return False
        if isinstance(value, (int, float)):
            return float(value)
        value = str(value).strip().lower()
        confidence_map = {
            "very_high": 0.95,
            "high": 0.85,
            "medium": 0.6,
            "moderate": 0.6,
            "low": 0.3,
            "very_low": 0.15,
        }
        if value in confidence_map:
            return confidence_map[value]
        try:
            return float(value)
        except ValueError:
            return False

    def _risk_level(self, value):
        if not value:
            return False
        value = str(value).strip().lower().replace("-", "_").replace(" ", "_")
        risk_map = {
            "none": "normal",
            "low": "normal",
            "normal": "normal",
            "medium": "need_attention",
            "moderate": "need_attention",
            "need_attention": "need_attention",
            "attention": "need_attention",
            "high": "urgent",
            "urgent": "urgent",
            "very_high": "critical",
            "severe": "critical",
            "critical": "critical",
        }
        return risk_map.get(value, "need_attention")

    def _metadata_text(self, metadata, key):
        if isinstance(metadata, dict):
            value = metadata.get(key)
            return str(value) if value not in (None, "") else False
        return False

    def _risk_profile_text(self, values):
        if not values:
            return False
        labels = {
            "familyHistoryOfHypertension": "Family history of hypertension",
            "overweight": "Overweight",
            "smoking": "Smoking",
            "diabetes": "Diabetes",
        }
        return "\n".join(
            f"• {labels.get(value, str(value).replace('_', ' ').strip().title())}"
            for value in values
        )

    def _upsert_patient(self, row):
        Partner = self.env["res.partner"].sudo()
        external_id = str(row["id"])
        patient = Partner.search([("external_patient_id", "=", external_id)], limit=1)
        metadata = row.get("metadata") or {}
        medical_id = self._metadata_text(metadata, "medical_id") or external_id
        if not patient and medical_id:
            patient = Partner.search([("medical_id", "=", medical_id)], limit=1)
        values = {
            "is_patient": True,
            "external_patient_id": external_id,
            "medical_id": medical_id,
            "national_id": self._metadata_text(metadata, "national_id"),
            "name": row.get("full_name") or row.get("email") or row.get("phone_number") or external_id,
            "phone": row.get("phone_number"),
            "email": row.get("email"),
            "gender": row.get("gender") or "unknown",
            "chronic_diseases": self._metadata_text(metadata, "chronic_diseases"),
            "allergies": self._metadata_text(metadata, "allergies"),
            "current_medications": self._metadata_text(metadata, "current_medications"),
            "family_history": self._metadata_text(metadata, "family_history"),
            "risk_factors": self._risk_profile_text(row.get("risk_factors")),
            "hmod_items": self._risk_profile_text(row.get("hmod_items")),
            "cardiovascular_diseases": self._risk_profile_text(
                row.get("cardiovascular_diseases")
            ),
            "lifestyle_notes": "\n".join(
                item
                for item in [
                    self._metadata_text(metadata, "lifestyle_notes"),
                    f"Age: {row.get('age')}" if row.get("age") is not None else "",
                    f"Height: {row.get('height')} cm" if row.get("height") is not None else "",
                    f"Weight: {row.get('weight')} kg" if row.get("weight") is not None else "",
                ]
                if item
            ),
        }
        if patient:
            patient.write(values)
        else:
            patient = Partner.create(values)
        return patient

    def _upsert_health_record(self, row, patients_by_external_id):
        HealthRecord = self.env["medical.health.record"].sudo()
        external_id = str(row["id"])
        health_record = HealthRecord.search(
            [("external_health_record_id", "=", external_id)], limit=1
        )
        patient = patients_by_external_id.get(str(row["patient_id"]))
        if not patient:
            raise UserError(
                _("Không tìm thấy bệnh nhân %(patient_id)s cho hồ sơ sức khỏe %(record_id)s.")
                % {"patient_id": row["patient_id"], "record_id": row["id"]}
            )
        values = {
            "external_health_record_id": external_id,
            "patient_id": patient.id,
            "measured_at": self._odoo_datetime(row.get("measured_at")),
            "heart_rate": row.get("heart_rate"),
            "systolic_bp": row.get("systolic_bp"),
            "diastolic_bp": row.get("diastolic_bp"),
            "temperature": self._float_value(row.get("temperature")),
            "spo2": self._float_value(row.get("spo2")),
            "glucose": self._float_value(row.get("glucose")),
            "bmi": self._float_value(row.get("bmi")),
            "raw_note": row.get("raw_note"),
            "ai_risk_level": self._risk_level(row.get("ai_risk_level")),
            "ai_confidence": self._confidence_value(row.get("ai_confidence")),
            "ai_label": row.get("ai_label"),
            "ai_summary": row.get("ai_summary"),
            "ai_reason": row.get("ai_reason"),
            "classified_at": self._odoo_datetime(row.get("classified_at")),
        }
        if health_record:
            health_record.write(values)
        else:
            health_record = HealthRecord.create(values)
        return health_record

    def _upsert_review_case(
        self, row, patients_by_external_id, health_records_by_external_id
    ):
        Case = self.env["medical.review.case"].sudo()
        external_id = str(row["id"])
        review_case = Case.search(
            [("external_classification_id", "=", external_id)], limit=1
        )
        patient = patients_by_external_id.get(str(row["patient_id"]))
        health_record = health_records_by_external_id.get(external_id)
        if not patient or not health_record:
            raise UserError(
                _("Thiếu bệnh nhân hoặc hồ sơ sức khỏe cho kết quả phân loại %(classification_id)s.")
                % {"classification_id": row["id"]}
            )
        values = {
            "external_classification_id": external_id,
            "patient_id": patient.id,
            "health_record_id": health_record.id,
            "ai_risk_level": self._risk_level(row.get("ai_risk_level")),
            "ai_confidence": self._confidence_value(row.get("ai_confidence")),
            "ai_label": row.get("ai_label"),
            "ai_summary": row.get("ai_summary"),
            "ai_reason": row.get("ai_reason"),
            "classified_at": self._odoo_datetime(row.get("classified_at") or row.get("measured_at")),
        }
        if review_case:
            review_case.write(values)
        else:
            values["name"] = _("Ca %(risk)s - %(patient)s") % {
                "risk": (values["ai_risk_level"] or "đánh giá").replace("_", " ").title(),
                "patient": patient.display_name,
            }
            review_case = Case.create(values)
        health_record.review_case_id = review_case.id
        return review_case

    def _sync_supabase_data(self):
        patients, health_records, classifications = self._fetch_supabase_rows()
        patients_by_external_id = {}
        health_records_by_external_id = {}

        for row in patients:
            patient = self._upsert_patient(row)
            patients_by_external_id[str(row["id"])] = patient

        for row in health_records:
            health_record = self._upsert_health_record(row, patients_by_external_id)
            health_records_by_external_id[str(row["id"])] = health_record

        for row in classifications:
            self._upsert_review_case(
                row, patients_by_external_id, health_records_by_external_id
            )

        return {
            "patients_synced": len(patients),
            "health_records_synced": len(health_records),
            "classifications_synced": len(classifications),
        }

    def sync_now(self, trigger_type="manual"):
        SyncLog = self.env["medical.sync.log"].sudo()
        log = SyncLog.create(
            {
                "trigger_type": trigger_type,
                "status": "in_progress",
                "started_at": fields.Datetime.now(),
            }
        )
        try:
            result = self._sync_supabase_data()
            log.write(
                {
                    "status": "success",
                    "finished_at": fields.Datetime.now(),
                    "patients_synced": result["patients_synced"],
                    "health_records_synced": result["health_records_synced"],
                    "cases_created": result["classifications_synced"],
                    "error_message": _("Đã đồng bộ dữ liệu từ App Backend thành công."),
                }
            )
        except Exception as error:
            log.write(
                {
                    "status": "failed",
                    "finished_at": fields.Datetime.now(),
                    "error_message": str(error),
                }
            )
            raise
        return log
