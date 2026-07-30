from __future__ import annotations

from datetime import datetime, timezone

from services.ingestion.schema import CurationResult, ExtractionResult, LabelResult


def curate(extraction: ExtractionResult, label: LabelResult) -> CurationResult:
    """Assemble stage1 and stage2 payloads from structured extraction data — no LLM needed."""
    patient_info = extraction.patient_info
    age = patient_info.get("age")
    gender = patient_info.get("gender")
    user_id = patient_info.get("user_id") or patient_info.get("patient_id")

    stage1_payload = [
        {
            "user_id": user_id,
            "source": r.get("source", "HBPM"),
            "day_period": r.get("day_period"),
            "datetime": r.get("datetime"),
            "systolic": r.get("systolic"),
            "diastolic": r.get("diastolic"),
            "position": r.get("position"),
            "rested_minutes": r.get("rested_minutes"),
            "device_type": r.get("device_type"),
            "device_name": r.get("device_name"),
            "device_validated": r.get("device_validated"),
        }
        for r in extraction.bp_readings
    ]

    rf = extraction.risk_factors
    stage2_payload = {
        "patientInfo": {
            "age": age,
            "gender": gender,
        },
        "bp_stage": None,
        "riskFactors": {
            "male": gender == "male",
            "ageOver65": isinstance(age, int) and age >= 65,
            "heartRateOver80": rf.get("heartRateOver80", False),
            "overweight": rf.get("overweight", False),
            "diabetes": rf.get("diabetes", False),
            "highLDLOrTriglyceride": rf.get("highLDLOrTriglyceride", False),
            "familialHypercholesterolemia": rf.get("familialHypercholesterolemia", False),
            "familyHistoryOfHypertension": rf.get("familyHistoryOfHypertension", False),
            "earlyMenopause": rf.get("earlyMenopause", False),
            "smoking": rf.get("smoking", False),
            "environmentalSocioeconomicFactors": rf.get("environmentalSocioeconomicFactors", False),
            "menopause": rf.get("menopause", False),
            "sedentaryLifestyle": rf.get("sedentaryLifestyle", False),
        },
        "hmod": {
            "leftVentricularHypertrophy": extraction.hmod.get("leftVentricularHypertrophy", False),
            "brainDamage": extraction.hmod.get("brainDamage", False),
            "heartDamage": extraction.hmod.get("heartDamage", False),
            "kidneyDamage": extraction.hmod.get("kidneyDamage", False),
            "vascularDamage": extraction.hmod.get("vascularDamage", False),
            "ckdStage3": extraction.hmod.get("ckdStage3", False),
            "pulsePressureOver60": extraction.hmod.get("pulsePressureOver60", False),
        },
        "cardiovascularDisease": {
            "coronaryArteryDisease": extraction.cardiovascular_disease.get("coronaryArteryDisease", False),
            "heartFailure": extraction.cardiovascular_disease.get("heartFailure", False),
            "stroke": extraction.cardiovascular_disease.get("stroke", False),
            "peripheralVascularDisease": extraction.cardiovascular_disease.get("peripheralVascularDisease", False),
            "atrialFibrillation": extraction.cardiovascular_disease.get("atrialFibrillation", False),
            "ckdStage4": extraction.cardiovascular_disease.get("ckdStage4", False),
            "ckdStage5": extraction.cardiovascular_disease.get("ckdStage5", False),
        },
    }

    return CurationResult(
        stage1_payload=stage1_payload,
        stage2_payload=stage2_payload,
        metadata={
            "label": {
                "status": label.status,
                "reason": label.reason,
            },
            "symptoms": extraction.symptoms,
            "signals": extraction.signals,
            "ingested_at": datetime.now(timezone.utc).isoformat(),
            "raw_message": extraction.raw_message,
        },
    )
