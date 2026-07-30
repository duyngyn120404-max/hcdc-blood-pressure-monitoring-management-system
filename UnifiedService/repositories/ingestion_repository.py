from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from typing import Any

from repositories.health_data import MeasurementSessionRepository


class IngestionRepository:
    def __init__(self, db) -> None:
        self._db = db

    async def _ensure_user(self, user_id: str) -> None:
        await self._db.execute(
            """
            INSERT INTO users (id)
            VALUES ($1::uuid)
            ON CONFLICT (id) DO NOTHING
            """,
            user_id,
        )

    async def insert_from_payload(
        self,
        user_id: str,
        payload: dict[str, Any],
        status: str,
    ) -> dict[str, list[str]]:
        """Insert curated payload into measurement_sessions and/or clinical_facts.
        Returns dict of inserted record ids per table.
        """
        await self._ensure_user(user_id)
        session_ids = await self._insert_measurement_sessions(user_id, payload, status)
        fact_ids = await self._insert_clinical_facts(user_id, payload, status)
        return {"measurement_sessions": session_ids, "clinical_facts": fact_ids}

    async def create_confirmation_action(
        self,
        user_id: str,
        conversation_id: str,
        payload: dict[str, Any],
    ) -> str:
        action_id = str(uuid4())
        expires_at = datetime.now(timezone.utc) + timedelta(hours=2)
        state = {
            "_pending_confirmation": {
                "id": action_id,
                "user_id": user_id,
                "payload": payload,
                "status": "pending",
            }
        }
        await self._db.execute(
            """
            INSERT INTO ingestion_state
                (conversation_id, state, expires_at, updated_at)
            VALUES ($1::uuid, $2::jsonb, $3, CURRENT_TIMESTAMP)
            ON CONFLICT (conversation_id) DO UPDATE
            SET state = EXCLUDED.state,
                expires_at = EXCLUDED.expires_at,
                updated_at = CURRENT_TIMESTAMP
            """,
            conversation_id,
            json.dumps(state),
            expires_at,
        )
        return action_id

    async def resolve_confirmation_action(
        self,
        action_id: str,
        conversation_id: str,
        user_id: str,
        decision: str,
    ) -> dict[str, Any] | None:
        async with self._db.transaction():
            row = await self._db.fetchrow(
                """
                SELECT state
                FROM ingestion_state
                WHERE conversation_id = $1::uuid
                  AND expires_at > CURRENT_TIMESTAMP
                FOR UPDATE
                """,
                conversation_id,
            )
            if row is None:
                return None

            state = (
                json.loads(row["state"])
                if isinstance(row["state"], str)
                else dict(row["state"])
            )
            action = state.get("_pending_confirmation")
            if (
                not isinstance(action, dict)
                or action.get("id") != action_id
                or action.get("user_id") != user_id
            ):
                return None
            if action.get("status") != "pending":
                return {"status": action["status"], "inserted": None}

            inserted = None
            if decision == "accepted":
                payload = action["payload"]
                inserted = await self.insert_from_payload(
                    user_id,
                    payload["payload"],
                    payload["record_status"],
                )

            action["status"] = decision
            state["_pending_confirmation"] = action
            await self._db.execute(
                """
                UPDATE ingestion_state
                SET state = $2::jsonb, updated_at = CURRENT_TIMESTAMP
                WHERE conversation_id = $1::uuid
                """,
                conversation_id,
                json.dumps(state),
            )
            return {"status": decision, "inserted": inserted}

    async def count_pending(self, user_id: str) -> int:
        """Count total pending records across measurement_sessions and clinical_facts for a user."""
        row = await self._db.fetchrow(
            """
            SELECT
                (SELECT COUNT(*) FROM measurement_sessions WHERE user_id = $1::uuid AND status = 'pending') +
                (SELECT COUNT(*) FROM clinical_facts WHERE user_id = $1::uuid AND status = 'pending')
            AS total
            """,
            user_id,
        )
        return int(row["total"]) if row else 0

    async def fetch_true_clinical_facts(self, ids: list[str]) -> list[dict]:
        """Return id + fact_key for clinical_facts that have value=true, preserving order."""
        if not ids:
            return []
        rows = await self._db.fetch(
            """
            SELECT id::text, fact_key
            FROM clinical_facts
            WHERE id = ANY($1::uuid[]) AND value = true
            ORDER BY created_at ASC
            """,
            ids,
        )
        return [{"id": r["id"], "fact_key": r["fact_key"]} for r in rows]

    async def update_status(self, table: str, record_id: str, status: str) -> bool:
        """Update status of a record in measurement_sessions or clinical_facts."""
        allowed = {"measurement_sessions", "clinical_facts"}
        if table not in allowed:
            raise ValueError(f"table must be one of {allowed}")
        row = await self._db.fetchrow(
            f"UPDATE {table} SET status = $1 WHERE id = $2::uuid RETURNING id",
            status,
            record_id,
        )
        return row is not None

    # ------------------------------------------------------------------

    async def _insert_measurement_sessions(
        self,
        user_id: str,
        payload: dict[str, Any],
        status: str,
    ) -> list[str]:
        readings = payload.get("stage1_payload") or payload.get("blood_pressure_readings", [])
        ids: list[str] = []
        session_repo = MeasurementSessionRepository(self._db)
        for reading in readings:
            systolic = reading.get("systolic")
            diastolic = reading.get("diastolic")
            if systolic is None or diastolic is None:
                continue
            measured_at = reading.get("datetime") or datetime.now(timezone.utc).isoformat()
            session = await session_repo.create_session(
                user_id,
                {
                    "measured_at": measured_at,
                    "day_period": reading.get("day_period"),
                    "source": reading.get("source") or "HBPM",
                    "position": reading.get("position"),
                    "rested_minutes": reading.get("rested_minutes"),
                    "device_type": reading.get("device_type"),
                    "device_name": reading.get("device_name"),
                    "device_validated": reading.get("device_validated"),
                    "readings": [
                        {
                            "systolic": int(systolic),
                            "diastolic": int(diastolic),
                        }
                    ],
                },
                status="accepted" if status == "pass" else status,
            )
            if session:
                ids.append(session["id"])
        return ids

    async def _insert_clinical_facts(
        self,
        user_id: str,
        payload: dict[str, Any],
        status: str,
    ) -> list[str]:
        ids: list[str] = []

        stage2 = payload.get("stage2_payload", {})

        fact_sections: list[tuple[str, dict]] = [
            ("risk_factor",            stage2.get("riskFactors", {})),
            ("hmod",                   stage2.get("hmod", {})),
            ("cardiovascular_disease", stage2.get("cardiovascularDisease", {})),
        ]

        for fact_group, facts in fact_sections:
            for fact_key, value in facts.items():
                if not isinstance(value, bool):
                    continue
                # false facts carry no clinical risk — auto-accept them
                row_status = status if value else "accepted"
                row = await self._db.fetchrow(
                    """
                    INSERT INTO clinical_facts
                        (user_id, fact_group, fact_key, value, status, source)
                    VALUES ($1::uuid, $2, $3, $4, $5, 'ingestion')
                    RETURNING id::text
                    """,
                    user_id,
                    fact_group,
                    fact_key,
                    value,
                    row_status,
                )
                if row:
                    ids.append(row["id"])

        return ids
