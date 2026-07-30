# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import fields, models
from odoo.exceptions import UserError


class MedicalDashboard(models.Model):
    _name = "medical.dashboard"
    _description = "Bảng điều hành đánh giá y khoa"

    name = fields.Char(default="Bảng điều hành đánh giá y khoa", required=True)
    critical_count = fields.Integer(compute="_compute_dashboard_data")
    urgent_count = fields.Integer(compute="_compute_dashboard_data")
    need_attention_count = fields.Integer(compute="_compute_dashboard_data")
    unassigned_count = fields.Integer(compute="_compute_dashboard_data")
    reviewed_today_count = fields.Integer(compute="_compute_dashboard_data")
    top_case_ids = fields.Many2many(
        "medical.review.case",
        compute="_compute_dashboard_data",
        string="Ca cần ưu tiên",
    )
    last_sync_log_id = fields.Many2one(
        "medical.sync.log",
        compute="_compute_dashboard_data",
    )
    last_sync_time = fields.Datetime(
        compute="_compute_dashboard_data",
        string="Lần đồng bộ gần nhất",
    )
    sync_status = fields.Selection(
        [
            ("in_progress", "Đang xử lý"),
            ("success", "Thành công"),
            ("failed", "Thất bại"),
        ],
        compute="_compute_dashboard_data",
        string="Trạng thái đồng bộ",
    )

    def _compute_dashboard_data(self):
        Case = self.env["medical.review.case"]
        SyncLog = self.env["medical.sync.log"]
        today_start = fields.Datetime.to_string(
            fields.Datetime.context_timestamp(
                self, fields.Datetime.now()
            ).replace(hour=0, minute=0, second=0, microsecond=0)
        )
        for dashboard in self:
            dashboard.critical_count = Case.search_count(
                [("ai_risk_level", "=", "critical"), ("state", "in", ("new", "in_review"))]
            )
            dashboard.urgent_count = Case.search_count(
                [("ai_risk_level", "=", "urgent"), ("state", "in", ("new", "in_review"))]
            )
            dashboard.need_attention_count = Case.search_count(
                [
                    ("ai_risk_level", "=", "need_attention"),
                    ("state", "in", ("new", "in_review")),
                ]
            )
            dashboard.unassigned_count = Case.search_count(
                [("assigned_doctor_id", "=", False), ("state", "in", ("new", "in_review"))]
            )
            dashboard.reviewed_today_count = Case.search_count(
                [("state", "=", "reviewed"), ("reviewed_at", ">=", today_start)]
            )
            dashboard.top_case_ids = Case.search(
                [
                    ("ai_risk_level", "in", ("critical", "urgent", "need_attention")),
                    ("state", "in", ("new", "in_review")),
                ],
                limit=10,
            )
            dashboard.last_sync_log_id = SyncLog.search([], limit=1)
            dashboard.last_sync_time = dashboard.last_sync_log_id.finished_at
            dashboard.sync_status = dashboard.last_sync_log_id.status

    def _action_open_cases(self, name, domain, context=None):
        return {
            "type": "ir.actions.act_window",
            "name": name,
            "res_model": "medical.review.case",
            "view_mode": "list,form",
            "domain": domain,
            "context": context or {},
        }

    def action_open_critical_cases(self):
        return self._action_open_cases(
            "Critical Cases",
            [("ai_risk_level", "=", "critical")],
            {"search_default_critical": 1},
        )

    def action_open_urgent_cases(self):
        return self._action_open_cases(
            "Urgent Cases",
            [("ai_risk_level", "=", "urgent")],
            {"search_default_urgent": 1},
        )

    def action_open_need_attention_cases(self):
        return self._action_open_cases(
            "Need Attention Cases",
            [("ai_risk_level", "=", "need_attention")],
            {"search_default_need_attention": 1},
        )

    def action_open_unassigned_cases(self):
        return self._action_open_cases(
            "Unassigned Cases",
            [("assigned_doctor_id", "=", False), ("state", "in", ("new", "in_review"))],
            {"search_default_unassigned": 1},
        )

    def action_open_reviewed_today_cases(self):
        today_start = fields.Datetime.to_string(
            fields.Datetime.context_timestamp(
                self, fields.Datetime.now()
            ).replace(hour=0, minute=0, second=0, microsecond=0)
        )
        return self._action_open_cases(
            "Reviewed Today",
            [("state", "=", "reviewed"), ("reviewed_at", ">=", today_start)],
            {"search_default_reviewed": 1},
        )

    def action_sync_now(self):
        try:
            log = self.env["medical.supabase.connector"].sync_now(trigger_type="manual")
        except Exception as error:
            raise UserError(str(error)) from error
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Đồng bộ thành công",
                "message": log.error_message or "Đã hoàn tất đồng bộ dữ liệu.",
                "type": "success",
                "sticky": False,
            },
        }
