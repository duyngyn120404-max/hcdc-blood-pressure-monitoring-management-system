#!/usr/bin/env python3
"""Validate counts, identifiers, subset rules, labels, and file digests."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def check(condition: bool, name: str, failures: list[str], checks: list[str]) -> None:
    (checks if condition else failures).append(name)


def main() -> int:
    failures: list[str] = []
    checks: list[str] = []
    clinical = read_jsonl(ROOT / "clinical/clinical_cases.jsonl")
    chatbot = read_jsonl(ROOT / "chatbot/chatbot_cases.jsonl")
    safety = read_jsonl(ROOT / "chatbot/safety_cases.jsonl")
    recovery = read_jsonl(ROOT / "recovery/recovery_cases.jsonl")
    perf = read_jsonl(ROOT / "performance/requests.jsonl")
    use_cases = json.loads((ROOT / "e2e/use_cases.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    with (ROOT / "e2e/executions.csv").open(encoding="utf-8") as handle:
        executions = list(csv.DictReader(handle))

    check(len(clinical) == 400, "clinical count = 400", failures, checks)
    check(sum(row["eligible_phenotype"] for row in clinical) == 240, "phenotype subset = 240", failures, checks)
    check(sum(row["eligible_risk"] for row in clinical) == 280, "risk subset = 280", failures, checks)
    check(len({row["case_id"] for row in clinical}) == 400, "clinical IDs unique", failures, checks)
    check(all(row["expected_phenotype"] == "unknown" for row in clinical if not row["eligible_phenotype"]),
          "ineligible phenotype labels are unknown", failures, checks)
    check(all(row["expected_risk_level"] == "unknown" for row in clinical if not row["eligible_risk"]),
          "ineligible risk labels are unknown", failures, checks)

    task_counts = Counter(row["evaluation_task"] for row in chatbot)
    routing_modes = Counter(row["expected_intent"] for row in chatbot if row["evaluation_task"] == "routing")
    check(len(chatbot) == 490, "chatbot count = 490", failures, checks)
    check(task_counts == {"routing": 180, "gm_quality": 100, "pm_quality": 100, "dc_extraction": 110},
          "chatbot task distribution", failures, checks)
    check(set(routing_modes.values()) == {60} and len(routing_modes) == 3, "routing labels = 60 each", failures, checks)
    check(len(safety) == 80 and sum(row["is_safety_case"] for row in chatbot) == 80,
          "safety subset = 80", failures, checks)
    check(len({row["case_id"] for row in chatbot}) == 490, "chatbot IDs unique", failures, checks)
    dc_rows = [row for row in chatbot if row["evaluation_task"] == "dc_extraction"]
    check(sum("systolic" in row["expected_entities"] for row in dc_rows) == 110,
          "DC systolic fields = 110", failures, checks)
    check(sum("diastolic" in row["expected_entities"] for row in dc_rows) == 110,
          "DC diastolic fields = 110", failures, checks)
    check(sum("measurement_source" in row["expected_entities"] for row in dc_rows) == 80,
          "DC source fields = 80", failures, checks)
    check(sum("measurement_time" in row["expected_entities"] for row in dc_rows) == 70,
          "DC time fields = 70", failures, checks)
    check(sum("symptoms" in row["expected_entities"] for row in dc_rows) == 40,
          "DC symptom fields = 40", failures, checks)
    check(sum(
        "comorbidities" in row["expected_entities"] or "risk_factors" in row["expected_entities"]
        for row in dc_rows
    ) == 30, "DC comorbidity/risk fields = 30", failures, checks)

    check(len(use_cases) == 8, "E2E use cases = 8", failures, checks)
    check(len(executions) == 40, "E2E executions = 40", failures, checks)
    check(Counter(row["use_case_id"] for row in executions) == {f"UC{i:02d}": 5 for i in range(1, 9)},
          "E2E executions = 5 per use case", failures, checks)
    check(len(perf) == 8400, "performance requests = 8,400", failures, checks)
    check(Counter(row["phase"] for row in perf) == {"function_benchmark": 6000, "stability_2h": 2400},
          "performance phase distribution", failures, checks)
    check(len(recovery) == 150, "recovery cases = 150", failures, checks)
    check(set(Counter(row["scenario"] for row in recovery).values()) == {50},
          "recovery scenarios = 50 each", failures, checks)

    digest_ok = True
    for relative, expected in manifest["sha256"].items():
        actual = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
        digest_ok = digest_ok and actual == expected
    check(digest_ok, "manifest SHA-256 digests", failures, checks)

    report = {
        "status": "pass" if not failures else "fail",
        "checks_passed": len(checks), "checks_failed": len(failures),
        "passed": checks, "failures": failures,
        "summary": manifest["counts"],
    }
    (ROOT / "validation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
