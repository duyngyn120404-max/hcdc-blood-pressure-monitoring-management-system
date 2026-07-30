from __future__ import annotations

import json
from typing import Any


_HBPM_REQUIRED_DAYS = 7


def _row_to_notification(row: Any) -> dict[str, Any]:
    item = dict(row)
    metadata = item.get("metadata") or {}
    if isinstance(metadata, str):
        metadata = json.loads(metadata)
    return {
        "id": str(item["id"]),
        "user_id": str(item["user_id"]),
        "type": item["type"],
        "title": item["title"],
        "body": item["body"],
        "severity": item["severity"],
        "source": item["source"],
        "metadata": metadata,
        "read_at": item["read_at"].isoformat() if item.get("read_at") else None,
        "created_at": item["created_at"].isoformat() if item.get("created_at") else None,
    }


class NotificationRepository:
    def __init__(self, db) -> None:
        self._db = db

    async def create(
        self,
        user_id: str,
        *,
        type: str,
        title: str,
        body: str,
        severity: str = "info",
        source: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        row = await self._db.fetchrow(
            """
            INSERT INTO notifications
                (user_id, type, title, body, severity, source, metadata)
            VALUES ($1::uuid, $2, $3, $4, $5, $6, $7::jsonb)
            RETURNING id, user_id, type, title, body, severity, source, metadata, read_at, created_at
            """,
            user_id,
            type,
            title,
            body,
            severity,
            source,
            json.dumps(metadata or {}),
        )
        return _row_to_notification(row)

    async def list(self, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rows = await self._db.fetch(
            """
            SELECT id, user_id, type, title, body, severity, source, metadata, read_at, created_at
            FROM notifications
            WHERE user_id = $1::uuid
            ORDER BY created_at DESC, id DESC
            LIMIT $2
            """,
            user_id,
            max(1, min(limit, 100)),
        )
        return [_row_to_notification(row) for row in rows]

    async def mark_read(self, user_id: str, notification_id: str) -> dict[str, Any] | None:
        row = await self._db.fetchrow(
            """
            UPDATE notifications
            SET read_at = COALESCE(read_at, NOW())
            WHERE id = $1::uuid AND user_id = $2::uuid
            RETURNING id, user_id, type, title, body, severity, source, metadata, read_at, created_at
            """,
            notification_id,
            user_id,
        )
        return _row_to_notification(row) if row else None

    async def hbpm_protocol_summary(self, user_id: str) -> dict[str, Any]:
        rows = await self._db.fetch(
            """
            SELECT measured_date, day_period
            FROM measurement_sessions
            WHERE user_id = $1::uuid
              AND status = 'accepted'
              AND source IN ('home', 'HBPM')
              AND measured_at >= NOW() - INTERVAL '30 days'
              AND day_period IS NOT NULL
            ORDER BY measured_date DESC, day_period
            """,
            user_id,
        )
        periods_by_day: dict[str, set[str]] = {}
        for row in rows:
            measured_date = row["measured_date"].isoformat() if hasattr(row["measured_date"], "isoformat") else str(row["measured_date"])
            periods_by_day.setdefault(measured_date, set()).add(str(row["day_period"]).lower())

        completed_days = sum(
            1 for periods in periods_by_day.values()
            if {"morning", "evening"}.issubset(periods)
        )
        morning_days = sum(1 for periods in periods_by_day.values() if "morning" in periods)
        evening_days = sum(1 for periods in periods_by_day.values() if "evening" in periods)
        missing_days = max(_HBPM_REQUIRED_DAYS - completed_days, 0)
        is_complete = completed_days >= _HBPM_REQUIRED_DAYS

        if is_complete:
            title = "Đã đủ dữ liệu theo dõi tuần"
            body = "Bạn đã có đủ 7 ngày đo sáng và tối. Có thể tạo báo cáo THA tuần hoàn chỉnh."
            severity = "success"
        elif completed_days == 0:
            title = "Cần đo đủ sáng và tối"
            body = "Bạn chưa có ngày nào đủ cả lần đo sáng và tối. Hãy đo đủ hai buổi mỗi ngày."
            severity = "warning"
        else:
            title = "Tiến độ theo dõi huyết áp"
            body = f"Bạn đã hoàn thành {completed_days}/7 ngày đo đủ sáng và tối. Cần thêm {missing_days} ngày để có bảng theo dõi tuần hoàn chỉnh."
            severity = "info"

        return {
            "requiredDays": _HBPM_REQUIRED_DAYS,
            "completedDays": completed_days,
            "missingDays": missing_days,
            "morningDays": morning_days,
            "eveningDays": evening_days,
            "totalDays": len(periods_by_day),
            "isComplete": is_complete,
            "title": title,
            "body": body,
            "severity": severity,
        }
