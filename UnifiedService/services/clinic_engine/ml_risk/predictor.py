"""LightGBM risk prediction model loader and inference."""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

_MODEL_PATH = Path(__file__).parent.parent.parent.parent / "ml_models" / "risk_classification_model.txt"

_model = None


def _get_model():
    global _model
    if _model is None:
        lgb = importlib.import_module("lightgbm")
        _model = lgb.Booster(model_file=str(_MODEL_PATH))
    return _model


def _score_to_label(score: float) -> str:
    if score >= 0.65:
        return "high"
    if score >= 0.40:
        return "medium"
    return "low"


def predict_risk(features: list[float]) -> dict[str, Any]:
    """Run inference and return risk_score + risk_label.

    Args:
        features: Ordered feature vector from feature_builder.build_features()

    Returns:
        {"risk_score": float, "risk_label": "low"|"medium"|"high", "model_version": str}
    """
    import numpy as np

    model = _get_model()
    x = np.array([features], dtype=np.float64)
    score = float(model.predict(x)[0])
    return {
        "risk_score": round(score, 4),
        "risk_label": _score_to_label(score),
        "model_version": "1.0",
    }
