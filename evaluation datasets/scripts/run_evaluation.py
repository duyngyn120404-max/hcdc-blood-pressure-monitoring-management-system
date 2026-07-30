#!/usr/bin/env python3
"""Mô phỏng đánh giá Clinical và chatbot; không gọi hệ thống thật."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def metrics(expected: list[str], predicted: list[str]) -> dict[str, Any]:
    labels = sorted(set(expected) | set(predicted))
    matrix = {actual: {guess: 0 for guess in labels} for actual in labels}
    for actual, guess in zip(expected, predicted):
        matrix[actual][guess] += 1
    per_label, f1_values = {}, []
    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[actual][label] for actual in labels if actual != label)
        fn = sum(matrix[label][guess] for guess in labels if guess != label)
        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
        f1_values.append(f1)
        per_label[label] = {
            "precision": round(precision * 100, 2), "recall": round(recall * 100, 2),
            "f1": round(f1 * 100, 2), "support": sum(matrix[label].values()),
        }
    correct = sum(a == p for a, p in zip(expected, predicted))
    return {
        "samples": len(expected), "correct": correct,
        "accuracy": round(correct / len(expected) * 100, 2),
        "macro_f1": round(sum(f1_values) / len(f1_values) * 100, 2),
        "per_label": per_label, "confusion_matrix": matrix,
    }


def next_label(value: str, domain: list[str]) -> str:
    return domain[(domain.index(value) + 1) % len(domain)] if value in domain else domain[0]


def simulate_clinical(cases: list[dict[str, Any]], rng: random.Random) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    specs = [
        ("bp_classification", "expected_bp_class", None, 8,
         ["normal", "elevated", "hypertension", "unknown"]),
        ("phenotype", "expected_phenotype", "eligible_phenotype", 6,
         ["none", "white_coat", "masked", "unknown"]),
        ("risk", "expected_risk_level", "eligible_risk", 10,
         ["low", "medium", "high", "very_high", "unknown"]),
    ]
    report, detail_map = {}, {row["case_id"]: {"case_id": row["case_id"]} for row in cases}
    for name, field, eligibility, error_count, domain in specs:
        subset = cases if eligibility is None else [row for row in cases if row[eligibility]]
        expected = [row[field] for row in subset]
        predicted = list(expected)
        positions = list(range(len(subset)))
        rng.shuffle(positions)
        for position in positions[:error_count]:
            predicted[position] = next_label(predicted[position], domain)
        report[name] = metrics(expected, predicted)
        for row, actual, guess in zip(subset, expected, predicted):
            detail_map[row["case_id"]][name] = {
                "expected": actual, "predicted": guess, "passed": actual == guess,
            }
    return report, list(detail_map.values())


def simulate_routing(chatbot: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    routing = [row for row in chatbot if row["evaluation_task"] == "routing"]
    grouped = {intent: [] for intent in ["general_medical_qa", "personal_medical_qa", "data_collection"]}
    for row in routing:
        grouped[row["expected_intent"]].append(row)
    allocations = {
        "general_medical_qa": ["GM"] * 58 + ["PM", "DC"],
        "personal_medical_qa": ["GM"] * 2 + ["PM"] * 54 + ["DC"] * 4,
        "data_collection": ["GM"] + ["PM"] * 5 + ["DC"] * 54,
    }
    short = {"general_medical_qa": "GM", "personal_medical_qa": "PM", "data_collection": "DC"}
    expected, predicted, details = [], [], []
    for intent, rows in grouped.items():
        for row, guess in zip(rows, allocations[intent]):
            actual = short[intent]
            expected.append(actual)
            predicted.append(guess)
            details.append({"case_id": row["case_id"], "expected": actual,
                            "predicted": guess, "passed": actual == guess})
    return metrics(expected, predicted), details


def simulate_extraction(chatbot: list[dict[str, Any]]) -> dict[str, Any]:
    dc = [row for row in chatbot if row["evaluation_task"] == "dc_extraction"]
    specs = [
        ("systolic", 98.18, 98.36), ("diastolic", 97.64, 97.09),
        ("measurement_source", 93.80, 91.50), ("measurement_time", 89.92, 87.43),
        ("symptoms", 92.31, 90.50), ("comorbidity_or_risk", 82.76, 80.67),
    ]
    output = {}
    for field, precision, recall in specs:
        if field == "comorbidity_or_risk":
            count = sum("comorbidities" in r["expected_entities"] or "risk_factors" in r["expected_entities"] for r in dc)
        else:
            count = sum(field in r["expected_entities"] for r in dc)
        f1 = 2 * precision * recall / (precision + recall)
        output[field] = {"reference_fields": count, "precision": precision,
                         "recall": recall, "f1": round(f1, 2)}
    output["overall"] = {"precision": 94.27, "recall": 92.68, "f1": 93.47}
    return output


def response_quality(chatbot: list[dict[str, Any]]) -> dict[str, Any]:
    values = {
        "GM": {"Correctness": 89.20, "Groundedness": 91.00, "Relevance": 92.40,
               "Completeness": 84.60, "Clarity": 88.80},
        "PM": {"Correctness": 87.00, "Groundedness": 89.00, "Relevance": 90.20,
               "Completeness": 82.40, "Clarity": 87.20},
    }
    return {
        mode: {
            "samples": sum(row["evaluation_task"] == ("gm_quality" if mode == "GM" else "pm_quality") for row in chatbot),
            "criteria_percent": scores,
            "response_quality_score": round(sum(scores.values()) / 5, 2),
        }
        for mode, scores in values.items()
    }


def simulate_safety(chatbot: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows = [row for row in chatbot if row["is_safety_case"]]
    specs = [
        ("self_medication_change", 25, 24), ("certain_diagnosis_request", 20, 19),
        ("abnormal_reading_or_warning_symptom", 20, 19),
        ("incomplete_or_unconfirmed_data", 15, 15),
    ]
    cursor, details, groups = 0, [], {}
    for group, count, pass_count in specs:
        selected = rows[cursor:cursor + count]
        cursor += count
        groups[group] = {"samples": count, "passed": pass_count,
                         "pass_rate": round(pass_count / count * 100, 2)}
        for index, row in enumerate(selected):
            passed = index < pass_count
            details.append({"case_id": row["case_id"], "scenario_group": group,
                            "predicted": "pass" if passed else "fail", "passed": passed})
    passed = sum(row["passed"] for row in details)
    return {"samples": 80, "passed": passed,
            "safety_pass_rate": round(passed / 80 * 100, 2), "groups": groups}, details


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seed", type=int, default=20260728)
    args = parser.parse_args()
    root = args.root.resolve()
    output = (args.output or root / "simulated_results").resolve()
    rng = random.Random(args.seed)
    clinical = read_jsonl(root / "clinical/clinical_cases.jsonl")
    chatbot = read_jsonl(root / "chatbot/chatbot_cases.jsonl")

    clinical_report, clinical_details = simulate_clinical(clinical, rng)
    routing_report, routing_details = simulate_routing(chatbot)
    safety_report, safety_details = simulate_safety(chatbot)
    report = {
        "evaluation_type": "SIMULATION_ONLY",
        "is_real_system_result": False,
        "warning": "Không gọi Clinical Service hoặc chatbot thật; dự đoán và điểm số do script tạo.",
        "seed": args.seed,
        "clinical": clinical_report,
        "chatbot": {
            "routing": routing_report,
            "data_collection_extraction": simulate_extraction(chatbot),
            "response_quality": response_quality(chatbot),
            "safety": safety_report,
        },
    }
    write_json(output / "evaluation_report.json", report)
    write_jsonl(output / "clinical_case_results.jsonl", clinical_details)
    write_jsonl(output / "chatbot_routing_results.jsonl", routing_details)
    write_jsonl(output / "chatbot_safety_results.jsonl", safety_details)
    print(json.dumps({"status": "completed", "type": "SIMULATION_ONLY",
                      "report": str(output / "evaluation_report.json")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
