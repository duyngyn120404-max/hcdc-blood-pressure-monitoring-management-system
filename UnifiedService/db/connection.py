"""Database connection pool factory.

Handles Supabase-specific requirements:
- SSL is required (sslmode=require already in the connection string from .env)
- Use session-mode pooler URL (port 5432), not transaction-mode (port 6543),
  because asyncpg holds prepared statements across the session.
- statement_cache_size=0 is required when connecting through Supabase's
  PgBouncer transaction-mode pooler; harmless for session mode.
"""
from __future__ import annotations

import asyncpg


async def create_db_pool(database_url: str) -> asyncpg.Pool:
    return await asyncpg.create_pool(
        database_url,
        statement_cache_size=0,  # safe for both pgBouncer modes
        min_size=2,
        max_size=10,
    )
