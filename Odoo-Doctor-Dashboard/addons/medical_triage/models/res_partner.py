# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_patient = fields.Boolean(string="Là bệnh nhân", index=True)
    external_patient_id = fields.Char(string="Supabase Patient ID", copy=False, index=True)
    medical_id = fields.Char(string="Medical ID", copy=False, index=True)
    national_id = fields.Char(string="Số định danh", copy=False)
    date_of_birth = fields.Date()
    gender = fields.Selection(
        [
            ("male", "Nam"),
            ("female", "Nữ"),
            ("other", "Khác"),
            ("unknown", "Chưa xác định"),
        ],
        default="unknown",
    )
    emergency_contact_name = fields.Char()
    emergency_contact_phone = fields.Char()
    chronic_diseases = fields.Text()
    allergies = fields.Text()
    current_medications = fields.Text()
    family_history = fields.Text()
    lifestyle_notes = fields.Text()
    risk_factors = fields.Text(string="Yếu tố nguy cơ")
    hmod_items = fields.Text(string="Tổn thương cơ quan đích")
    cardiovascular_diseases = fields.Text(string="Bệnh tim mạch")
    health_record_ids = fields.One2many(
        "medical.health.record",
        "patient_id",
        string="Hồ sơ sức khỏe",
    )
    review_case_ids = fields.One2many(
        "medical.review.case",
        "patient_id",
        string="Ca đánh giá",
    )
    latest_health_record_id = fields.Many2one(
        "medical.health.record",
        compute="_compute_latest_medical_data",
        store=True,
    )
    latest_review_case_id = fields.Many2one(
        "medical.review.case",
        compute="_compute_latest_medical_data",
        store=True,
    )
    latest_risk_level = fields.Selection(
        [
            ("normal", "Normal"),
            ("need_attention", "Need Attention"),
            ("urgent", "Urgent"),
            ("critical", "Critical"),
        ],
        compute="_compute_latest_medical_data",
        store=True,
    )
    health_record_count = fields.Integer(compute="_compute_medical_counts")
    review_case_count = fields.Integer(compute="_compute_medical_counts")

    _sql_constraints = [
        (
            "external_patient_id_unique",
            "unique(external_patient_id)",
            "The Supabase patient ID must be unique.",
        ),
        ("medical_id_unique", "unique(medical_id)", "The medical ID must be unique."),
    ]

    @api.depends(
        "health_record_ids.measured_at",
        "health_record_ids.ai_risk_level",
        "review_case_ids.classified_at",
        "review_case_ids.ai_risk_level",
    )
    def _compute_latest_medical_data(self):
        for partner in self:
            latest_health_record = partner.health_record_ids.sorted(
                key=lambda record: record.measured_at or fields.Datetime.to_datetime(0),
                reverse=True,
            )[:1]
            latest_review_case = partner.review_case_ids.sorted(
                key=lambda record: record.classified_at or fields.Datetime.to_datetime(0),
                reverse=True,
            )[:1]
            partner.latest_health_record_id = latest_health_record
            partner.latest_review_case_id = latest_review_case
            partner.latest_risk_level = (
                latest_review_case.ai_risk_level
                or latest_health_record.ai_risk_level
                or False
            )

    def _compute_medical_counts(self):
        for partner in self:
            partner.health_record_count = len(partner.health_record_ids)
            partner.review_case_count = len(partner.review_case_ids)

    def action_back_to_review_case(self):
        self.ensure_one()
        review_case_id = self.env.context.get("medical_review_case_id")
        review_case = self.env["medical.review.case"].browse(review_case_id).exists()
        if review_case:
            return {
                "type": "ir.actions.act_window",
                "name": review_case.display_name,
                "res_model": "medical.review.case",
                "res_id": review_case.id,
                "view_mode": "form",
                "view_id": self.env.ref(
                    "medical_triage.view_medical_review_case_form"
                ).id,
                "target": "current",
            }
        return self.env.ref("medical_triage.action_medical_dashboard").read()[0]
