# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    medical_app_backend_base_url = fields.Char(
        string="App Backend Base URL",
        config_parameter="medical_triage.app_backend_base_url",
    )
    medical_app_backend_api_key = fields.Char(
        string="App Backend Internal API Key",
        config_parameter="medical_triage.app_backend_api_key",
    )
    medical_app_backend_review_case_path = fields.Char(
        string="Review Case Sync Path",
        default="/odoo/review-cases",
        config_parameter="medical_triage.app_backend_review_case_path",
    )
    medical_app_backend_sync_data_path = fields.Char(
        string="Dashboard Sync Data Path",
        default="/odoo/sync-data",
        config_parameter="medical_triage.app_backend_sync_data_path",
    )
