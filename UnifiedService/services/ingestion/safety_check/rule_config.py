from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel


class BPValidation(BaseModel):
    systolic_max: int
    systolic_min: int
    diastolic_max: int
    diastolic_min: int
    min_pulse_pressure: int


class SafetyCheckRuleBook(BaseModel):
    version: str
    name: str
    description: str
    bp_validation: BPValidation


_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_RULES_CONFIG_PATH = _PROJECT_ROOT / "configs" / "rules_config.yaml"


def _resolve_active_rulebook_path() -> Path:
    with _RULES_CONFIG_PATH.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    active_version = cfg["rulebooks"]["safety_check"]["active"]
    relative_file = cfg["rulebooks"]["safety_check"]["versions"][active_version]["file"]
    return _PROJECT_ROOT / relative_file


DEFAULT_RULEBOOK_PATH = _resolve_active_rulebook_path()


def load_rulebook(path: Path | str | None = None) -> SafetyCheckRuleBook:
    target = Path(path) if path else DEFAULT_RULEBOOK_PATH
    with target.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not isinstance(raw, dict):
        raise ValueError(f"Rulebook YAML must produce a mapping, got {type(raw).__name__}")

    return SafetyCheckRuleBook.model_validate(raw)
