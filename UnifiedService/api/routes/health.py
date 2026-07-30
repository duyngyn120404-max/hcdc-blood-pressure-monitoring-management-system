from __future__ import annotations

from fastapi import APIRouter, Request

from configs.config import settings

router = APIRouter()


@router.get("", summary="Health check")
async def health(request: Request) -> dict:
    db_status = "ok"
    try:
        pool = getattr(request.app.state, "db_pool", None) or getattr(request.app.state, "pool", None)
        if pool is None:
            db_status = "unavailable"
        else:
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
    except Exception as exc:
        db_status = f"unavailable: {exc}"

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "version": settings.APP_VERSION,
        "services": {
            "api": "ok",
            "database": db_status,
        },
    }
