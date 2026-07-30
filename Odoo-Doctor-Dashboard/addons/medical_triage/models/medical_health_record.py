# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import api, fields, models


class MedicalHealthRecord(models.Model):
    _name = "medical.health.record"
    _description = "Medical Health Record"
    _order = "measured_at desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    external_health_record_id = fields.Char(
        string="Supabase Health Record ID",
        copy=False,
        index=True,
        required=True,
    )
    patient_id = fields.Many2one(
        "res.partner",
        domain=[("is_patient", "=", True)],
        required=True,
        index=True,
        ondelete="cascade",
    )
    measured_at = fields.Datetime(required=True, index=True)
    heart_rate = fields.Integer(string="Nhịp tim")
    systolic_bp = fields.Integer(string="Huyết áp tâm thu")
    diastolic_bp = fields.Integer(string="Huyết áp tâm trương")
    temperature = fields.Float()
    spo2 = fields.Float(string="SpO2")
    glucose = fields.Float()
    bmi = fields.Float(string="BMI")
    raw_note = fields.Text()
    ai_risk_level = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("need_attention", "Cần lưu ý"),
            ("urgent", "Khẩn cấp"),
            ("critical", "Nguy kịch"),
        ],
        string="Mức nguy cơ",
        index=True,
    )
    ai_confidence = fields.Float(string="Độ tin cậy")
    ai_label = fields.Char(string="Phân loại")
    ai_summary = fields.Text(string="Tóm tắt lâm sàng")
    ai_reason = fields.Text(string="Cơ sở đánh giá")
    classified_at = fields.Datetime()
    review_case_id = fields.Many2one(
        "medical.review.case",
        string="Ca đánh giá",
        copy=False,
        ondelete="set null",
    )

    _sql_constraints = [
        (
            "external_health_record_id_unique",
            "unique(external_health_record_id)",
            "The Supabase health record ID must be unique.",
        ),
    ]

    @api.depends("patient_id", "measured_at")
    def _compute_name(self):
        for record in self:
            patient = record.patient_id.display_name or "Unknown Patient"
            measured_at = record.measured_at or "No measurement date"
            record.name = f"{patient} - {measured_at}"
