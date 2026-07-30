# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

{
    "name": "Đánh giá y khoa",
    "summary": "Bảng điều hành phân loại bệnh nhân và hỗ trợ bác sĩ đánh giá",
    "version": "18.0.1.0.0",
    "category": "Healthcare",
    "author": "Duy",
    "license": "LGPL-3",
    "depends": ["base", "contacts", "mail"],
    "data": [
        "security/medical_security.xml",
        "security/ir.model.access.csv",
        "views/medical_review_case_views.xml",
        "views/medical_health_record_views.xml",
        "views/res_partner_views.xml",
        "views/res_config_settings_views.xml",
        "views/medical_dashboard_views.xml",
        "views/medical_menu.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "medical_triage/static/src/scss/medical_navbar.scss",
            "medical_triage/static/src/js/medical_navbar_active.js",
        ],
    },
    "application": True,
    "installable": True,
}
