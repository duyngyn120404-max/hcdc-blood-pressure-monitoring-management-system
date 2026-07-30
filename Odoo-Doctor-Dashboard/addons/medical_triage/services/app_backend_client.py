# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import json
from urllib import error, request

from odoo import _, fields, models
from odoo.exceptions import ValidationError


class MedicalAppBackendClient(models.AbstractModel):
    _name = "medical.app_backend.client"
    _description = "Medical App Backend Client"

    def _get_sync_config(self):
        params = self.env["ir.config_parameter"].sudo()
        base_url = params.get_param("medical_triage.app_backend_base_url")
        api_key = params.get_param("medical_triage.app_backend_api_key")
        review_case_path = (
            params.get_param(
                "medical_triage.app_backend_review_case_path",
                "/odoo/review-cases",
            )
            or "/odoo/review-cases"
        )
        sync_data_path = (
            params.get_param(
                "medical_triage.app_backend_sync_data_path",
                "/odoo/sync-data",
            )
            or "/odoo/sync-data"
        )
        if not base_url or not api_key:
            raise ValidationError(
                _("Vui lòng cấu hình URL App Backend và khóa API nội bộ trước khi đồng bộ ca đánh giá.")
            )
        return base_url.rstrip("/"), api_key, review_case_path, sync_data_path

    def _endpoint(self, base_url, path):
        return f"{base_url}/{path.lstrip('/')}"

    def _request_json(self, method, path, payload=None):
        base_url, api_key, _review_case_path, _sync_data_path = self._get_sync_config()
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = request.Request(
            self._endpoint(base_url, path),
            data=data,
            headers={
                "Content-Type": "application/json",
                "X-Internal-Api-Key": api_key,
            },
            method=method,
        )
        try:
            with request.urlopen(req, timeout=30) as response:
                body = response.read().decode("utf-8")
                if response.status < 200 or response.status >= 300:
                    raise ValidationError(_("Yêu cầu gửi đến App Backend không thành công."))
                return json.loads(body) if body else {}
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise ValidationError(
                _("Yêu cầu gửi đến App Backend thất bại với mã %(status)s: %(body)s")
                % {"status": exc.code, "body": body[:500]}
            ) from exc
        except error.URLError as exc:
            raise ValidationError(
                _("Không thể kết nối đến App Backend: %(error)s")
                % {"error": exc.reason}
            ) from exc

    def _iso_datetime(self, value):
        if not value:
            return None
        return fields.Datetime.to_string(value).replace(" ", "T") + "Z"

    def _healthcare_report_id(self, case):
        external_id = case.external_classification_id or ""
        if external_id.startswith("report:"):
            return external_id.replace("report:", "", 1)
        return None

    def _json_value(self, value):
        return value or None

    def _review_case_payload(self, case):
        case.ensure_one()
        return {
            "odooCaseId": case.id,
            "odooCaseName": self._json_value(case.name),
            "externalClassificationId": self._json_value(case.external_classification_id),
            "healthcareReportId": self._healthcare_report_id(case),
            "userId": case.patient_id.external_patient_id,
            "externalHealthRecordId": self._json_value(case.health_record_id.external_health_record_id),
            "state": case.state,
            "aiRiskLevel": self._json_value(case.ai_risk_level),
            "finalRiskLevel": self._json_value(case.final_risk_level),
            "doctorDecision": self._json_value(case.doctor_decision),
            "reviewNote": self._json_value(case.review_note),
            "assignedDoctorName": case.assigned_doctor_id.display_name or None,
            "reviewedByName": case.reviewed_by.display_name or None,
            "reviewedAt": self._iso_datetime(case.reviewed_at),
            "isReferred": bool(case.is_referred),
            "referralDepartment": self._json_value(case.referral_department),
            "referralReason": self._json_value(case.referral_reason),
            "referredByName": case.referred_by.display_name or None,
            "referredAt": self._iso_datetime(case.referred_at),
        }

    def sync_review_cases(self, cases):
        _base_url, _api_key, review_case_path, _sync_data_path = self._get_sync_config()
        for case in cases:
            if not case.patient_id.external_patient_id:
                raise ValidationError(_("Bệnh nhân chưa có mã người dùng bên ngoài."))
            self._request_json("POST", review_case_path, self._review_case_payload(case))

    def fetch_sync_data(self):
        _base_url, _api_key, _review_case_path, sync_data_path = self._get_sync_config()
        response = self._request_json("GET", sync_data_path)
        if isinstance(response, dict) and response.get("success") is True:
            return response.get("data") or {}
        return response
