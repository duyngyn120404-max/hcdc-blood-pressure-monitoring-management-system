from __future__ import annotations

from typing import Any

_RISK_FACTOR_LABELS: dict[str, str] = {
    "ageOver65": "tuổi trên 65",
    "male": "giới tính nam",
    "heartRateOver80": "nhịp tim > 80",
    "overweight": "thừa cân/béo phì",
    "highLDLOrTriglyceride": "mỡ máu cao (LDL/triglyceride)",
    "familyHistoryOfHypertension": "tiền sử gia đình tăng huyết áp",
    "earlyMenopause": "mãn kinh sớm",
    "smoking": "hút thuốc lá",
    "environmentalSocioeconomicFactors": "yếu tố kinh tế xã hội",
    "menopause": "mãn kinh",
    "sedentaryLifestyle": "ít vận động",
    "diabetes": "tiểu đường",
    "familialHypercholesterolemia": "tăng cholesterol gia đình",
}

_HMOD_LABELS: dict[str, str] = {
    "leftVentricularHypertrophy": "phì đại thất trái",
    "brainDamage": "tổn thương não",
    "heartDamage": "tổn thương tim",
    "kidneyDamage": "tổn thương thận",
    "vascularDamage": "tổn thương mạch máu",
    "ckdStage3": "bệnh thận mạn giai đoạn 3",
    "pulsePressureOver60": "áp lực mạch > 60 mmHg",
}

_CVD_LABELS: dict[str, str] = {
    "coronaryArteryDisease": "bệnh động mạch vành",
    "heartFailure": "suy tim",
    "stroke": "đột quỵ",
    "peripheralVascularDisease": "bệnh mạch máu ngoại vi",
    "atrialFibrillation": "rung nhĩ",
    "ckdStage4": "bệnh thận mạn giai đoạn 4",
    "ckdStage5": "bệnh thận mạn giai đoạn 5",
}

_BP_STAGE_LABELS: dict[str, str] = {
    "prehypertension_120_129_70_79": "tiền tăng huyết áp (120–129/70–79 mmHg)",
    "prehypertension_130_139_80_89": "tiền tăng huyết áp (130–139/80–89 mmHg)",
    "stage1": "tăng huyết áp độ 1",
    "stage2": "tăng huyết áp độ 2",
    "unknown": "giai đoạn chưa xác định",
}

_RISK_LEVEL_LABELS: dict[str, str] = {
    "low": "thấp",
    "medium": "trung bình",
    "high": "cao",
    "very_high": "rất cao",
}

_NON_SPECIAL_RF_FIELDS = [
    "ageOver65", "male", "heartRateOver80", "overweight", "highLDLOrTriglyceride",
    "familyHistoryOfHypertension", "earlyMenopause", "smoking",
    "environmentalSocioeconomicFactors", "menopause", "sedentaryLifestyle",
]


def _normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "y"}
    try:
        return bool(int(value))
    except (TypeError, ValueError):
        return False


def _normalize_bp_stage(bp_stage: str | None) -> str:
    if not bp_stage:
        return "unknown"
    normalized = bp_stage.strip().lower()
    if normalized in {"stage1", "stage_1", "tha do i", "tha do 1", "stage i", "i", "1"}:
        return "stage1"
    if normalized in {"stage2", "stage_2", "tha do ii", "tha do 2", "stage ii", "ii", "2"}:
        return "stage2"
    if normalized in {"prehypertension_120_129_70_79", "120-129/70-79", "120-129_70-79", "120_129_70_79"}:
        return "prehypertension_120_129_70_79"
    if normalized in {
        "prehypertension_130_139_80_89", "prehypertension", "130-139/80-89",
        "130-139_80-89", "130_139_80_89", "tien_tha", "tien-tha", "pre-tha",
    }:
        return "prehypertension_130_139_80_89"
    return "unknown"


def _true_keys(d: dict[str, Any], labels: dict[str, str]) -> list[str]:
    return [labels.get(k, k) for k, v in d.items() if _normalize_bool(v)]


