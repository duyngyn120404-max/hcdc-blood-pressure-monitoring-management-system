from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel


class RiskRuleOutcomes(BaseModel):
    prehypertension_120_129_70_79: str | None = None
    prehypertension_130_139_80_89: str | None = None
    stage1: str | None = None
    stage2: str | None = None
    default: str


class RiskRule(BaseModel):
    condition: str
    outcomes: RiskRuleOutcomes


class DefaultRule(BaseModel):
    outcomes: RiskRuleOutcomes


class RiskRules(BaseModel):
    rule3_cvd: RiskRule
    rule2_complex: RiskRule
    rule1_mild: RiskRule
    default: DefaultRule


class Stage2RuleBook(BaseModel):
    version: str
    name: str
    description: str
    fields: dict[str, list[str]]
    bp_stage_aliases: dict[str, list[str]]
    risk_rules: RiskRules


_PROJECT_ROOT = Path(__file__).resolve().parents[4]
_RULES_CONFIG_PATH = _PROJECT_ROOT / "configs" / "rules_config.yaml"


def _resolve_active_rulebook_path() -> Path:
    with _RULES_CONFIG_PATH.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    active_version = cfg["rulebooks"]["stage2"]["active"]
    relative_file = cfg["rulebooks"]["stage2"]["versions"][active_version]["file"]
    return _PROJECT_ROOT / relative_file


DEFAULT_RULEBOOK_PATH = _resolve_active_rulebook_path()


def load_rulebook(path: Path | str | None = None) -> Stage2RuleBook:
    target = Path(path) if path else DEFAULT_RULEBOOK_PATH
    with target.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not isinstance(raw, dict):
        raise ValueError(f"Rulebook YAML must produce a mapping, got {type(raw).__name__}")

    return Stage2RuleBook.model_validate(raw)
