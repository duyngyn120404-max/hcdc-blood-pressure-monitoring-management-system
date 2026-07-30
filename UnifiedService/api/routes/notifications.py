from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from api.auth import get_current_user
from repositories.notifications import NotificationRepository

router = APIRouter()


@router.get("/notifications")
async def list_notifications(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    user_id: str = Depends(get_current_user),
) -> dict:
    repo = NotificationRepository(request.app.state.db_pool)
    return {"notifications": await repo.list(user_id, limit=limit)}


@router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    request: Request,
    user_id: str = Depends(get_current_user),
) -> dict:
    repo = NotificationRepository(request.app.state.db_pool)
    notification = await repo.mark_read(user_id, notification_id)
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"notification": notification}
