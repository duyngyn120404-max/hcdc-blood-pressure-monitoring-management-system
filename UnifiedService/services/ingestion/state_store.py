"""Accumulated ingestion state store — Postgres-backed, TTL-based.

One row per conversation in `ingestion_state`. A session expires after STATE_TTL_HOURS
of inactivity; the next message starts a fresh state automatically.
State is scoped to conversation_id so that different conversations never share state.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

STATE_TTL_HOURS = 2


async def load_state(db, conversation_id: str) -> dict[str, Any] | None:
    """Return the accumulated state dict if a live session exists, else None."""
    row = await db.fetchrow(
        """
        SELECT state FROM ingestion_state
        WHERE conversation_id = $1::uuid
          AND expires_at > NOW()
        """,
        conversation_id,
    )
    if row is None:
        return None
    return json.loads(row["state"]) if isinstance(row["state"], str) else dict(row["state"])


async def save_state(db, conversation_id: str, state: dict[str, Any]) -> None:
    """Upsert the accumulated state and reset the TTL."""
    expires_at = datetime.now(timezone.utc) + timedelta(hours=STATE_TTL_HOURS)
    await db.execute(
        """
        INSERT INTO ingestion_state (conversation_id, state, expires_at, updated_at)
        VALUES ($1::uuid, $2::jsonb, $3, NOW())
        ON CONFLICT (conversation_id) DO UPDATE
            SET state      = EXCLUDED.state,
                expires_at = EXCLUDED.expires_at,
                updated_at = NOW()
        """,
        conversation_id,
        json.dumps(state),
        expires_at,
    )


async def clear_state(db, conversation_id: str) -> None:
    """Delete the accumulated state for a conversation (manual reset)."""
    await db.execute(
        "DELETE FROM ingestion_state WHERE conversation_id = $1::uuid",
        conversation_id,
    )
