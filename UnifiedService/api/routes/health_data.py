from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from api.auth import get_current_user
from models.clinic.health_data import (
    MeasurementSessionResponse,
    RiskProfileRequest,
    RiskProfileResponse,
    SaveMeasurementSessionRequest,
)
from repositories.health_data import MeasurementSessionRepository
from repositories.notifications import NotificationRepository

router = APIRouter()


def _repo(request: Request) -> MeasurementSessionRepository:
    return MeasurementSessionRepository(request.app.state.db_pool)


@router.get(
    "/health-data/measurement-sessions",
    response_model=list[MeasurementSessionResponse],
)
async def list_measurement_sessions(
    from_date: str | None = Query(default=None, alias="fromDate"),
    to_date: str | None = Query(default=None, alias="toDate"),
    user_id: str = Depends(get_current_user),
    repo: MeasurementSessionRepository = Depends(_repo),
) -> list[dict]:
    return await repo.list_sessions(user_id, from_date=from_date, to_date=to_date)


@router.get(
    "/health-data/measurement-sessions/{session_id}",
    response_model=MeasurementSessionResponse,
)
async def get_measurement_session(
    session_id: str,
    user_id: str = Depends(get_current_user),
    repo: MeasurementSessionRepository = Depends(_repo),
) -> dict:
    session = await repo.get_session(user_id, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Measurement session not found")
    return session


@router.post(
    "/health-data/measurement-sessions",
    response_model=MeasurementSessionResponse,
)
async def create_measurement_session(
    body: SaveMeasurementSessionRequest,
    user_id: str = Depends(get_current_user),
    repo: MeasurementSessionRepository = Depends(_repo),
) -> dict:
    session = await repo.create_session(
        user_id,
        {
            "measured_at": body.measured_at,
            "source": body.source,
            "position": body.position,
            "rested_minutes": body.rested_minutes,
            "device_type": body.device_type,
            "device_name": body.device_name,
            "device_validated": body.device_validated,
            "readings": [reading.model_dump() for reading in body.readings],
        },
        status="accepted",
    )
    notification_repo = NotificationRepository(repo._db)
    summary = await notification_repo.hbpm_protocol_summary(user_id)
    await notification_repo.create(
        user_id,
        type="protocol_check",
        title=summary["title"],
        body=summary["body"],
        severity=summary["severity"],
        source="measurement_session",
        metadata={
            **summary,
            "measurementSessionId": session.get("id"),
        },
    )
    return session


@router.patch(
    "/health-data/measurement-sessions/{session_id}",
    response_model=MeasurementSessionResponse,
)
async def update_measurement_session(
    session_id: str,
    body: SaveMeasurementSessionRequest,
    user_id: str = Depends(get_current_user),
    repo: MeasurementSessionRepository = Depends(_repo),
) -> dict:
    session = await repo.update_session(
        user_id,
        session_id,
        {
            "source": body.source,
            "position": body.position,
            "rested_minutes": body.rested_minutes,
            "device_type": body.device_type,
            "device_name": body.device_name,
            "device_validated": body.device_validated,
            "readings": [reading.model_dump() for reading in body.readings],
        },
    )
    if not session:
        raise HTTPException(status_code=404, detail="Measurement session not found")
    notification_repo = NotificationRepository(repo._db)
    summary = await notification_repo.hbpm_protocol_summary(user_id)
    await notification_repo.create(
        user_id,
        type="protocol_check",
        title=summary["title"],
        body=summary["body"],
        severity=summary["severity"],
        source="measurement_session",
        metadata={
            **summary,
            "measurementSessionId": session.get("id"),
        },
    )
    return session


@router.delete("/health-data/measurement-sessions/{session_id}")
async def delete_measurement_session(
    session_id: str,
    user_id: str = Depends(get_current_user),
    repo: MeasurementSessionRepository = Depends(_repo),
) -> dict[str, bool]:
    deleted = await repo.delete_session(user_id, session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Measurement session not found")
    return {"deleted": True}


@router.get("/health-data/risk-profile", response_model=RiskProfileResponse)
async def get_risk_profile(
    user_id: str = Depends(get_current_user),
    repo: MeasurementSessionRepository = Depends(_repo),
) -> dict:
    return await repo.get_risk_profile(user_id)


@router.put("/health-data/risk-profile", response_model=RiskProfileResponse)
async def save_risk_profile(
    body: RiskProfileRequest,
    user_id: str = Depends(get_current_user),
    repo: MeasurementSessionRepository = Depends(_repo),
) -> dict:
    return await repo.save_risk_profile(
        user_id,
        risk_factors=body.risk_factors,
        hmod_items=body.hmod_items,
        cardiovascular_diseases=body.cardiovascular_diseases,
    )
