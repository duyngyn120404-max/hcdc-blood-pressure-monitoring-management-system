# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import api, fields, models


class MedicalSyncLog(models.Model):
    _name = "medical.sync.log"
    _description = "Medical Sync Log"
    _order = "started_at desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    started_at = fields.Datetime(required=True, default=fields.Datetime.now)
    finished_at = fields.Datetime()
    status = fields.Selection(
        [
            ("in_progress", "Đang xử lý"),
            ("success", "Thành công"),
            ("failed", "Thất bại"),
        ],
        default="in_progress",
        required=True,
        index=True,
    )
    trigger_type = fields.Selection(
        [
            ("manual", "Thủ công"),
            ("scheduled", "Theo lịch"),
        ],
        required=True,
        default="manual",
        index=True,
    )
    patients_synced = fields.Integer()
    health_records_synced = fields.Integer()
    cases_created = fields.Integer()
    cases_updated = fields.Integer()
    error_message = fields.Text()

    @api.depends("trigger_type", "started_at")
    def _compute_name(self):
        for log in self:
            started_at = log.started_at or fields.Datetime.now()
            log.name = f"{log.trigger_type or 'sync'} sync - {started_at}"
