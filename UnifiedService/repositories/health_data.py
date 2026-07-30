from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, time
from typing import Any, AsyncIterator


def _normalize_device_name(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None


def _parse_measured_at(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _parse_filter_datetime(value: str | date | datetime | None, *, end_of_day: bool = False) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.max if end_of_day else time.min)
    normalized = value.replace("Z", "+00:00")
    if "T" in normalized or " " in normalized:
        return datetime.fromisoformat(normalized)
    return datetime.combine(date.fromisoformat(normalized), time.max if end_of_day else time.min)


def _source_to_day_period(measured_at: str | datetime) -> str:
    try:
        dt = _parse_measured_at(measured_at)
    except ValueError:
        return "morning"
    hour = dt.hour
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 18:
        return "afternoon"
    if 18 <= hour < 22:
        return "evening"
    return "night"


class MeasurementSessionRepository:
    def __init__(self, db) -> None:
        self._db = db

    @asynccontextmanager
    async def _conn(self) -> AsyncIterator[Any]:
        if hasattr(self._db, "acquire"):
            async with self._db.acquire() as conn:
                yield conn
        else:
            yield self._db

    async def ensure_user(self, user_id: str) -> None:
        async with self._conn() as conn:
            await conn.execute(
                """
                INSERT INTO users (id)
                VALUES ($1::uuid)
                ON CONFLICT (id) DO NOTHING
                """,
                user_id,
            )

    async def get_risk_profile(self, user_id: str) -> dict[str, Any]:
        async with self._conn() as conn:
            rows = await conn.fetch(
                """
                SELECT fact_group, fact_key
                FROM clinical_facts
                WHERE user_id = $1::uuid
                  AND status = 'accepted'
                  AND value = true
                  AND fact_group IN ('risk_factor', 'hmod', 'cardiovascular_disease')
                ORDER BY fact_group, fact_key
                """,
                user_id,
            )
        profile = {
            "riskFactors": [],
            "hmodItems": [],
            "cardiovascularDiseases": [],
        }
        for row in rows:
            if row["fact_group"] == "risk_factor":
                profile["riskFactors"].append(row["fact_key"])
            elif row["fact_group"] == "hmod":
                profile["hmodItems"].append(row["fact_key"])
            elif row["fact_group"] == "cardiovascular_disease":
                profile["cardiovascularDiseases"].append(row["fact_key"])
        return profile

    async def save_risk_profile(
        self,
        user_id: str,
        risk_factors: list[str],
        hmod_items: list[str],
        cardiovascular_diseases: list[str],
    ) -> dict[str, Any]:
        await self.ensure_user(user_id)
        async with self._conn() as conn:
            async with conn.transaction():
                await conn.execute(
                    """
                    DELETE FROM clinical_facts
                    WHERE user_id = $1::uuid
                      AND source = 'mobile_risk_profile'
                      AND fact_group IN ('risk_factor', 'hmod', 'cardiovascular_disease')
                    """,
                    user_id,
                )
                for fact_group, values in (
                    ("risk_factor", risk_factors),
                    ("hmod", hmod_items),
                    ("cardiovascular_disease", cardiovascular_diseases),
                ):
                    for fact_key in dict.fromkeys(v.strip() for v in values if v.strip()):
                        await conn.execute(
                            """
                            INSERT INTO clinical_facts
                                (user_id, fact_group, fact_key, value, status, source)
                            VALUES ($1::uuid, $2, $3, true, 'accepted', 'mobile_risk_profile')
                            """,
                            user_id,
                            fact_group,
                            fact_key,
                        )
        return await self.get_risk_profile(user_id)

    async def create_session(
        self,
        user_id: str,
        payload: dict[str, Any],
        *,
        status: str = "accepted",
    ) -> dict[str, Any]:
        await self.ensure_user(user_id)
        measured_at = _parse_measured_at(payload["measured_at"])
        day_period = payload.get("day_period") or _source_to_day_period(measured_at)
        async with self._conn() as conn:
            async with conn.transaction():
                session = await conn.fetchrow(
                    """
                    SELECT id::text
                    FROM measurement_sessions
                    WHERE user_id = $1::uuid
                      AND measured_date = ($2::timestamptz AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                      AND day_period IS NOT DISTINCT FROM $3
                    LIMIT 1
                    """,
                    user_id,
                    measured_at,
                    day_period,
                )
                if session:
                    await conn.execute(
                        """
                        UPDATE measurement_sessions
                        SET source = COALESCE(source, $3),
                            position = COALESCE(position, $4),
                            rested_minutes = COALESCE(rested_minutes, $5),
                            device_type = COALESCE(device_type, $6),
                            device_name = COALESCE(device_name, $7),
                            device_validated = COALESCE(device_validated, $8),
                            status = CASE
                                WHEN status = 'pending' OR $9 = 'pending' THEN 'pending'
                                WHEN status = 'accepted' OR $9 = 'accepted' THEN 'accepted'
                                ELSE status
                            END,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = $1::uuid AND user_id = $2::uuid
                        """,
                        session["id"],
                        user_id,
                        payload.get("source"),
                        payload.get("position"),
                        payload.get("rested_minutes"),
                        payload.get("device_type"),
                        _normalize_device_name(payload.get("device_name")),
                        payload.get("device_validated"),
                        status,
                    )
                else:
                    session = await conn.fetchrow(
                        """
                        INSERT INTO measurement_sessions
                            (user_id, measured_at, measured_date, day_period, source,
                             position, rested_minutes, device_type, device_name,
                             device_validated, status)
                        VALUES (
                            $1::uuid,
                            $2::timestamptz,
                            ($2::timestamptz AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
                            $3,
                            $4,
                            $5,
                            $6,
                            $7,
                            $8,
                            $9,
                            $10
                        )
                        RETURNING
                            id::text, measured_at, measured_date, day_period, source,
                            position, rested_minutes, device_type, device_name,
                            device_validated, status
                        """,
                        user_id,
                        measured_at,
                        day_period,
                        payload.get("source"),
                        payload.get("position"),
                        payload.get("rested_minutes"),
                        payload.get("device_type"),
                        _normalize_device_name(payload.get("device_name")),
                        payload.get("device_validated"),
                        status,
                    )
                await self._insert_readings(conn, session["id"], payload.get("readings", []))
        return await self.get_session(user_id, session["id"])  # type: ignore[index]

    async def update_session(
        self,
        user_id: str,
        session_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        async with self._conn() as conn:
            async with conn.transaction():
                session = await conn.fetchrow(
                    """
                    UPDATE measurement_sessions
                    SET source = $3,
                        position = $4,
                        rested_minutes = $5,
                        device_type = $6,
                        device_name = $7,
                        device_validated = $8,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = $1::uuid AND user_id = $2::uuid
                    RETURNING id::text
                    """,
                    session_id,
                    user_id,
                    payload.get("source"),
                    payload.get("position"),
                    payload.get("rested_minutes"),
                    payload.get("device_type"),
                    _normalize_device_name(payload.get("device_name")),
                    payload.get("device_validated"),
                )
                if not session:
                    return None
                await conn.execute("DELETE FROM bp_readings WHERE session_id = $1::uuid", session_id)
                await self._insert_readings(conn, session_id, payload.get("readings", []))
        return await self.get_session(user_id, session_id)

    async def delete_session(self, user_id: str, session_id: str) -> bool:
        async with self._conn() as conn:
            row = await conn.fetchrow(
                """
                DELETE FROM measurement_sessions
                WHERE id = $1::uuid AND user_id = $2::uuid
                RETURNING id
                """,
                session_id,
                user_id,
            )
        return row is not None

    async def get_session(self, user_id: str, session_id: str) -> dict[str, Any] | None:
        async with self._conn() as conn:
            row = await conn.fetchrow(
                """
                SELECT
                    id::text,
                    measured_at,
                    measured_date,
                    day_period,
                    source,
                    position,
                    rested_minutes,
                    device_type,
                    device_name,
                    device_validated,
                    status
                FROM measurement_sessions
                WHERE id = $1::uuid AND user_id = $2::uuid
                """,
                session_id,
                user_id,
            )
            if not row:
                return None
            readings = await self._fetch_readings(conn, session_id)
        return self._format_session(dict(row), readings)

    async def list_sessions(
        self,
        user_id: str,
        *,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> list[dict[str, Any]]:
        filters = ["user_id = $1::uuid"]
        args: list[Any] = [user_id]
        parsed_from_date = _parse_filter_datetime(from_date)
        parsed_to_date = _parse_filter_datetime(to_date, end_of_day=True)
        if parsed_from_date:
            args.append(parsed_from_date)
            filters.append(f"measured_at >= ${len(args)}::timestamptz")
        if parsed_to_date:
            args.append(parsed_to_date)
            filters.append(f"measured_at <= ${len(args)}::timestamptz")

        async with self._conn() as conn:
            rows = await conn.fetch(
                f"""
                SELECT
                    id::text,
                    measured_at,
                    measured_date,
                    day_period,
                    source,
                    position,
                    rested_minutes,
                    device_type,
                    device_name,
                    device_validated,
                    status
                FROM measurement_sessions
                WHERE {' AND '.join(filters)}
                ORDER BY measured_at DESC, created_at DESC
                LIMIT 500
                """,
                *args,
            )
            session_ids = [r["id"] for r in rows]
            readings_by_session = await self._fetch_readings_for_sessions(conn, session_ids)
        return [
            self._format_session(dict(row), readings_by_session.get(row["id"], []))
            for row in rows
        ]

    async def _insert_readings(self, conn, session_id: str, readings: list[dict[str, Any]]) -> None:
        start_order = await conn.fetchval(
            "SELECT COUNT(*) FROM bp_readings WHERE session_id = $1::uuid",
            session_id,
        )
        for index, reading in enumerate(readings, start=1):
            await conn.execute(
                """
                INSERT INTO bp_readings (session_id, systolic, diastolic, reading_order)
                VALUES ($1::uuid, $2, $3, $4)
                """,
                session_id,
                int(reading["systolic"]),
                int(reading["diastolic"]),
                int(reading.get("order") or reading.get("reading_order") or (start_order or 0) + index),
            )

    async def _fetch_readings(self, conn, session_id: str) -> list[dict[str, Any]]:
        rows = await conn.fetch(
            """
            SELECT id::text, reading_order AS order, systolic, diastolic
            FROM bp_readings
            WHERE session_id = $1::uuid
            ORDER BY reading_order ASC, created_at ASC, id ASC
            """,
            session_id,
        )
        return [dict(row) for row in rows]

    async def _fetch_readings_for_sessions(self, conn, session_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
        if not session_ids:
            return {}
        rows = await conn.fetch(
            """
            SELECT session_id::text, id::text, reading_order AS order, systolic, diastolic
            FROM bp_readings
            WHERE session_id = ANY($1::uuid[])
            ORDER BY session_id, reading_order ASC, created_at ASC, id ASC
            """,
            session_ids,
        )
        grouped: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            item = dict(row)
            session_id = item.pop("session_id")
            grouped.setdefault(session_id, []).append(item)
        return grouped

    def _format_session(self, row: dict[str, Any], readings: list[dict[str, Any]]) -> dict[str, Any]:
        measured_at = row["measured_at"]
        measured_date = row["measured_date"]
        return {
            "id": row["id"],
            "measuredAt": measured_at.isoformat() if hasattr(measured_at, "isoformat") else str(measured_at),
            "measuredDate": measured_date.isoformat() if hasattr(measured_date, "isoformat") else str(measured_date),
            "dayPeriod": row["day_period"],
            "source": row["source"],
            "position": row["position"],
            "restedMinutes": row["rested_minutes"],
            "deviceType": row["device_type"],
            "deviceName": row["device_name"],
            "deviceValidated": row["device_validated"],
            "readings": readings,
        }
