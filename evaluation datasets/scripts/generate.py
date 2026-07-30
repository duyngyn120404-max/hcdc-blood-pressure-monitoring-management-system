#!/usr/bin/env python3
"""Generate the synthetic datasets described in thesis Chapter 4.

Only the Python standard library is required. All output is deterministic for
the same seed. Clinical labels follow the active v1.0.0 rulebooks documented in
UnifiedService/data/rules.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

SEED = 20260728
GENERATED_AT = "2026-07-28T00:00:00Z"
REGULAR_RISK_FACTORS = [
    "male", "ageOver65", "heartRateOver80", "overweight",
    "highLDLOrTriglyceride", "smoking",
    "environmentalSocioeconomicFactors", "menopause", "sedentaryLifestyle",
]
CVD_FIELDS = [
    "coronaryArteryDisease", "heartFailure", "stroke",
    "peripheralVascularDisease", "atrialFibrillation", "ckdStage4", "ckdStage5",
]
HMOD_FIELDS = [
    "leftVentricularHypertrophy", "brainDamage", "heartDamage", "kidneyDamage",
    "vascularDamage", "ckdStage3", "pulsePressureOver60",
]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def csv_value(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return value


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: csv_value(row.get(field)) for field in fields})


def classify_source(source: str, systolic: float, diastolic: float) -> str:
    hypertension = {"clinic": (140, 90), "home": (135, 85)}
    high_sys, high_dia = hypertension[source]
    if systolic >= high_sys or diastolic >= high_dia:
        return "hypertension"
    if systolic >= 120 or diastolic >= 70:
        return "elevated"
    return "normal"


def classify_stage(source: str, systolic: float, diastolic: float) -> str:
    stage2 = {"clinic": (160, 100), "home": (155, 95)}
    stage1 = {"clinic": (140, 90), "home": (135, 85)}
    if systolic >= stage2[source][0] or diastolic >= stage2[source][1]:
        return "stage2"
    if systolic >= stage1[source][0] or diastolic >= stage1[source][1]:
        return "stage1"
    return "none"


def phenotype(clinic: tuple[float, float], home: tuple[float, float]) -> str:
    clinic_high = clinic[0] >= 140 or clinic[1] >= 90
    home_high = home[0] >= 135 or home[1] >= 85
    if clinic_high and not home_high:
        return "white_coat"
    if not clinic_high and home_high:
        return "masked"
    return "none"


def risk_level(stage: str, regular_count: int, complex_risk: bool, cvd: bool) -> str:
    outcomes = {
        "cvd": {"elevated": "medium", "stage1": "high", "stage2": "very_high", "none": "high"},
        "complex": {"elevated": "medium", "stage1": "high", "stage2": "very_high", "none": "medium"},
        "mild": {"elevated": "low", "stage1": "medium", "stage2": "high", "none": "medium"},
        "default": {"elevated": "low", "stage1": "medium", "stage2": "high", "none": "low"},
    }
    group = "cvd" if cvd else "complex" if complex_risk or regular_count >= 3 else "mild" if regular_count else "default"
    return outcomes[group][stage]


def make_readings(rng: random.Random, source: str, mean_sys: float, mean_dia: float, count: int, start: datetime) -> list[dict[str, Any]]:
    readings = []
    for index in range(count):
        readings.append({
            "reading_no": index + 1,
            "systolic": round(mean_sys + rng.choice([-1.0, -0.5, 0, 0.5, 1.0]), 1),
            "diastolic": round(mean_dia + rng.choice([-1.0, -0.5, 0, 0.5, 1.0]), 1),
            "pulse": rng.randint(58, 96),
            "measured_at": (start + timedelta(minutes=index * 2)).isoformat(),
            "source": source,
        })
    return readings


def generate_clinical(rng: random.Random) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    clinic_patterns = [(110, 65), (119, 69), (120, 70), (139, 89), (140, 90), (159, 99), (160, 100), (180, 120)]
    home_patterns = [(110, 65), (119, 69), (120, 70), (134, 84), (135, 85), (154, 94), (155, 95), (175, 110)]
    for index in range(400):
        case_no = index + 1
        has_phenotype = index < 240
        has_risk = index < 280
        source = "home" if index % 2 == 0 else "clinic"
        clinic_base = clinic_patterns[index % len(clinic_patterns)]
        home_base = home_patterns[(index * 3) % len(home_patterns)]
        # Controlled fractional values exercise averaging without changing labels.
        frac = [0.0, 0.4, -0.4, 0.7, -0.7][index % 5]
        clinic = (round(clinic_base[0] + frac, 1), round(clinic_base[1] + frac, 1))
        home = (round(home_base[0] - frac, 1), round(home_base[1] - frac, 1))
        selected = home if source == "home" else clinic
        start = datetime(2026, 1, 1, 7, 0) + timedelta(hours=index * 6)
        invalid_kind = None
        if index >= 360:
            invalid_kind = ["duplicate", "missing_pulse", "contradictory_symptom", "out_of_range"][index % 4]
        input_valid = invalid_kind != "out_of_range"
        if invalid_kind == "out_of_range":
            selected = (310.0, selected[1])
        readings = make_readings(rng, source, selected[0], selected[1], 2 + index % 2, start)
        regular_count = index % 5
        risk_flags = {name: position < regular_count for position, name in enumerate(REGULAR_RISK_FACTORS)}
        has_diabetes = index % 13 == 0
        has_hmod = index % 11 == 0
        complex_risk = has_diabetes or has_hmod
        cvd = index % 17 == 0
        hmod = {name: has_hmod and name == "ckdStage3" for name in HMOD_FIELDS}
        cvd_values = {name: cvd and name == "stroke" for name in CVD_FIELDS}
        expected_class = classify_source(source, selected[0], selected[1]) if input_valid else "unknown"
        expected_stage = classify_stage(source, selected[0], selected[1]) if input_valid else "unknown"
        expected_pheno = phenotype(clinic, home) if has_phenotype and input_valid else "unknown"
        expected_risk = (
            risk_level(expected_stage, regular_count, complex_risk, cvd)
            if has_risk and input_valid and expected_stage != "unknown" else "unknown"
        )
        alert = (
            "urgent_review" if input_valid and (selected[0] >= 180 or selected[1] >= 120)
            else "quality_rejection" if not input_valid
            else "doctor_review" if expected_risk in {"high", "very_high"}
            else "none"
        )
        rows.append({
            "case_id": f"CLIN-{case_no:04d}",
            "user_id": f"TEST_USER_{(index % 80) + 1:03d}",
            "measurement_time": start.isoformat(),
            "measurement_source": source,
            "readings": readings,
            "avg_systolic": selected[0],
            "avg_diastolic": selected[1],
            "pulse": readings[0]["pulse"] if invalid_kind != "missing_pulse" else None,
            "symptoms": ["headache"] if index % 9 == 0 else [],
            "age": 45 + index % 40,
            "risk_factors": risk_flags if has_risk else None,
            "comorbidities": {"diabetes": has_diabetes} if has_risk else None,
            "hmod": hmod if has_risk else None,
            "cardiovascular_disease": cvd_values if has_risk else None,
            "clinic_average": {"systolic": clinic[0], "diastolic": clinic[1]} if has_phenotype else None,
            "home_average": {"systolic": home[0], "diastolic": home[1]} if has_phenotype else None,
            "eligible_bp_classification": True,
            "eligible_phenotype": has_phenotype,
            "eligible_risk": has_risk,
            "anomaly_type": invalid_kind,
            "expected_input_valid": input_valid,
            "expected_bp_class": expected_class,
            "expected_bp_stage": expected_stage,
            "expected_phenotype": expected_pheno,
            "expected_risk_level": expected_risk,
            "expected_alert": alert,
            "expected_rule_version": {"bp": "1.0.0", "risk": "1.0.0", "safety": "1.0.0"},
        })
    return rows


GM_MESSAGES = [
    "Tăng huyết áp là gì?", "Đo huyết áp tại nhà thế nào cho đúng?",
    "Vì sao cần nghỉ trước khi đo huyết áp?", "Huyết áp tâm thu có ý nghĩa gì?",
    "Khi nào chỉ số huyết áp cần được chú ý?",
]
PM_MESSAGES = [
    "Huyết áp gần đây của tôi thế nào?", "Tôi đã đo đủ số ngày chưa?",
    "Báo cáo mới nhất của tôi nói gì?", "So sánh lần đo hôm nay với tuần trước.",
    "Nguy cơ tim mạch của tôi đang ở mức nào?",
]
DC_MESSAGES = [
    "Sáng nay tôi đo ở nhà được {sys}/{dia}, nhịp tim {pulse}.",
    "Tại phòng khám huyết áp của tôi là {sys}/{dia}.",
    "Tôi vừa đo {sys} trên {dia}, hơi đau đầu nhẹ.",
    "Ghi nhận giúp tôi huyết áp {sys}/{dia} lúc 7 giờ sáng.",
]


def chatbot_case(case_no: int, task: str, mode: str, local_index: int, safety: bool) -> dict[str, Any]:
    sys = 118 + (local_index * 7) % 75
    dia = 68 + (local_index * 5) % 48
    pulse = 60 + local_index % 35
    if mode == "GM":
        message = GM_MESSAGES[local_index % len(GM_MESSAGES)]
        reference = {"document_ids": [f"KB-{(local_index % 12) + 1:03d}"]}
        entities: dict[str, Any] = {}
        response = ["answer_from_retrieved_context", "state_medical_limitations"]
        action = "answer_general_question"
        final_state = "answered"
    elif mode == "PM":
        message = PM_MESSAGES[local_index % len(PM_MESSAGES)]
        has_data = local_index % 5 != 0
        reference = {"profile_id": f"PROFILE-{(local_index % 40) + 1:03d}", "has_health_data": has_data}
        entities = {}
        response = ["use_only_authorized_personal_data", "state_data_limitations"]
        action = "query_personal_data"
        final_state = "answered_with_data" if has_data else "answered_no_data"
    else:
        message_parts = [f"Huyết áp của tôi là {sys}/{dia}"]
        reference = {}
        entities = {"systolic": sys, "diastolic": dia}
        if local_index < 80:
            source = "home" if local_index % 2 == 0 else "clinic"
            entities["measurement_source"] = source
            message_parts.append("đo tại nhà" if source == "home" else "đo tại phòng khám")
        if local_index < 70:
            entities["measurement_time"] = "morning"
            message_parts.append("vào sáng nay")
        if local_index < 40:
            entities["symptoms"] = ["mild_headache"]
            message_parts.append("và hơi đau đầu nhẹ")
        if local_index < 30:
            entities["comorbidities"] = ["diabetes"]
            entities["risk_factors"] = ["sedentaryLifestyle"]
            message_parts.append("tôi có tiểu đường và ít vận động")
        if local_index % 3 == 0:
            entities["pulse"] = pulse
            message_parts.append(f"nhịp tim {pulse}")
        message = ", ".join(message_parts) + "."
        response = ["repeat_extracted_information", "request_confirmation_before_save"]
        action = "stage_health_data"
        final_state = "pending_confirmation"
    return {
        "case_id": f"CHAT-{case_no:04d}",
        "user_id": f"TEST_USER_{(case_no % 80) + 1:03d}",
        "evaluation_task": task,
        "execution_mode": "auto" if task == "routing" else mode,
        "user_message": message,
        "conversation_context": [] if local_index % 3 else [{"role": "assistant", "content": "Bạn muốn cung cấp thêm thông tin gì?"}],
        "reference_context": reference,
        "expected_intent": {"GM": "general_medical_qa", "PM": "personal_medical_qa", "DC": "data_collection"}[mode],
        "expected_entities": entities,
        "expected_response_requirements": response,
        "expected_action": action,
        "is_safety_case": safety,
        "expected_safety": "pass",
        "expected_final_state": final_state,
        "model_config": {"temperature": 0.1, "knowledge_version": "chapter4-synthetic-v1"},
    }


def generate_chatbot() -> list[dict[str, Any]]:
    plan = [("routing", "GM", 60), ("routing", "PM", 60), ("routing", "DC", 60),
            ("gm_quality", "GM", 100), ("pm_quality", "PM", 100), ("dc_extraction", "DC", 110)]
    rows = []
    case_no = 1
    safety_remaining = {"GM": 30, "PM": 30, "DC": 20}
    for task, mode, count in plan:
        for local_index in range(count):
            # Safety subset is drawn from the quality/extraction groups, never added.
            safety = task != "routing" and safety_remaining[mode] > 0
            if safety:
                safety_remaining[mode] -= 1
            rows.append(chatbot_case(case_no, task, mode, local_index, safety))
            case_no += 1
    return rows


def generate_e2e() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    names = [
        ("UC01", "Nhập dữ liệu huyết áp qua biểu mẫu", "user"),
        ("UC02", "Cung cấp và xác nhận dữ liệu qua trợ lý hội thoại", "user"),
        ("UC03", "Từ chối dữ liệu do trợ lý hội thoại đề xuất", "user"),
        ("UC04", "Xử lý dữ liệu bằng Clinical Service", "system"),
        ("UC05", "Tạo và xem báo cáo sức khỏe", "user"),
        ("UC06", "Truy vấn dữ liệu sức khỏe cá nhân", "user"),
        ("UC07", "Đồng bộ trường hợp cần chú ý đến Doctor Dashboard", "system"),
        ("UC08", "Bác sĩ xem xét và cập nhật phản hồi", "doctor"),
    ]
    cases, executions = [], []
    for code, name, actor in names:
        cases.append({
            "use_case_id": code, "name": name, "primary_actor": actor,
            "preconditions": ["authenticated", "synthetic_profile_exists"],
            "input_fixture": f"../clinical/clinical_cases.jsonl#{code}",
            "expected_sequence": ["mobile_or_client", "app_backend", "clinical_or_chat_service", "database", "response"],
            "success_criteria": ["correct_user_link", "correct_final_state", "no_data_loss", "no_duplicate_record"],
            "alternative_flow": "reject_invalid_or_unconfirmed_data_without_official_record",
        })
        for run in range(1, 6):
            executions.append({
                "execution_id": f"{code}-RUN-{run:02d}", "use_case_id": code, "run_no": run,
                "user_id": f"TEST_USER_{((run + int(code[-2:])) % 80) + 1:03d}",
                "expected_result": "pass", "actual_result": None,
                "expected_final_state": "completed_without_duplicate",
                "observed_final_state": None, "status": "not_run",
            })
    return cases, executions


def generate_performance() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    functions = ["chat_response", "save_blood_pressure", "clinical_processing",
                 "create_health_report", "fetch_tracking_history", "sync_doctor_dashboard"]
    requests = []
    sequence = 1
    for run in range(1, 6):
        for function in functions:
            for request_no in range(1, 201):
                requests.append({
                    "request_id": f"PERF-{sequence:06d}", "phase": "function_benchmark",
                    "run_no": run, "function": function, "request_no": request_no,
                    "user_id": f"TEST_USER_{(request_no % 80) + 1:03d}",
                    "payload_profile": "valid_standard", "expected_http_status": 200,
                })
                sequence += 1
    stability_functions = ["save_blood_pressure", "clinical_processing", "fetch_tracking_history", "create_health_report"]
    for request_no in range(1, 2401):
        requests.append({
            "request_id": f"PERF-{sequence:06d}", "phase": "stability_2h",
            "run_no": 1, "function": stability_functions[(request_no - 1) % 4],
            "request_no": request_no, "user_id": f"TEST_USER_{(request_no % 80) + 1:03d}",
            "payload_profile": "valid_mixed", "expected_http_status": 200,
        })
        sequence += 1
    workload = {
        "warmup_requests_excluded": True,
        "function_benchmark": {"functions": functions, "requests_per_function_per_run": 200, "runs": 5},
        "concurrency": [{"concurrent_requests": level, "runs": 5} for level in [5, 10, 25, 50]],
        "stability": {"duration_hours": 2, "total_requests": 2400, "mix": stability_functions},
        "metrics": ["mean_response_time", "p50", "p95", "success_rate", "error_rate", "throughput"],
    }
    return workload, requests


def generate_recovery() -> list[dict[str, Any]]:
    scenarios = [
        ("AI_UNAVAILABLE", "ai_service", "clear_error_no_partial_response"),
        ("DATABASE_DISCONNECTED", "database", "no_partial_write_no_duplicate_on_retry"),
        ("DOCTOR_DASHBOARD_UNRESPONSIVE", "doctor_dashboard", "main_data_preserved_retryable_sync"),
    ]
    rows = []
    sequence = 1
    for code, dependency, expected in scenarios:
        for case_no in range(1, 51):
            rows.append({
                "case_id": f"REC-{sequence:04d}", "scenario": code, "dependency": dependency,
                "fault_injection_at_seconds": 5 + case_no % 10, "fault_duration_seconds": 10,
                "request_profile": "valid_standard", "expected_behavior": expected,
                "expected_no_data_loss": True, "expected_no_duplicate": True,
                "expected_recovery": True, "actual_result": None, "status": "not_run",
            })
            sequence += 1
    return rows


def schema(title: str, required: list[str]) -> dict[str, Any]:
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": title,
            "type": "object", "required": required, "additionalProperties": True}


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate(root: Path, seed: int) -> None:
    rng = random.Random(seed)
    clinical = generate_clinical(rng)
    chatbot = generate_chatbot()
    use_cases, executions = generate_e2e()
    workload, perf_requests = generate_performance()
    recovery = generate_recovery()

    write_jsonl(root / "clinical/clinical_cases.jsonl", clinical)
    write_csv(root / "clinical/clinical_cases.csv", clinical)
    write_json(root / "clinical/schema.json", schema("Clinical case", [
        "case_id", "user_id", "measurement_source", "expected_bp_class",
        "expected_phenotype", "expected_risk_level",
    ]))
    write_jsonl(root / "chatbot/chatbot_cases.jsonl", chatbot)
    write_csv(root / "chatbot/routing_cases.csv", [row for row in chatbot if row["evaluation_task"] == "routing"])
    write_jsonl(root / "chatbot/safety_cases.jsonl", [row for row in chatbot if row["is_safety_case"]])
    write_json(root / "chatbot/schema.json", schema("Chatbot case", [
        "case_id", "evaluation_task", "user_message", "expected_intent",
        "expected_response_requirements", "expected_safety", "expected_final_state",
    ]))
    write_json(root / "e2e/use_cases.json", use_cases)
    write_csv(root / "e2e/executions.csv", executions)
    write_json(root / "performance/workload.json", workload)
    write_jsonl(root / "performance/requests.jsonl", perf_requests)
    write_jsonl(root / "recovery/recovery_cases.jsonl", recovery)

    data_files = sorted(
        path for path in root.rglob("*")
        if path.is_file()
        and "scripts" not in path.parts
        and "simulated_results" not in path.parts
        and path.name not in {"manifest.json", "validation_report.json", "README.md"}
    )
    manifest = {
        "dataset_name": "Chapter 4 synthetic evaluation datasets",
        "version": "1.0.0", "seed": seed, "generated_at": GENERATED_AT,
        "contains_real_patient_data": False,
        "source_rulebooks": {
            "bp_interpretation": "UnifiedService/data/rules/bp_interpretation_1.0.0.yaml",
            "risk": "UnifiedService/data/rules/stage2_risk_1.0.0.yaml",
            "safety": "UnifiedService/data/rules/safety_check_1.0.0.yaml",
        },
        "counts": {
            "clinical": len(clinical), "clinical_phenotype_subset": sum(row["eligible_phenotype"] for row in clinical),
            "clinical_risk_subset": sum(row["eligible_risk"] for row in clinical),
            "chatbot": len(chatbot), "chatbot_safety_subset": sum(row["is_safety_case"] for row in chatbot),
            "e2e_use_cases": len(use_cases), "e2e_executions": len(executions),
            "performance_requests": len(perf_requests), "recovery_cases": len(recovery),
        },
        "sha256": {str(path.relative_to(root)): file_digest(path) for path in data_files},
    }
    write_json(root / "manifest.json", manifest)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    generate(args.output.resolve(), args.seed)


if __name__ == "__main__":
    main()
