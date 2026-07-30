from __future__ import annotations

from services.ingestion.schema import LabelResult


def label(reading_quality: list[dict]) -> LabelResult:
    """Assign accepted/pending based on reading completeness."""
    incomplete = [q for q in reading_quality if q["status"] == "incomplete"]
    if incomplete:
        missing = {f for q in incomplete for f in q["missing"]}
        return LabelResult(
            status="pending",
            reason=f"incomplete readings — missing: {', '.join(sorted(missing))}",
        )
    return LabelResult(status="accepted", reason="")
