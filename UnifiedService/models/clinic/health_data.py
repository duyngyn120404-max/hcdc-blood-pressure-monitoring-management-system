from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SaveBpReadingRequest(BaseModel):
    systolic: int
    diastolic: int


class BpReadingResponse(SaveBpReadingRequest):
    id: str | None = None
    order: int


class SaveMeasurementSessionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    measured_at: str = Field(alias="measuredAt")
    source: str
    position: str
    rested_minutes: float | None = Field(default=None, alias="restedMinutes")
    device_type: str = Field(alias="deviceType")
    device_name: str | None = Field(default=None, alias="deviceName")
    device_validated: bool = Field(alias="deviceValidated")
    readings: list[SaveBpReadingRequest]


class MeasurementSessionResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    measured_at: str = Field(alias="measuredAt")
    measured_date: str = Field(alias="measuredDate")
    day_period: str = Field(alias="dayPeriod")
    source: str | None = None
    position: str | None = None
    rested_minutes: float | None = Field(default=None, alias="restedMinutes")
    device_type: str | None = Field(default=None, alias="deviceType")
    device_name: str | None = Field(default=None, alias="deviceName")
    device_validated: bool | None = Field(default=None, alias="deviceValidated")
    readings: list[BpReadingResponse]


class RiskProfileRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    risk_factors: list[str] = Field(default_factory=list, alias="riskFactors")
    hmod_items: list[str] = Field(default_factory=list, alias="hmodItems")
    cardiovascular_diseases: list[str] = Field(default_factory=list, alias="cardiovascularDiseases")


class RiskProfileResponse(RiskProfileRequest):
    warnings: list[str] | None = None
