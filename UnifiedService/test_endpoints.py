"""Quick smoke-test for all endpoints.

Usage:
    python test_endpoints.py [jwt_token] [base_url]

    jwt_token  : Supabase JWT — defaults to the constant below
    base_url   : default http://localhost:8001

Examples:
    python test_endpoints.py
    python test_endpoints.py eyJhbGci...
    python test_endpoints.py eyJhbGci... http://my-server:8000

Sections:
- System    : health check, auth rejection
- Chat      : conversations (create/list/get/update), messages (3 intents), delete
- Clinic    : generate_healthcare_report (THA case, normal case, DB-only case)
- Ingestion : ingest message, review pending records
"""
from __future__ import annotations

import json
import sys
import httpx

# ---------------------------------------------------------------------------
# Config — override via CLI args
# ---------------------------------------------------------------------------
_DEFAULT_JWT = "eyJhbGciOiJFUzI1NiIsImtpZCI6ImE0MDliYzY4LTcxMmEtNDMxYy05MGFlLTcyMTYxNmZjNDg4MyIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJodHRwczovL2RsbXl4dWd0Z3B5c29jdmVidWRnLnN1cGFiYXNlLmNvL2F1dGgvdjEiLCJzdWIiOiJmYjk4YzFkMy1hZThjLTQyYmMtYjMyOC02OGZhODkzZjgwZjMiLCJhdWQiOiJhdXRoZW50aWNhdGVkIiwiZXhwIjoxNzc3MzE4MTM4LCJpYXQiOjE3NzczMTQ1MzgsImVtYWlsIjoiZHV5bmd5bjEyMDQuMDRAZ21haWwuY29tIiwicGhvbmUiOiIiLCJhcHBfbWV0YWRhdGEiOnsicHJvdmlkZXIiOiJlbWFpbCIsInByb3ZpZGVycyI6WyJlbWFpbCJdfSwidXNlcl9tZXRhZGF0YSI6eyJlbWFpbF92ZXJpZmllZCI6dHJ1ZX0sInJvbGUiOiJhdXRoZW50aWNhdGVkIiwiYWFsIjoiYWFsMSIsImFtciI6W3sibWV0aG9kIjoicGFzc3dvcmQiLCJ0aW1lc3RhbXAiOjE3NzcyMjA5NDN9XSwic2Vzc2lvbl9pZCI6IjY3OWE5OTdjLWVlMzYtNGNhYi1hYmEzLTQ5MWI2MzlmYWZiNSIsImlzX2Fub255bW91cyI6ZmFsc2V9.DSaLBdQ3bQO3CW-tOrEvCeSrlPSO8cAXq5BuxB8pe1L116MwimCtMLW6bcucQoQtZuzjE4SqWGfVVLJQEP-44w"
_DEFAULT_BASE_URL = "http://localhost:8001"

# sub (UUID) decoded from the default JWT above
_USER_UUID = "fb98c1d3-ae8c-42bc-b328-68fa893f80f3"

JWT_TOKEN = sys.argv[1] if len(sys.argv) > 1 else _DEFAULT_JWT
BASE_URL  = sys.argv[2] if len(sys.argv) > 2 else _DEFAULT_BASE_URL

state: dict = {}

GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
RESET  = "\033[0m"
BOLD   = "\033[1m"


def ok(label: str, data=None):
    print(f"  {GREEN}✓{RESET} {label}")
    if data is not None:
        preview = json.dumps(data, ensure_ascii=False, default=str)
        print(f"    {YELLOW}{preview[:200]}{'…' if len(preview) > 200 else ''}{RESET}")


def fail(label: str, resp: httpx.Response):
    print(f"  {RED}✗{RESET} {label}")
    print(f"    status={resp.status_code}  body={resp.text[:300]}")


def section(title: str):
    print(f"\n{BOLD}{'─'*60}{RESET}")
    print(f"{BOLD}  {title}{RESET}")
    print(f"{BOLD}{'─'*60}{RESET}")


# ── test functions ─────────────────────────────────────────────────────────────

def test_health(c: httpx.Client):
    section("Health")
    r = c.get("/health")
    if r.status_code == 200:
        ok("GET /health", r.json())
    else:
        fail("GET /health", r)


def test_auth_rejected(_: httpx.Client):
    section("Auth — Reject missing token")
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as anon:
        r = anon.get("/api/v1/conversations")
        if r.status_code == 401:
            ok("GET /conversations without token → 401", r.json())
        else:
            fail(f"Expected 401, got {r.status_code}", r)


