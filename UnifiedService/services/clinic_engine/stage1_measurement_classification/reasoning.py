"""Rule-based clinical reasoning generator for Stage 1 BP classification output."""
from __future__ import annotations

from .schema import Stage1Result

_FLAG_EXPLANATION: dict[str, str] = {
    "borderline": "Giá trị gần ngưỡng phân loại (±5 mmHg)",
    "quality_low": "Chất lượng dữ liệu thấp",
    "missing_clinic": "Thiếu dữ liệu đo tại phòng khám",
    "missing_out_of_office": "Thiếu dữ liệu đo ngoài phòng khám (home/ABPM)",
    "unknown_source": "Giá trị đo không khớp với bất kỳ ngưỡng phân loại nào — có thể dữ liệu bất thường",
    "not_hypertension": "Không phải tăng huyết áp, không cần xác định mức độ",
}

_SOURCE_LABEL: dict[str, str] = {
    "clinic": "phòng khám (OBPM)",
    "home": "tại nhà (HBPM)",
    "abpm_24h": "ABPM 24h",
}

_CATEGORY_LABEL: dict[str, str] = {
    "normal": "bình thường",
    "elevated": "tiền tăng huyết áp",
    "hypertension": "tăng huyết áp",
    "unknown": "không xác định",
}

_STAGE_LABEL: dict[str, str] = {
    "stage1": "độ 1",
    "stage2": "độ 2",
    "none": "không có",
    "unknown": "chưa xác định",
}

_PHENOTYPE_LABEL: dict[str, str] = {
    "white_coat": "áo choàng trắng",
    "masked": "ẩn",
    "none": "không có",
    "unknown": "chưa xác định",
}


def _explain_flags(flags: list[str]) -> list[str]:
    return [_FLAG_EXPLANATION[f] for f in flags if f in _FLAG_EXPLANATION]


def _build_explanation(stage1: Stage1Result) -> str:
    parts: list[str] = []

    # --- bp_category ---
    cat_label = _CATEGORY_LABEL.get(stage1.bp_category, stage1.bp_category)
    src_label = _SOURCE_LABEL.get(stage1.source_used_category or "", stage1.source_used_category or "không rõ")

    if stage1.bp_category == "unknown":
        if "unknown_source" in stage1.category_flags:
            parts.append(
                f"Không thể phân loại huyết áp: giá trị đo từ nguồn {src_label} "
                f"({stage1.source_value_used}) không khớp với bất kỳ ngưỡng nào."
            )
        elif "quality_low" in stage1.category_flags:
            parts.append("Không thể phân loại huyết áp: chất lượng dữ liệu quá thấp.")
        else:
            parts.append("Không thể phân loại huyết áp: không có dữ liệu đầu vào.")
    else:
        value_str = f" ({stage1.source_value_used})" if stage1.source_value_used else ""
        parts.append(
            f"Huyết áp phân loại là {cat_label} dựa trên dữ liệu {src_label}{value_str}, "
            f"độ tin cậy {stage1.category_confidence or 'không rõ'}."
        )

    # category flags (ngoài unknown_source đã xử lý)
    cat_flag_notes = _explain_flags([f for f in stage1.category_flags if f != "unknown_source"])
    if cat_flag_notes:
        parts.append("Lưu ý phân loại: " + "; ".join(cat_flag_notes) + ".")

    # --- bp_stage ---
    if stage1.bp_category == "hypertension":
        if "missing_clinic" in stage1.stage_flags:
            parts.append(
                "Chưa xác định được mức độ tăng huyết áp vì thiếu dữ liệu phòng khám."
            )
        elif stage1.bp_stage not in (None, "unknown", "none"):
            stage_label = _STAGE_LABEL.get(stage1.bp_stage, stage1.bp_stage)
            parts.append(f"Mức độ tăng huyết áp: {stage_label}.")
            stage_flag_notes = _explain_flags([f for f in stage1.stage_flags if f != "not_hypertension"])
            if stage_flag_notes:
                parts.append("Lưu ý mức độ: " + "; ".join(stage_flag_notes) + ".")

    # --- phenotype ---
    if stage1.phenotype == "unknown":
        if "missing_clinic" in stage1.phenotype_flags:
            parts.append("Kiểu huyết áp chưa xác định vì thiếu dữ liệu phòng khám.")
        elif "missing_out_of_office" in stage1.phenotype_flags:
            parts.append(
                "Kiểu huyết áp (áo choàng trắng/ẩn) chưa xác định vì thiếu dữ liệu home hoặc ABPM."
            )
    elif stage1.phenotype and stage1.phenotype != "none":
        phen_label = _PHENOTYPE_LABEL.get(stage1.phenotype, stage1.phenotype)
        parts.append(f"Kiểu huyết áp: {phen_label}.")

    return " ".join(parts)


def _build_recommendation(stage1: Stage1Result) -> str:
    category = stage1.bp_category
    stage = stage1.bp_stage
    all_flags = stage1.category_flags + stage1.stage_flags + stage1.phenotype_flags

    if category == "unknown":
        if "unknown_source" in all_flags:
            return (
                "Kiểm tra lại dữ liệu đầu vào — giá trị đo có thể bất thường. "
                "Nếu vấn đề tiếp diễn, liên hệ hỗ trợ kỹ thuật."
            )
        if "quality_low" in all_flags:
            return (
                "Cần đo lại với chất lượng tốt hơn: "
                "phòng khám tối thiểu 2 lần sau khi nghỉ ≥5 phút; "
                "tại nhà tối thiểu 3 ngày, đo sáng và tối mỗi ngày."
            )
        # không có dữ liệu
        return (
            "Cần đo huyết áp để có thể phân loại: "
            "phòng khám (OBPM) tối thiểu 1 lần; "
            "tại nhà (HBPM) tối thiểu 2 ngày, mỗi ngày đo sáng + tối; "
            "hoặc ABPM 24h tối thiểu 20 giờ."
        )

    if category == "normal":
        base = "Huyết áp bình thường. Duy trì lối sống lành mạnh, đo lại định kỳ 6–12 tháng."
    elif category == "elevated":
        base = (
            "Tiền tăng huyết áp. Điều chỉnh lối sống: giảm muối, tăng vận động, "
            "kiểm soát cân nặng. Đo lại sau 3–6 tháng."
        )
    elif category == "hypertension":
        if stage == "stage2":
            base = "Tăng huyết áp độ 2. Cần gặp bác sĩ sớm để bắt đầu điều trị."
        elif stage == "stage1":
            base = "Tăng huyết áp độ 1. Tham khảo bác sĩ để đánh giá có cần điều trị không."
        else:
            # hypertension nhưng stage unknown — thiếu clinic
            base = (
                "Tăng huyết áp nhưng chưa xác định được mức độ. "
                "Cần đo tại phòng khám (OBPM) tối thiểu 1 lần để xác định độ 1 hay độ 2."
            )
    else:
        base = "Không có khuyến nghị cụ thể."

    if "borderline" in all_flags:
        base += " Theo dõi sát vì giá trị gần ngưỡng phân loại."

    return base


def build_stage1_reasoning(stage1: Stage1Result) -> dict:
    """Build explanation, recommendation, and confidence from Stage1Result."""
    return {
        "explanation": _build_explanation(stage1),
        "recommendation": _build_recommendation(stage1),
        "confidence": stage1.category_confidence,
    }
