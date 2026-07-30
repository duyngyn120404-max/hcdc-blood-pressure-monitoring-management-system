"""Integration tests for the ingestion pipeline — calls localhost:8001, no mocks.

Prerequisites:
- Server must be running: uvicorn main:app --port 8001
- TEST_USER_ID must exist in public.users
- Run: pytest tests/test_ingest_integration.py -v -s
"""
from __future__ import annotations

import pytest
import pytest_asyncio
import httpx

from db.connection import create_db_pool
from integrations.clinic_llms.vllm import create_llm
from configs.config import settings
from services.ingestion.orchestrator import run_ingestion_pipeline
from services.ingestion.state_store import clear_state

BASE_URL = "http://localhost:8001/api/v1"
TEST_USER_ID = "fb98c1d3-ae8c-42bc-b328-68fa893f80f3"
TEST_CONV_ID  = "00000000-0000-0000-0000-000000000001"

pytestmark = pytest.mark.asyncio


async def ingest_http(client: httpx.AsyncClient, message: str, conversation_id: str = TEST_CONV_ID) -> dict:
    r = await client.post("/ingest", json={"user_id": TEST_USER_ID, "message": message, "conversation_id": conversation_id})
    assert r.status_code == 200, r.text
    return r.json()


@pytest_asyncio.fixture(scope="module")
async def db_pool():
    pool = await create_db_pool(settings.DATABASE_URL)
    yield pool
    await pool.close()


@pytest_asyncio.fixture(scope="module")
def llm():
    return create_llm(profile="primary")


async def _clear_state_direct(conversation_id: str = TEST_CONV_ID) -> None:
    pool = await create_db_pool(settings.DATABASE_URL)
    try:
        async with pool.acquire() as conn:
            await clear_state(conn, conversation_id)
    finally:
        await pool.close()


@pytest_asyncio.fixture(autouse=True)
async def reset_state():
    await _clear_state_direct()
    yield
    await _clear_state_direct()


# ---------------------------------------------------------------------------
# Test 1: completeness clarification với history — user trả lời không kèm số BP
# ---------------------------------------------------------------------------
async def test_completeness_clarification_with_history():
    """Turn 1: incomplete BP → clarification.
    Turn 2: user trả lời context không kèm số BP, nhưng history có turn 1 → extractor hiểu được.
    """
    _llm = create_llm(profile="primary")
    pool = await create_db_pool(settings.DATABASE_URL)
    try:
        async with pool.acquire() as conn:
            r1 = await run_ingestion_pipeline(
                message="sáng nay tôi đo huyết áp được 145/92",
                llm=_llm,
                user_id=TEST_USER_ID,
                db=conn,
                conversation_id=TEST_CONV_ID,
            )

        assert r1.needs_clarification is True
        assert len(r1.clarification.questions) > 0

        history = [
            {"role": "user", "content": "sáng nay tôi đo huyết áp được 145/92"},
            {"role": "assistant", "content": r1.clarification.questions[0]},
        ]

        async with pool.acquire() as conn:
            r2 = await run_ingestion_pipeline(
                message="đo ở nhà, ngồi, nghỉ 5 phút",
                llm=_llm,
                user_id=TEST_USER_ID,
                db=conn,
                conversation_id=TEST_CONV_ID,
                history=history,
            )
    finally:
        await pool.close()

    assert r2.needs_clarification is False
    assert r2.label.status in ("accepted", "pending")
    assert len(r2.extraction.bp_readings) == 1
    assert r2.extraction.bp_readings[0]["systolic"] == 145
    assert r2.extraction.bp_readings[0]["diastolic"] == 92


# ---------------------------------------------------------------------------
# Test 2: state cleared after pass — second reading is independent
# ---------------------------------------------------------------------------
async def test_state_cleared_after_pass():
    """Turn 1: complete reading → pipeline pass → state cleared.
    Turn 2: new independent reading → state starts fresh, only 1 reading in extraction.
    """
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60) as client:
        r1 = await ingest_http(client, "sáng nay đo 138/85, đo ở nhà, ngồi, nghỉ 5 phút")

    assert r1["status"] in ("accepted", "pending")
    assert len(r1["extraction"]["bp_readings"]) == 1

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60) as client:
        r2 = await ingest_http(client, "chiều đo thêm được 142/88, đo ở nhà, ngồi, nghỉ 5 phút, tôi bị tiểu đường type 2")

    assert r2["status"] in ("accepted", "pending")
    # State was cleared after turn 1 passed — turn 2 is a fresh pipeline run
    assert len(r2["extraction"]["bp_readings"]) == 1
    assert r2["extraction"]["bp_readings"][0]["systolic"] == 142
    assert r2["extraction"]["risk_factors"].get("diabetes") is True


# ---------------------------------------------------------------------------
# Test 3: validity clarification — impossible BP value triggers question
# ---------------------------------------------------------------------------
async def test_validity_clarification():
    """Turn 1: systolic 400 → validity clarification, invalid reading removed from state.
    Turn 2: user provides correct reading → safety passes immediately.
    """
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60) as client:
        r1 = await ingest_http(client, "vừa đo được 400/90, đo ở nhà, ngồi, nghỉ 5 phút")

    assert r1["status"] == "needs_clarification"
    assert r1["safety"]["is_valid"] is False
    assert len(r1["clarification_questions"]) > 0

    # Turn 2 — 400/90 đã bị xóa khỏi state → chỉ có 140/90 mới → safety pass
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60) as client:
        r2 = await ingest_http(client, "140/90, đo ở nhà, ngồi, nghỉ 5 phút")

    assert r2["status"] in ("accepted", "pending")
    assert r2["safety"]["is_valid"] is True
    readings = r2["extraction"]["bp_readings"]
    assert any(r["systolic"] == 140 and r["diastolic"] == 90 for r in readings)
    assert all(r["systolic"] != 400 for r in readings)
