# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class MedicalReviewCase(models.Model):
    _name = "medical.review.case"
    _description = "Medical Review Case"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "priority_sequence, classified_at desc, id desc"

    name = fields.Char(default=lambda self: _("Ca đánh giá mới"), copy=False)
    external_classification_id = fields.Char(
        string="Supabase Classification ID",
        copy=False,
        index=True,
    )
    patient_id = fields.Many2one(
        "res.partner",
        domain=[("is_patient", "=", True)],
        required=True,
        index=True,
        tracking=True,
        ondelete="cascade",
    )
    health_record_id = fields.Many2one(
        "medical.health.record",
        required=True,
        index=True,
        tracking=True,
        ondelete="restrict",
    )
    patient_medical_id = fields.Char(
        related="patient_id.medical_id",
        string="Medical ID",
        store=True,
    )
    patient_phone = fields.Char(related="patient_id.phone", string="Phone")
    ai_risk_level = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("need_attention", "Cần lưu ý"),
            ("urgent", "Khẩn cấp"),
            ("critical", "Nguy kịch"),
        ],
        string="Mức nguy cơ",
        index=True,
        tracking=True,
    )
    ai_confidence = fields.Float(string="Độ tin cậy")
    ai_label = fields.Char(string="Phân loại")
    ai_summary = fields.Text(string="Tóm tắt lâm sàng")
    ai_reason = fields.Text(string="Cơ sở đánh giá")
    classified_at = fields.Datetime(index=True)
    measured_at = fields.Datetime(related="health_record_id.measured_at", store=True)
    heart_rate = fields.Integer(related="health_record_id.heart_rate", store=True)
    systolic_bp = fields.Integer(related="health_record_id.systolic_bp", store=True)
    diastolic_bp = fields.Integer(related="health_record_id.diastolic_bp", store=True)
    temperature = fields.Float(related="health_record_id.temperature", store=True)
    spo2 = fields.Float(related="health_record_id.spo2", string="SpO2", store=True)
    glucose = fields.Float(related="health_record_id.glucose", store=True)
    bmi = fields.Float(related="health_record_id.bmi", string="BMI", store=True)
    state = fields.Selection(
        [
            ("new", "Mới"),
            ("in_review", "Đang đánh giá"),
            ("reviewed", "Đã đánh giá"),
            ("cancelled", "Đã hủy"),
        ],
        default="new",
        required=True,
        index=True,
        tracking=True,
    )
    priority_sequence = fields.Integer(compute="_compute_priority_sequence", store=True)
    assigned_doctor_id = fields.Many2one(
        "res.users",
        string="Bác sĩ phụ trách",
        tracking=True,
    )
    assigned_at = fields.Datetime()
    doctor_decision = fields.Selection(
        [
            ("agree_with_ai", "Đồng ý với đánh giá"),
            ("change_risk", "Điều chỉnh mức nguy cơ"),
            ("false_alarm", "Cảnh báo không phù hợp"),
            ("need_immediate_exam", "Cần khám ngay"),
        ],
        tracking=True,
    )
    final_risk_level = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("need_attention", "Cần lưu ý"),
            ("urgent", "Khẩn cấp"),
            ("critical", "Nguy kịch"),
        ],
        tracking=True,
    )
    review_note = fields.Text()
    reviewed_by = fields.Many2one("res.users", readonly=True)
    reviewed_at = fields.Datetime(readonly=True)
    is_referred = fields.Boolean(string="Đã chuyển tuyến", tracking=True)
    referral_department = fields.Selection(
        [
            ("emergency", "Emergency"),
            ("cardiology", "Cardiology"),
            ("respiratory", "Respiratory"),
            ("endocrinology", "Endocrinology"),
            ("general_checkup", "General Checkup"),
            ("home_monitoring", "Home Monitoring"),
        ],
        tracking=True,
    )
    referral_reason = fields.Text()
    referred_by = fields.Many2one("res.users", readonly=True)
    referred_at = fields.Datetime(readonly=True)

    _sql_constraints = [
        (
            "external_classification_id_unique",
            "unique(external_classification_id)",
            "The Supabase classification ID must be unique.",
        ),
        (
            "health_record_id_unique",
            "unique(health_record_id)",
            "A health record can only create one review case.",
        ),
    ]

    @api.depends("ai_risk_level")
    def _compute_priority_sequence(self):
        priority_map = {
            "critical": 1,
            "urgent": 2,
            "need_attention": 3,
            "normal": 4,
        }
        for case in self:
            case.priority_sequence = priority_map.get(case.ai_risk_level, 99)

    def _sync_to_app_backend(self):
        self.env["medical.app_backend.client"].sync_review_cases(self)

    def action_open_patient_detail(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.patient_id.display_name,
            "res_model": "res.partner",
            "res_id": self.patient_id.id,
            "view_mode": "form",
            "view_id": self.env.ref("base.view_partner_form").id,
            "target": "current",
            "context": {
                **self.env.context,
                "medical_review_case_id": self.id,
            },
        }

    @api.constrains("doctor_decision", "final_risk_level")
    def _check_final_risk_level(self):
        for case in self:
            if case.doctor_decision == "change_risk" and not case.final_risk_level:
                raise ValidationError(_("Vui lòng chọn mức nguy cơ cuối cùng khi điều chỉnh mức nguy cơ."))

    @api.constrains("is_referred", "referral_department")
    def _check_referral_department(self):
        for case in self:
            if case.is_referred and not case.referral_department:
                raise ValidationError(_("Vui lòng chọn khoa chuyển đến cho ca chuyển tuyến."))

    def action_assign_to_me(self):
        for case in self:
            if case.state != "new":
                raise ValidationError(_("Chỉ có thể tiếp nhận ca đang ở trạng thái Mới."))
            case.write(
                {
                    "assigned_doctor_id": self.env.user.id,
                    "assigned_at": fields.Datetime.now(),
                    "state": "in_review",
                }
            )
            case._sync_to_app_backend()
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Ca đánh giá"),
            "res_model": "medical.review.case",
            "res_id": self.id,
            "view_mode": "form",
            "view_id": self.env.ref(
                "medical_triage.view_medical_review_case_form"
            ).id,
            "target": "current",
        }

    def _check_can_complete_review(self):
        for case in self:
            if case.state != "in_review":
                raise ValidationError(
                    _("Vui lòng tiếp nhận ca trước khi hoàn tất đánh giá.")
                )

    def action_mark_reviewed(self):
        self._check_can_complete_review()
        for case in self:
            if not case.doctor_decision:
                raise ValidationError(_("Vui lòng chọn kết luận của bác sĩ trước."))
            if case.doctor_decision == "change_risk" and not case.final_risk_level:
                raise ValidationError(_("Vui lòng chọn mức nguy cơ cuối cùng trước."))
            case.write(
                {
                    "final_risk_level": case.final_risk_level or case.ai_risk_level,
                    "reviewed_by": self.env.user.id,
                    "reviewed_at": fields.Datetime.now(),
                    "state": "reviewed",
                }
            )
            case._sync_to_app_backend()

    def action_refer(self):
        for case in self:
            if case.state != "reviewed":
                raise ValidationError(_("Vui lòng hoàn tất đánh giá trước khi chuyển tuyến."))
            if case.is_referred:
                raise ValidationError(_("Ca này đã được chuyển tuyến."))
            if not case.referral_department:
                raise ValidationError(_("Vui lòng chọn khoa chuyển đến trước."))
            case.write(
                {
                    "is_referred": True,
                    "referred_by": self.env.user.id,
                    "referred_at": fields.Datetime.now(),
                }
            )
            case._sync_to_app_backend()
