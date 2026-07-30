"""Ingestion service — orchestrates the ingestion pipeline + persistence."""
from __future__ import annotations

from observability import aspan
from models.ingestion import IngestResponse, InsertedRecords, ReviewResponse, SafetyInfo
from models.clinic.ingestion import PendingHealthDataAction
from repositories import IngestionRepository
from services.ingestion import run_ingestion_pipeline


def _confirmation_details(stage1_payload: list[dict]) -> list[dict[str, str]]:
    details = [
        {
            "label": f"Lần đo {index}",
            "value": f"{reading['systolic']}/{reading['diastolic']} mmHg",
        }
        for index, reading in enumerate(stage1_payload, start=1)
    ]
    if not stage1_payload:
        return details

    reading = stage1_payload[0]
    source_labels = {
        "HBPM": "Tại nhà",
        "OBPM": "Phòng khám",
        "ABPM": "Theo dõi 24 giờ",
    }
    position_labels = {
        "sitting": "Ngồi",
        "standing": "Đứng",
        "lying": "Nằm",
    }
    device_type_labels = {
        "upper_arm": "Máy đo bắp tay",
        "wrist": "Máy đo cổ tay",
    }
    metadata = [
        ("Thời gian đo", reading.get("datetime")),
        ("Buổi đo", reading.get("day_period")),
        ("Nơi đo", source_labels.get(reading.get("source"), reading.get("source"))),
        ("Tư thế", position_labels.get(reading.get("position"), reading.get("position"))),
        (
            "Thời gian nghỉ",
            f"{reading['rested_minutes']:g} phút"
            if reading.get("rested_minutes") is not None
            else None,
        ),
        (
            "Thiết bị",
            device_type_labels.get(reading.get("device_type"), reading.get("device_type")),
        ),
        ("Tên thiết bị", reading.get("device_name")),
        (
            "Đã kiểm định",
            "Có" if reading.get("device_validated") is True else "Không",
        ),
    ]
    details.extend(
        {"label": label, "value": str(value)}
        for label, value in metadata
        if value is not None
    )
    return details


class IngestionService:
    def __init__(self, repo: IngestionRepository) -> None:
        self._repo = repo

    async def ingest(self, user_id: str, message: str, llm, conversation_id: str | None = None, history: list[dict] | None = None) -> IngestResponse:
        async with aspan(
            "ingestion.ingest",
            as_type="chain",
            input={"user_id": user_id, "message": message, "conversation_id": conversation_id},
            metadata={"user_id": user_id},
        ) as root:
            result = await run_ingestion_pipeline(message, llm, user_id=user_id, db=self._repo._db, conversation_id=conversation_id, history=history)

            if result.needs_clarification:
                return IngestResponse(
                    status="needs_clarification",
                    needs_clarification=True,
                    clarification_questions=result.clarification.questions,
                    extraction={
                        "bp_readings": result.extraction.bp_readings,
                        "patient_info": result.extraction.patient_info,
                        "reading_quality": result.extraction.reading_quality,
                    },
                    safety=SafetyInfo(
                        is_valid=result.safety.is_valid if result.safety else True,
                        flags=result.safety.flags if result.safety else [],
                    ) if result.safety else None,
                )

            status = result.label.status
            stage1_payload = result.curation.stage1_payload
            stage2_payload = result.curation.stage2_payload
            metadata = result.curation.metadata

            persist_payload = {
                "stage1_payload": stage1_payload,
                "stage2_payload": stage2_payload,
                **metadata,
            }
            proposal_payload = {
                "payload": persist_payload,
                "record_status": status,
            }
            async with aspan(
                "ingestion.propose",
                input={
                    "user_id": user_id,
                    "stage1_payload": stage1_payload,
                    "stage2_payload": stage2_payload,
                },
            ) as s:
                if conversation_id:
                    action_id = await self._repo.create_confirmation_action(
                        user_id,
                        conversation_id,
                        proposal_payload,
                    )
                    inserted = InsertedRecords()
                    s.update(output={"action_id": action_id})
                else:
                    action_id = None
                    inserted = InsertedRecords(
                        **await self._repo.insert_from_payload(
                            user_id,
                            persist_payload,
                            status,
                        )
                    )
                    s.update(output=inserted.model_dump())

            root.update(output={
                "stage1_payload": stage1_payload,
                "stage2_payload": stage2_payload,
                "is_valid": result.safety.is_valid,
                "status": status,
            })

        return IngestResponse(
            status="pending" if action_id else status,
            inserted=inserted,
            extraction={
                "bp_readings": result.extraction.bp_readings,
                "patient_info": result.extraction.patient_info,
                "risk_factors": result.extraction.risk_factors,
                "hmod": result.extraction.hmod,
                "cardiovascular_disease": result.extraction.cardiovascular_disease,
                "symptoms": result.extraction.symptoms,
            },
            safety=SafetyInfo(
                is_valid=result.safety.is_valid,
                flags=result.safety.flags,
            ),
            stage1_payload=stage1_payload,
            stage2_payload=stage2_payload,
            pending_action=PendingHealthDataAction(
                id=action_id,
                summary=f"Xác nhận lưu {len(stage1_payload)} lần đo huyết áp",
                details=_confirmation_details(stage1_payload),
            ) if action_id else None,
        )

    async def review(self, table: str, record_id: str, decision: str) -> ReviewResponse | None:
        updated = await self._repo.update_status(table, record_id, decision)
        if not updated:
            return None
        return ReviewResponse(status=decision, table=table, record_id=record_id)
