"""LangChain tools for querying personal BP data — used by personal_medical_qa agent."""
from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import tool

from repositories import AssessmentRepository


def make_bp_tools(repo: AssessmentRepository, user_id: str) -> list:
    """Return a list of LangChain tools bound to a specific user and DB connection."""

    @tool
    async def get_bp_readings(start_date: str, end_date: str, source: str = "") -> str:
        """Get blood pressure readings within a date range.

        Args:
            start_date: Start date in ISO format (e.g. '2026-04-01' or '2026-04-01T00:00:00Z')
            end_date: End date in ISO format (e.g. '2026-04-30' or '2026-04-30T23:59:59Z')
            source: Optional filter — 'clinic', 'home', or 'abpm_24h'. Leave empty for all sources.
        """
        rows = await repo.fetch_bp_readings_range(
            user_id, start_date, end_date, source or None
        )
        if not rows:
            return "Không có dữ liệu huyết áp trong khoảng thời gian này."
        return json.dumps(rows, ensure_ascii=False, default=str)

    @tool
    async def get_bp_stats(group_by: str) -> str:
        """Get average blood pressure grouped by time of day or day of week.

        Args:
            group_by: 'time_of_day' to compare morning vs evening,
                      'day_of_week' to compare across days of the week.
        """
        if group_by not in ("time_of_day", "day_of_week"):
            return "group_by phải là 'time_of_day' hoặc 'day_of_week'."
        rows = await repo.fetch_bp_stats_by_period(user_id, group_by)
        if not rows:
            return "Không đủ dữ liệu để thống kê."
        return json.dumps(rows, ensure_ascii=False, default=str)

    @tool
    async def get_bp_trend(period: str, source: str = "") -> str:
        """Get daily average blood pressure trend over the last week or month.

        Args:
            period: 'week' for last 7 days, 'month' for last 30 days.
            source: Optional filter — 'clinic', 'home', or 'abpm_24h'. Leave empty for all sources.
        """
        if period not in ("week", "month"):
            return "period phải là 'week' hoặc 'month'."
        rows = await repo.fetch_bp_trend(user_id, period, source or None)
        if not rows:
            return "Không đủ dữ liệu để phân tích xu hướng."
        return json.dumps(rows, ensure_ascii=False, default=str)

    @tool
    async def get_measurement_count(start_date: str, end_date: str) -> str:
        """Get the number of blood pressure measurements taken within a date range, grouped by source.

        Args:
            start_date: Start date in ISO format (e.g. '2026-04-01')
            end_date: End date in ISO format (e.g. '2026-04-30')
        """
        rows = await repo.fetch_measurement_count(user_id, start_date, end_date)
        if not rows:
            return "Không có lần đo nào trong khoảng thời gian này."
        return json.dumps(rows, ensure_ascii=False, default=str)

    @tool
    async def get_assessment_comparison(session_a_id: str = "", session_b_id: str = "") -> str:
        """Compare two assessment sessions to see how the patient's condition has changed.

        Leave both arguments empty to compare the latest vs the previous session.

        Args:
            session_a_id: ID of the first (newer) session. Leave empty for latest.
            session_b_id: ID of the second (older) session. Leave empty for previous.
        """
        result = await repo.fetch_assessment_comparison(
            user_id,
            session_a_id=session_a_id or None,
            session_b_id=session_b_id or None,
        )
        if not result:
            return "Không đủ dữ liệu để so sánh (cần ít nhất 2 lần đánh giá)."
        return json.dumps(result, ensure_ascii=False, default=str)

    @tool
    async def get_assessment_history(limit: int = 5) -> str:
        """Get the history of past assessment sessions for the patient.

        Args:
            limit: Number of most recent sessions to return (default 5, max 10).
        """
        sessions = await repo.fetch_assessment_history(user_id, limit=min(limit, 10))
        if not sessions:
            return "Chưa có lần đánh giá nào."
        return json.dumps(sessions, ensure_ascii=False, default=str)

    return [get_bp_readings, get_bp_stats, get_bp_trend, get_measurement_count,
            get_assessment_comparison, get_assessment_history]
