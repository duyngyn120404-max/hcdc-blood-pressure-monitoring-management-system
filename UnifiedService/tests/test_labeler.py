"""Unit tests for services/ingestion/labeling/labeler.py."""
from __future__ import annotations

from services.ingestion.labeling.labeler import label


def _quality(status: str, missing: list[str] = [], index: int = 0) -> dict:
    return {"index": index, "status": status, "missing": missing}


# ---------------------------------------------------------------------------
# Accepted
# ---------------------------------------------------------------------------

def test_complete_readings_accepted():
    result = label([_quality("complete")])
    assert result.status == "accepted"
    assert result.reason == ""


def test_multiple_complete_readings_accepted():
    result = label([_quality("complete", index=0), _quality("complete", index=1)])
    assert result.status == "accepted"


def test_empty_readings_accepted():
    result = label([])
    assert result.status == "accepted"


# ---------------------------------------------------------------------------
# Pending
# ---------------------------------------------------------------------------

def test_incomplete_reading_pending():
    result = label([_quality("incomplete", missing=["source", "position"])])
    assert result.status == "pending"
    assert "source" in result.reason
    assert "position" in result.reason


def test_one_incomplete_among_complete_is_pending():
    result = label([
        _quality("complete", index=0),
        _quality("incomplete", missing=["rested_minutes"], index=1),
    ])
    assert result.status == "pending"
    assert "rested_minutes" in result.reason


def test_pending_reason_lists_all_missing_fields():
    result = label([
        _quality("incomplete", missing=["source", "position"], index=0),
        _quality("incomplete", missing=["rested_minutes"], index=1),
    ])
    assert result.status == "pending"
    assert "source" in result.reason
    assert "position" in result.reason
    assert "rested_minutes" in result.reason


def test_duplicate_missing_fields_not_repeated():
    result = label([
        _quality("incomplete", missing=["source"], index=0),
        _quality("incomplete", missing=["source"], index=1),
    ])
    assert result.reason.count("source") == 1
