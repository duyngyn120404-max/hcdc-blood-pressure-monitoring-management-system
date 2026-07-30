"""Load the repeatable mobile notification demo data."""

from __future__ import annotations

import asyncio
from pathlib import Path

import asyncpg

from configs.config import settings


SEED_PATH = Path(__file__).resolve().parents[1] / "db" / "seed_notifications.sql"
DEMO_USER_ID = "fb98c1d3-ae8c-42bc-b328-68fa893f80f3"


async def main() -> None:
    connection = await asyncpg.connect(settings.DATABASE_URL)
    try:
        await connection.execute(SEED_PATH.read_text(encoding="utf-8"))
        count = await connection.fetchval(
            """
            SELECT COUNT(*)
            FROM notifications
            WHERE user_id = $1::uuid
              AND source = 'demo_seed_notifications'
            """,
            DEMO_USER_ID,
        )
        print(f"Seeded {count} demo notifications for user {DEMO_USER_ID}.")
    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
