"""Rule-based comparison between two assessment sessions."""
from __future__ import annotations

from typing import Any

_CATEGORY_RANK = {"normal": 0, "elevated": 1, "hypertension": 2, "unknown": -1}
_STAGE_RANK = {"none": 0, "stage1": 1, "stage2": 2, "unknown": -1}
_RISK_LABEL_RANK = {"low": 0, "medium": 1, "high": 2}
_QUALITY_RANK = {"low": 0, "minimal": 1, "medium": 1, "good": 2, "high": 3}
_CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}


def _direction(rank_from: int, rank_to: int) -> str:
    if rank_from == -1 or rank_to == -1:
        return "unknown"
    if rank_to > rank_from:
        return "worse"
    if rank_to < rank_from:
        return "better"
    return "stable"


def _compare_classification(a: dict, b: dict) -> dict[str, Any]:
    cat_a = a.get("bp_category", "unknown")
    cat_b = b.get("bp_category", "unknown")
    stage_a = a.get("bp_stage", "unknown")
    stage_b = b.get("bp_stage", "unknown")
    conf_a = a.get("confidence", "unknown")
    conf_b = b.get("confidence", "unknown")

    return {
        "bp_category": {
            "from": cat_a,
            "to": cat_b,
            "direction": _direction(_CATEGORY_RANK.get(cat_a, -1), _CATEGORY_RANK.get(cat_b, -1)),
        },
        "bp_stage": {
            "from": stage_a,
            "to": stage_b,
            "direction": _direction(_STAGE_RANK.get(stage_a, -1), _STAGE_RANK.get(stage_b, -1)),
        },
        "confidence": {
            "from": conf_a,
            "to": conf_b,
            "direction": _direction(_CONFIDENCE_RANK.get(conf_a, -1), _CONFIDENCE_RANK.get(conf_b, -1)),
        },
    }


def _compare_ml_risk(a: dict | None, b: dict | None) -> dict[str, Any] | None:
    if not a or not b:
        return None
    score_a = a.get("risk_score")
    score_b = b.get("risk_score")
    label_a = a.get("risk_label", "unknown")
    label_b = b.get("risk_label", "unknown")
    delta = round(score_b - score_a, 4) if score_a is not None and score_b is not None else None
    return {
        "risk_score": {"from": score_a, "to": score_b, "delta": delta},
        "risk_label": {
            "from": label_a,
            "to": label_b,
            "direction": _direction(_RISK_LABEL_RANK.get(label_a, -1), _RISK_LABEL_RANK.get(label_b, -1)),
        },
    }


def _compare_quality(evals_a: list[dict], evals_b: list[dict]) -> dict[str, Any]:
    by_source_a = {e["source"]: e for e in evals_a}
    by_source_b = {e["source"]: e for e in evals_b}
    all_sources = set(by_source_a) | set(by_source_b)
    result: dict[str, Any] = {}
    for source in sorted(all_sources):
        ea = by_source_a.get(source)
        eb = by_source_b.get(source)
        if not ea or not eb:
            result[source] = {"available": {"from": ea is not None, "to": eb is not None}}
            continue
        ql_a = ea.get("quality_level", "unknown")
        ql_b = eb.get("quality_level", "unknown")
        usable_a = ea.get("usable")
        usable_b = eb.get("usable")
        result[source] = {
            "quality_level": {
                "from": ql_a,
                "to": ql_b,
                "direction": _direction(_QUALITY_RANK.get(ql_a, -1), _QUALITY_RANK.get(ql_b, -1)),
            },
            "usable": {"from": usable_a, "to": usable_b},
        }
    return result


def _compare_stage2_risk(a: dict | None, b: dict | None) -> dict[str, Any] | None:
    if not a or not b:
        return None
    level_a = a.get("risk_level", "unknown")
    level_b = b.get("risk_level", "unknown")
    ranks = {"low": 0, "moderate": 1, "high": 2, "very_high": 3, "unknown": -1}
    return {
        "risk_level": {
            "from": level_a,
            "to": level_b,
            "direction": _direction(ranks.get(level_a, -1), ranks.get(level_b, -1)),
        },
    }


def _overall_direction(
    classification_diff: dict,
    ml_risk_diff: dict | None,
) -> str:
    signals: list[str] = []
    signals.append(classification_diff["bp_category"]["direction"])
    if ml_risk_diff:
        signals.append(ml_risk_diff["risk_label"]["direction"])

    if all(s == "stable" for s in signals if s != "unknown"):
        return "stable"
    if any(s == "worse" for s in signals):
        worse = sum(1 for s in signals if s == "worse")
        better = sum(1 for s in signals if s == "better")
        return "deteriorated" if worse >= better else "mixed"
    if any(s == "better" for s in signals):
        return "improved"
    return "unknown"


def compare_sessions(session_a: dict, session_b: dict) -> dict[str, Any]:
    """Compare two assessment sessions (a=latest, b=previous).

    Returns a structured diff with directions for each dimension.
    """
    classification_diff = _compare_classification(
        session_a.get("classification") or {},
        session_b.get("classification") or {},
    )
    ml_risk_diff = _compare_ml_risk(
        session_a.get("ml_risk"),
        session_b.get("ml_risk"),
    )
    quality_diff = _compare_quality(
        session_a.get("measurement_evaluations") or [],
        session_b.get("measurement_evaluations") or [],
    )
    stage2_diff = _compare_stage2_risk(
        session_a.get("risk_assessment"),
        session_b.get("risk_assessment"),
    )

    return {
        "classification": classification_diff,
        "ml_risk": ml_risk_diff,
        "quality": quality_diff,
        "stage2_risk": stage2_diff,
        "overall_direction": _overall_direction(classification_diff, ml_risk_diff),
    }