def test_conversations(c: httpx.Client):
    section("Chat — Conversations")

    r = c.post("/api/v1/conversations", json={"title": "Smoke test conv"})
    if r.status_code in (200, 201):
        state["conv_id"] = r.json().get("id") or r.json().get("conversation_id")
        ok("POST /api/v1/conversations", r.json())
    else:
        fail("POST /api/v1/conversations", r)
        return

    conv_id = state["conv_id"]

    r = c.get("/api/v1/conversations")
    if r.status_code == 200:
        ok("GET /api/v1/conversations", {"count": len(r.json()) if isinstance(r.json(), list) else "?"})
    else:
        fail("GET /api/v1/conversations", r)

    r = c.get(f"/api/v1/conversations/{conv_id}")
    if r.status_code == 200:
        ok(f"GET /api/v1/conversations/{conv_id}", r.json())
    else:
        fail(f"GET /api/v1/conversations/{conv_id}", r)

    r = c.patch(f"/api/v1/conversations/{conv_id}", json={"title": "Updated title"})
    if r.status_code == 200:
        ok(f"PATCH /api/v1/conversations/{conv_id}", r.json())
    else:
        fail(f"PATCH /api/v1/conversations/{conv_id}", r)


def test_messages(c: httpx.Client):
    section("Chat — Messages (3 intents)")
    conv_id = state.get("conv_id")
    if not conv_id:
        print(f"  {YELLOW}⚠ skipped — no conversation_id in state{RESET}")
        return

    cases = [
        ("PersonalMedicalQA",  "Huyết áp của tôi có ổn không?"),
        ("GeneralMedicalQA",   "Huyết áp 140/90 có được coi là tăng huyết áp không?"),
        ("DataCollection",     "Tôi vừa đo huyết áp sáng nay: 155/95 mmHg, nhịp tim 80. Tôi 52 tuổi, nam, bị tiểu đường."),
    ]

    for intent, content in cases:
        print(f"  {YELLOW}→ [{intent}] (may take ~15s)…{RESET}")
        r = c.post(f"/api/v1/conversations/{conv_id}/messages", json={"content": content})
        if r.status_code in (200, 201):
            state.setdefault("message_id", r.json().get("id"))
            ok(f"POST /messages [{intent}]", r.json())
        else:
            fail(f"POST /messages [{intent}]", r)

    r = c.get(f"/api/v1/conversations/{conv_id}/messages")
    if r.status_code == 200:
        ok("GET /messages", {"count": len(r.json()) if isinstance(r.json(), list) else "?"})
    else:
        fail("GET /messages", r)


def test_healthcare_report(c: httpx.Client):
    section("Clinic — Generate Healthcare Report")

    cases = [
        {
            "label": "THA case — stage1 + stage2",
            "readings": [
                {"user_id": _USER_UUID, "source": "OBPM", "day_period": "morning",
                 "datetime": "2024-01-15T08:00:00", "systolic": 152.0, "diastolic": 96.0},
                {"user_id": _USER_UUID, "source": "OBPM", "day_period": "morning",
                 "datetime": "2024-01-15T08:05:00", "systolic": 148.0, "diastolic": 94.0},
                {"user_id": _USER_UUID, "source": "HBPM", "day_period": "morning",
                 "datetime": "2024-01-10T07:30:00", "systolic": 145.0, "diastolic": 92.0},
                {"user_id": _USER_UUID, "source": "HBPM", "day_period": "evening",
                 "datetime": "2024-01-10T19:30:00", "systolic": 150.0, "diastolic": 95.0},
            ],
            "query": "Tình trạng huyết áp của tôi như thế nào và tôi có nguy cơ tim mạch không?",
        },
        {
            "label": "Normal case — stage1 only, no stage2",
            "readings": [
                {"user_id": _USER_UUID, "source": "OBPM", "day_period": "morning",
                 "datetime": "2024-02-01T08:00:00", "systolic": 118.0, "diastolic": 76.0},
                {"user_id": _USER_UUID, "source": "OBPM", "day_period": "morning",
                 "datetime": "2024-02-01T08:05:00", "systolic": 120.0, "diastolic": 78.0},
            ],
            "query": "Huyết áp tôi bình thường không?",
        },
        {
            "label": "DB-only case — no readings, read from DB",
            "readings": [],
            "query": "Nhắc lại kết quả đánh giá huyết áp gần nhất của tôi.",
        },
    ]

    for case in cases:
        print(f"  {YELLOW}→ {case['label']} (may take ~10s)…{RESET}")
        r = c.post("/api/v1/generate_healthcare_report", json={
            "readings": case["readings"],
            "query": case["query"],
        })
        if r.status_code in (200, 201):
            data = r.json()
            state["report_result"] = data
            ok(f"POST /generate_healthcare_report [{case['label']}]", {
                "bp_category":   data.get("report", {}).get("classification", {}).get("bp_category"),
                "risk_level":    (data.get("report", {}).get("risk") or {}).get("risk_level"),
                "pipeline_ran":  data.get("pipeline_ran"),
                "answer_preview": data.get("answer", "")[:120],
            })
        else:
            fail(f"POST /generate_healthcare_report [{case['label']}]", r)


