"""BP reading completeness checker.

Classifies each extracted BP reading as 'complete' or 'incomplete' based on
the presence of critical context fields that affect Stage 1 classification quality.
"""
from __future__ import annotations

# All fields required for a complete reading.
# day_period is left null if not extractable — completeness check will trigger clarification.
# TODO: device_type remains optional until training data is built.
_CRITICAL_FIELDS = (
    "source",
    "position",
    "rested_minutes",
    "datetime",
    "day_period",
    "device_validated",
)


def check_reading_completeness(bp_readings: list[dict]) -> list[dict]:
    """Return a quality entry for each BP reading.

    Returns:
        List of dicts with keys:
          - index: position in bp_readings list
          - status: "complete" | "incomplete"
          - missing: list of critical field names that are null/missing
    """
    quality = []
    for i, reading in enumerate(bp_readings):
        missing = [
            f for f in _CRITICAL_FIELDS
            if reading.get(f) is None
        ]
        quality.append({
            "index": i,
            "status": "incomplete" if missing else "complete",
            "missing": missing,
        })
    return quality