def _fmt_bp(sys: Any, dia: Any, source: str | None) -> str:
    parts = []
    if sys is not None and dia is not None:
        def fmt(value: Any) -> str:
            number = float(value)
            return f"{number:.1f}".rstrip("0").rstrip(".")

        parts.append(f"{fmt(sys)}/{fmt(dia)} mmHg")
    if source:
        source_label = {"clinic": "phòng khám", "home": "tại nhà", "abpm_24h": "ABPM 24h"}.get(source, source)
        parts.append(f"đo {source_label}")
    return " ".join(parts) if parts else ""


def build_explanation(
    processed_data: dict[str, Any],
    risk_level: str,
    stage1_sys: float | None = None,
    stage1_dia: float | None = None,
    stage1_source: str | None = None,
) -> str:
    """Build detailed explanation in Vietnamese, referencing user's actual values."""
    risk_factors = processed_data.get("riskFactors", {}) or {}
    special = processed_data.get("special", {}) or {}
    hmod = processed_data.get("hmod", {}) or {}
    cardiovascular_disease = processed_data.get("cardiovascularDisease", {}) or {}
    bp_stage = _normalize_bp_stage(processed_data.get("bp_stage"))

    bp_label = _BP_STAGE_LABELS.get(bp_stage, bp_stage)
    risk_label = _RISK_LEVEL_LABELS.get(risk_level, risk_level)

    bp_str = _fmt_bp(stage1_sys, stage1_dia, stage1_source)
    bp_intro = f"Huyết áp {bp_str} — {bp_label}. " if bp_str else f"{bp_label.capitalize()}. "

    non_special_rf = [f for f in _NON_SPECIAL_RF_FIELDS if _normalize_bool(risk_factors.get(f))]
    has_diabetes = _normalize_bool(risk_factors.get("diabetes")) or _normalize_bool(special.get("diabetes"))
    has_fh = _normalize_bool(risk_factors.get("familialHypercholesterolemia")) or _normalize_bool(special.get("familialHypercholesterolemia"))
    has_ckd_stage3 = _normalize_bool(hmod.get("ckdStage3"))
    hmod_present = _true_keys(hmod, _HMOD_LABELS)
    cvd_present = _true_keys(cardiovascular_disease, _CVD_LABELS)

    # Rule 3
    if cvd_present:
        return (
            f"{bp_intro}"
            f"Có bệnh tim mạch đã xác định: {', '.join(cvd_present)}. "
            f"Đây là yếu tố nguy cơ cao nhất — nguy cơ tim mạch tổng thể: {risk_label}."
        )

    # Rule 2
    if len(non_special_rf) >= 3 or has_diabetes or has_fh or has_ckd_stage3 or hmod_present:
        reasons: list[str] = []
        if len(non_special_rf) >= 3:
            rf_labels = [_RISK_FACTOR_LABELS.get(f, f) for f in non_special_rf]
            reasons.append(f"{len(non_special_rf)} yếu tố nguy cơ ({', '.join(rf_labels)})")
        elif non_special_rf:
            rf_labels = [_RISK_FACTOR_LABELS.get(f, f) for f in non_special_rf]
            reasons.append(", ".join(rf_labels))
        if has_diabetes:
            reasons.append(_RISK_FACTOR_LABELS["diabetes"])
        if has_fh:
            reasons.append(_RISK_FACTOR_LABELS["familialHypercholesterolemia"])
        if has_ckd_stage3:
            reasons.append(_HMOD_LABELS["ckdStage3"])
        if hmod_present:
            reasons.append(f"tổn thương cơ quan đích ({', '.join(hmod_present)})")
        return (
            f"{bp_intro}"
            f"Phát hiện: {'; '.join(reasons)}. "
            f"Nguy cơ tim mạch tổng thể: {risk_label}."
        )

    # Rule 1
    if non_special_rf:
        rf_labels = [_RISK_FACTOR_LABELS.get(f, f) for f in non_special_rf]
        return (
            f"{bp_intro}"
            f"Có {len(non_special_rf)} yếu tố nguy cơ: {', '.join(rf_labels)}. "
            f"Nguy cơ tim mạch tổng thể: {risk_label}."
        )

    # Default
    return (
        f"{bp_intro}"
        f"Không phát hiện yếu tố nguy cơ bổ sung. "
        f"Nguy cơ tim mạch tổng thể: {risk_label}."
    )