def test_ingestion(c: httpx.Client):
    section("Clinic — Ingestion")

    message = (
        "Bệnh nhân nam 58 tuổi. Đo huyết áp tại nhà sáng nay: 168/102 mmHg, nhịp tim 88. "
        "Tiền sử tiểu đường type 2, đang hút thuốc lá 1 gói/ngày, BMI 31. "
        "Đang dùng amlodipine 5mg/ngày. Không có triệu chứng cấp tính."
    )

    print(f"  {YELLOW}→ Running ingestion pipeline (LLM calls, may take ~15s)…{RESET}")
    r = c.post("/api/v1/ingest", json={"user_id": _USER_UUID, "message": message})
    if r.status_code != 200:
        fail("POST /api/v1/ingest", r)
        return

    data = r.json()
    ok("POST /api/v1/ingest", data)

    status              = data.get("status", "?")
    needs_clarification = data.get("needs_clarification", False)
    clarification_qs    = data.get("clarification_questions", [])
    inserted            = data.get("inserted", {})
    measurement_sessions = inserted.get("measurement_sessions", [])
    cf_records          = inserted.get("clinical_facts", [])
    extraction          = data.get("extraction", {})

    print(f"  {YELLOW}  status={status}  needs_clarification={needs_clarification}  "
          f"measurement_sessions={len(measurement_sessions)}  clinical_facts={len(cf_records)}{RESET}")
    if needs_clarification:
        print(f"  {YELLOW}  clarification_questions={clarification_qs}{RESET}")
    print(f"  {YELLOW}  bp_readings={extraction.get('bp_readings')}  "
          f"diabetes={extraction.get('risk_factors', {}).get('diabetes')}{RESET}")

    if needs_clarification:
        print(f"  {YELLOW}⚠ needs_clarification=True — review endpoint skipped{RESET}")
        return

    for i, record_id in enumerate(measurement_sessions):
        decision = "accepted" if i == 0 else "rejected"
        print(f"\n  {YELLOW}→ Reviewing measurement_sessions[{i}] → {decision}…{RESET}")
        rr = c.patch("/api/v1/ingest/review", json={
            "table": "measurement_sessions", "record_id": record_id, "decision": decision,
        })
        if rr.status_code == 200:
            ok(f"PATCH /ingest/review measurement_sessions[{i}] → {decision}", rr.json())
        else:
            fail(f"PATCH /ingest/review measurement_sessions[{i}]", rr)

    for i, cf in enumerate(cf_records):
        record_id = cf.get("id") if isinstance(cf, dict) else cf
        print(f"\n  {YELLOW}→ Reviewing clinical_facts[{i}] → accepted…{RESET}")
        rr = c.patch("/api/v1/ingest/review", json={
            "table": "clinical_facts", "record_id": record_id, "decision": "accepted",
        })
        if rr.status_code == 200:
            ok(f"PATCH /ingest/review clinical_facts[{i}] → accepted", rr.json())
        else:
            fail(f"PATCH /ingest/review clinical_facts[{i}]", rr)


def test_conversation_delete(c: httpx.Client):
    section("Chat — Delete Conversation (cleanup)")
    conv_id = state.get("conv_id")
    if not conv_id:
        print(f"  {YELLOW}⚠ skipped{RESET}")
        return
    r = c.delete(f"/api/v1/conversations/{conv_id}")
    if r.status_code in (200, 204):
        ok(f"DELETE /api/v1/conversations/{conv_id}")
    else:
        fail(f"DELETE /api/v1/conversations/{conv_id}", r)


# ── main ───────────────────────────────────────────────────────────────────────

def main():
    print(f"\n{BOLD}Health Platform API — Smoke Test{RESET}")
    print(f"Target  : {BOLD}{BASE_URL}{RESET}")
    print(f"User    : {BOLD}{_USER_UUID}{RESET}")
    print(f"Token   : {BOLD}{JWT_TOKEN[:20]}…{RESET}")

    headers = {"Authorization": f"Bearer {JWT_TOKEN}"}
    with httpx.Client(base_url=BASE_URL, headers=headers, timeout=60.0) as c:
        test_health(c)
        test_auth_rejected(c)
        test_conversations(c)
        test_messages(c)
        test_healthcare_report(c)
        test_ingestion(c)
        test_conversation_delete(c)

    print(f"\n{BOLD}Done.{RESET}\n")


if __name__ == "__main__":
    main()
