from __future__ import annotations

from typing import Any


def calculate_confidence(processed_data: dict[str, Any], stage1_confidence: str | None = None) -> str:
    """Calculate confidence for Stage 2 based on Stage 1 confidence.

    Stage 2 inherits confidence from Stage 1 because bp_stage is its decisive input —
    if Stage 1 is uncertain about the stage, Stage 2 cannot be more confident.
    """
    if not processed_data["has_any_data"]:
        return "low"

    if stage1_confidence in ("high", "medium", "low"):
        return stage1_confidence

    return "low"
