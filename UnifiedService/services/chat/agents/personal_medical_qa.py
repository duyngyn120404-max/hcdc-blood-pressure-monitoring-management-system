"""PersonalMedicalQA agent — runs clinic engine pipeline then answers based on healthcare report.

Supports tool-calling for analytical queries (trend, stats, counts) that go beyond
the snapshot report, using pre-defined tools that are safe to expose to the LLM.
"""
from __future__ import annotations

import json
from typing import Any

from fastapi.encoders import jsonable_encoder
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from configs.config import settings
from observability import aspan
from repositories import AssessmentRepository
from services.chat.agents.context import AgentContext
from services.chat.memory import MemoryTurn
from services.chat.tools.bp_tools import make_bp_tools
from services.healthcare_report_service import HealthcareReportService


_SYSTEM_PROMPT = """\
You are a personal healthcare assistant. You have access to the patient's healthcare report below.
Use ONLY the data in the report or from tool results to answer the user's question.
If the report does not contain enough information to answer, use the available tools to query historical data.
If neither the report nor the tools provide enough information, say so clearly.
When explaining risk levels or recommendations, use plain language the patient can easily understand.
Avoid medical jargon; translate clinical terms into simple, actionable advice.
Respond in the same language as the user's message."""

_NO_DATA_PROMPT = """\
You are a personal healthcare assistant.
The patient has no clinical data on record yet.
Politely inform them that no healthcare data is available and suggest they provide their blood pressure readings or health information first so the system can generate a personalised report."""


def _requested_trend_period(message: str) -> str | None:
    normalized = message.lower()
    asks_for_trend = any(
        phrase in normalized
        for phrase in ("xu hướng", "thay đổi", "trend", "tăng hay giảm")
    )
    if not asks_for_trend:
        return None
    if any(phrase in normalized for phrase in ("30 ngày", "tháng", "month")):
        return "month"
    return "week"


def _select_recent_turns(turns: list[MemoryTurn], limit: int = 4) -> list[MemoryTurn]:
    if limit <= 0:
        return []
    return turns[-limit:]


def _build_history_messages(context: AgentContext, max_turns: int = 4) -> list[HumanMessage | AIMessage]:
    history: list[HumanMessage | AIMessage] = []
    for turn in _select_recent_turns(context.recent_turns, limit=max_turns):
        content = str(turn.content).strip()
        if not content:
            continue
        role = str(turn.role).strip().lower()
        if role == "user":
            history.append(HumanMessage(content=content))
        elif role == "assistant":
            history.append(AIMessage(content=content))
    return history


async def _run_tool_loop(
    llm_with_tools: Any,
    messages: list,
    tools_by_name: dict[str, Any],
    max_iterations: int = 5,
) -> str:
    """Run LLM + tool call loop until a final text response is produced."""
    for _ in range(max_iterations):
        response = await llm_with_tools.ainvoke(messages)

        if not response.tool_calls:
            return response.content

        messages.append(response)

        for tc in response.tool_calls:
            tool_fn = tools_by_name.get(tc["name"])
            if tool_fn is None:
                result = f"Tool '{tc['name']}' không tồn tại."
            else:
                try:
                    result = await tool_fn.ainvoke(tc["args"])
                except Exception as e:
                    result = f"Lỗi khi gọi tool: {e}"

            messages.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))

    # fallback nếu vượt max iterations
    return "Xin lỗi, tôi không thể hoàn thành yêu cầu này."


async def handle(message: str, context: AgentContext) -> str:
    async with aspan(
        "personal_medical_qa",
        as_type="chain",
        input={"user_id": context.user_id, "message": message[:300]},
    ) as root:
        repo = AssessmentRepository(context.conn)
        report_svc = HealthcareReportService(repo)

        async with aspan(
            "personal_medical_qa.fetch_data",
            as_type="span",
            input={"user_id": context.user_id},
        ) as s_fetch:
            readings = await repo.fetch_accepted_bp_readings(context.user_id)
            clinical_facts = await repo.fetch_accepted_clinical_facts(context.user_id)
            s_fetch.update(output={
                "readings_count": len(readings),
                "clinical_facts_groups": {
                    grp: {k: v for k, v in facts.items() if v}
                    for grp, facts in clinical_facts.items()
                },
            })

        report = await report_svc.generate(
            user_id=context.user_id,
            readings=readings,
            clinical_facts=clinical_facts if clinical_facts else None,
        )

        history = _build_history_messages(context, max_turns=settings.MEMORY_PROMPT_TURNS_LIMIT)

        has_data = bool(readings or report.get("classification", {}).get("bp_category"))
        if not has_data:
            messages = [
                SystemMessage(content=_NO_DATA_PROMPT),
                *history,
                HumanMessage(content=message),
            ]
            async with aspan("personal_medical_qa.llm", as_type="llm"):
                response = await context.llm.ainvoke(messages)
            root.update(output={"reply": response.content[:500], "has_data": False})
            return response.content

        tools = make_bp_tools(repo, context.user_id)
        tools_by_name = {t.name: t for t in tools}
        llm_with_tools = context.llm.bind_tools(tools)

        report_json = json.dumps(
            jsonable_encoder(report),
            ensure_ascii=False,
            indent=2,
        )
        trend_context = ""
        requested_period = _requested_trend_period(message)
        if requested_period:
            trend_rows = await repo.fetch_bp_trend(
                context.user_id,
                requested_period,
            )
            trend_json = json.dumps(
                jsonable_encoder(trend_rows),
                ensure_ascii=False,
                indent=2,
            )
            trend_context = (
                "\n\n<requested_trend_data>\n"
                f"Period: {requested_period}\n"
                f"Daily data: {trend_json}\n"
                "Answer the trend question from this daily data. State whether "
                "systolic and diastolic values increased, decreased, or stayed "
                "stable; do not replace it with only the latest report snapshot."
                "\n</requested_trend_data>"
            )
        system = (
            f"{_SYSTEM_PROMPT}\n\n"
            f"<healthcare_report>\n{report_json}\n</healthcare_report>"
            f"{trend_context}"
        )
        messages = [
            SystemMessage(content=system),
            *history,
            HumanMessage(content=message),
        ]

        async with aspan(
            "personal_medical_qa.llm",
            as_type="llm",
            input={
                "has_data": has_data,
                "bp_category": report.get("classification", {}).get("bp_category"),
                "risk_level": report.get("risk", {}).get("risk_level") if report.get("risk") else None,
                "pipeline_ran": report.get("pipeline_ran"),
                "requested_trend_period": requested_period,
            },
        ) as s_llm:
            reply = await _run_tool_loop(llm_with_tools, messages, tools_by_name)
            s_llm.update(output={"reply": reply[:500]})

        root.update(output={"reply": reply[:500], "has_data": has_data})
        return reply
