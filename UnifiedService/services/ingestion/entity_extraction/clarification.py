"""Build clarification questions from incomplete BP readings.

Called when readings are missing critical fields (position, rested_minutes, source).
Generates one consolidated question per missing field across all readings,
rather than one question per reading.
"""
from __future__ import annotations

from services.ingestion.schema import ClarificationRequest, SafetyResult

_FIELD_QUESTIONS = {
    "position": "Bạn đo huyết áp ở tư thế nào? (ngồi / đứng / nằm)",
    "rested_minutes": "Bạn đã nghỉ ngơi bao nhiêu phút trước khi đo?",
    "source": "Bạn đo ở đâu? (tại nhà / phòng khám / máy theo dõi 24h)",
    "datetime": "Bạn đo lúc mấy giờ, ngày nào?",
    "day_period": "Bạn đo vào buổi nào trong ngày? (sáng / trưa / chiều / tối)",
    "device_validated": "Thiết bị đo huyết áp của bạn đã được kiểm định độ chính xác chưa?",
}


def build_clarification(reading_quality: list[dict]) -> ClarificationRequest | None:
    """Return a ClarificationRequest if any readings are incomplete, else None."""
    incomplete = [q for q in reading_quality if q["status"] == "incomplete"]
    if not incomplete:
        return None

    # Collect unique missing fields across all incomplete readings
    missing_fields: list[str] = []
    seen: set[str] = set()
    for entry in incomplete:
        for field in entry["missing"]:
            if field not in seen:
                seen.add(field)
                missing_fields.append(field)

    questions = [_FIELD_QUESTIONS[f] for f in missing_fields if f in _FIELD_QUESTIONS]
    return ClarificationRequest(questions=questions, missing_per_reading=incomplete)


def build_validity_clarification(safety: SafetyResult) -> ClarificationRequest | None:
    """Return a ClarificationRequest if BP readings are physiologically invalid."""
    if safety.is_valid:
        return None
    questions = [
        "Chỉ số huyết áp có vẻ bất thường. Bạn có thể kiểm tra lại máy đo và nhập lại không?",
        f"Chi tiết: {'; '.join(safety.flags)}",
    ]
    return ClarificationRequest(questions=questions)
