from __future__ import annotations

from typing import TYPE_CHECKING, Any

from observability import aspan
from services.ingestion.data_curation.curator import curate
from services.ingestion.entity_extraction.clarification import build_clarification, build_validity_clarification
from services.ingestion.entity_extraction.completeness import check_reading_completeness
from services.ingestion.entity_extraction.extractor import extract
from services.ingestion.labeling.labeler import label
from services.ingestion.merger import merge, state_to_extraction
from services.ingestion.safety_check.checker import check
from services.ingestion.schema import IngestionResult
from services.ingestion.state_store import clear_state, load_state, save_state

if TYPE_CHECKING:
    from integrations.clinic_llms.vllm import VLLMClient

MAX_CLARIFICATION_ATTEMPTS = 3


async def run_ingestion_pipeline(
    message: str,
    llm: "VLLMClient",
    user_id: str,
    db: Any,
    conversation_id: str | None = None,
    history: list[dict] | None = None,
) -> IngestionResult:
    """
    Orchestrate the full ingestion flow for a raw patient message:

      1. entity_extraction  — extract BP readings, patient profile, risk factors, symptoms
      2. state merge        — merge partial extraction with accumulated session state
      3. safety_check       — validate BP readings (physiologically impossible values)
      4. labeling           — accepted if complete, pending if incomplete
      5. data_curation      — assemble stage1_payload and stage2_payload for the pipeline
    """
    async with aspan(
        "ingest.pipeline",
        as_type="chain",
        input={"message": message, "user_id": user_id, "conversation_id": conversation_id},
    ) as root:
        accumulated = await load_state(db, conversation_id) if conversation_id else None
        in_clarification = bool((accumulated or {}).get("_clarification_attempts"))

        async with aspan(
            "ingest.entity_extraction",
            as_type="span",
            input={"message": message},
        ) as s:
            partial = await extract(message, llm, history=history if in_clarification else None)
            s.update(output={
                "bp_readings": partial.bp_readings,
                "patient_info": partial.patient_info,
                "risk_factors": partial.risk_factors,
                "hmod": partial.hmod,
                "cardiovascular_disease": partial.cardiovascular_disease,
                "symptoms": partial.symptoms,
                "signals": partial.signals,
                "reading_quality": partial.reading_quality,
            })

        async with aspan(
            "ingest.state_merge",
            as_type="span",
            input={"conversation_id": conversation_id},
        ) as s:
            merged_state = merge(accumulated, partial)
            extraction = state_to_extraction(merged_state)
            extraction.reading_quality = check_reading_completeness(extraction.bp_readings)

            attempts = (accumulated or {}).get("_clarification_attempts", {"completeness": 0, "validity": 0})
            clarification = build_clarification(extraction.reading_quality)

            if clarification is not None and attempts["completeness"] < MAX_CLARIFICATION_ATTEMPTS:
                merged_state["_clarification_attempts"] = {**attempts, "completeness": attempts["completeness"] + 1}
                if conversation_id:
                    await save_state(db, conversation_id, merged_state)
                s.update(output={"needs_clarification": True, "type": "completeness", "questions": clarification.questions})
                return IngestionResult(
                    extraction=extraction,
                    safety=None,
                    label=None,
                    curation=None,
                    needs_clarification=True,
                    clarification=clarification,
                )

            merged_state.pop("_clarification_attempts", None)
            if conversation_id:
                await save_state(db, conversation_id, merged_state)
            s.update(output={
                "was_accumulated": accumulated is not None,
                "bp_readings_total": len(extraction.bp_readings),
            })

        async with aspan(
            "ingest.safety_check",
            as_type="span",
            input={"bp_readings": extraction.bp_readings},
        ) as s:
            safety = check(extraction)
            s.update(output={"is_valid": safety.is_valid, "flags": safety.flags})

            validity_clarification = build_validity_clarification(safety)
            if validity_clarification is not None and attempts["validity"] < MAX_CLARIFICATION_ATTEMPTS:
                invalid = set(safety.invalid_indices)
                merged_state["bp_readings"] = [
                    r for i, r in enumerate(merged_state["bp_readings"])
                    if i not in invalid
                ]
                merged_state["_clarification_attempts"] = {**attempts, "validity": attempts["validity"] + 1}
                if conversation_id:
                    await save_state(db, conversation_id, merged_state)
                s.update(output={"needs_clarification": True, "type": "validity"})
                return IngestionResult(
                    extraction=extraction,
                    safety=safety,
                    label=None,
                    curation=None,
                    needs_clarification=True,
                    clarification=validity_clarification,
                )

        async with aspan(
            "ingest.labeling",
            as_type="span",
            input={"reading_quality": extraction.reading_quality},
        ) as s:
            label_result = label(extraction.reading_quality)
            s.update(output={"status": label_result.status, "reason": label_result.reason})

        async with aspan(
            "ingest.data_curation",
            as_type="span",
            input={
                "bp_readings": extraction.bp_readings,
                "patient_info": extraction.patient_info,
                "risk_factors": extraction.risk_factors,
                "hmod": extraction.hmod,
                "cardiovascular_disease": extraction.cardiovascular_disease,
                "label": label_result.status,
            },
        ) as s:
            curation = curate(extraction, label_result)
            s.update(output={
                "stage1_payload": curation.stage1_payload,
                "stage2_payload": curation.stage2_payload,
            })

        root.update(output={
            "stage1_payload": curation.stage1_payload,
            "stage2_payload": curation.stage2_payload,
            "is_valid": safety.is_valid,
            "status": label_result.status,
        })

        if conversation_id:
            await clear_state(db, conversation_id)

    return IngestionResult(
        extraction=extraction,
        safety=safety,
        label=label_result,
        curation=curation,
    )
