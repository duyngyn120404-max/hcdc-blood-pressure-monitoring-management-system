Gồm 4 layer:
Layer 1: rules_config.yaml --> index version: là nơi duy nhất cần sửa khi switch version. Đọc tại entry point để  resolve path tới file YAML thực tế

configs/rules_config.yaml
├── rulebooks.stage1.active = "1.0.0"
│     └── versions.1.0.0.file = "data/rules/bp_interpretation_1.0.0.yaml"
├── rulebooks.stage2.active = "1.0.0"
│     └── versions.1.0.0.file = "data/rules/stage2_risk_1.0.0.yaml"
└── rulebooks.safety_check.active = "1.0.0"
      └── versions.1.0.0.file = "data/rules/safety_check_1.0.0.yaml"

Code resolve path (giống nhau ở cả 3 compenent: stage 1/2, safety check)
# services/.../rules/rule_config.py
_PROJECT_ROOT = Path(__file__).resolve().parents[N]
_RULES_CONFIG_PATH = _PROJECT_ROOT / "configs" / "rules_config.yaml"

def _resolve_active_rulebook_path() -> Path:
    cfg = yaml.safe_load(open(_RULES_CONFIG_PATH))
    active_version = cfg["rulebooks"]["stage2"]["active"]        # "1.0.0"
    relative_file  = cfg["rulebooks"]["stage2"]["versions"][active_version]["file"]
    return _PROJECT_ROOT / relative_file                         # Path tuyệt đối

Layer 2: YAML file - nội dung rules
File YAML chứa toàn bộ logic dưới dạng data. Mỗi version là 1 file độc lập
# data/rules/stage2_risk_1.0.0.yaml
version: "1.0.0"
fields:
  regular_risk_factors: [ageOver65, male, smoking, ...]
  cardiovascular_disease_fields: [coronaryArteryDisease, heartFailure, ...]

risk_rules:
  rule3_cvd:
    condition: "cardiovascular_disease_count >= 1"   # ← string, chưa execute
    outcomes:
      prehypertension_120_129_70_79: "medium"
      default: "high"
  rule2_complex:
    condition: "non_special_rf_count >= 3 OR has_diabetes OR has_hmod"
    outcomes:
      stage1: "high"
      stage2: "high"
      default: "medium"

Layer 3: rule_config - load YAML --> pydantic model
