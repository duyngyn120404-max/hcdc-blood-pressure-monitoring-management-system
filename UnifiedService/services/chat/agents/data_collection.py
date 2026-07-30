"""DataCollection agent — triggers ingestion pipeline synchronously from chat."""
from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from services.chat.agents.context import AgentContext
from services.chat.memory import MemoryTurn
from services.ingestion_service import IngestionService
from repositories import IngestionRepository
from configs.config import settings


_SYSTEM_PROMPT = """\
You are a healthcare data assistant. You have just processed the patient's message through
the ingestion pipeline.

Your response must follow this structure (skip sections that don't apply):
1. Confirm what was clearly extracted (e.g. "Đã ghi nhận: huyết áp 145/92 mmHg, tiểu đường.")
2. If there are bp_clarification_questions — ask them naturally after confirming what you know.

Do NOT mention saving, storing, confirmation, or review — the app UI handles that separately.
Be concise and friendly. Respond in the same language as the user's message."""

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


async def handle(message: str, context: AgentContext) -> str:

    llm_for_ingestion = context.clinic_llm if context.clinic_llm is not None else context.llm

    ingestion_history = [
        {"role": "assistant" if t.role == "assistant" else "user", "content": str(t.content).strip()}
        for t in context.recent_turns[-settings.INGESTION_HISTORY_TURNS_LIMIT:]
        if str(t.content).strip()
    ]

    async with context.pool.acquire() as conn:
        repo_with_conn = IngestionRepository(conn)
        svc_with_conn = IngestionService(repo_with_conn)
        ingest_result = await svc_with_conn.ingest(
            user_id=context.user_id,
            message=message,
            llm=llm_for_ingestion,
            conversation_id=context.conversation_id,
            history=ingestion_history,
        )
    context.ingestion_result = ingest_result

    history = _build_history_messages(context, max_turns=settings.MEMORY_PROMPT_TURNS_LIMIT)

    # Pipeline blocked — ask user for missing measurement context
    if ingest_result.needs_clarification:
        questions_text = "\n".join(
            f"- {question}"
            for question in ingest_result.clarification_questions
        )
        return f"Mình cần bạn bổ sung:\n\n{questions_text}"

    extraction = ingest_result.extraction or {}

    # Confirmed extracted facts to surface to LLM
    confirmed_facts = []
    bp_readings = extraction.get("bp_readings") or []
    if bp_readings:
        confirmed_facts.append(f"BP readings: {len(bp_readings)} reading(s)")
    risk_factors = extraction.get("risk_factors") or {}
    if risk_factors.get("diabetes"):
        confirmed_facts.append("tiểu đường")
    true_cvd = [k for k, v in (extraction.get("cardiovascular_disease") or {}).items() if v]
    if true_cvd:
        confirmed_facts.append(f"CVD: {', '.join(true_cvd)}")
    true_hmod = [k for k, v in (extraction.get("hmod") or {}).items() if v]
    if true_hmod:
        confirmed_facts.append(f"HMOD: {', '.join(true_hmod)}")
    true_rf = [k for k, v in risk_factors.items() if v and k != "diabetes"]
    if true_rf:
        confirmed_facts.append(f"risk factors: {', '.join(true_rf)}")

    ingestion_summary = (
        f"Confirmed extracted: {', '.join(confirmed_facts) if confirmed_facts else 'none'}\n"
        f"Safety flags: {ingest_result.safety.flags if ingest_result.safety else []}"
    )

    messages = [
        SystemMessage(content=f"{_SYSTEM_PROMPT}\n\n<ingestion_result>\n{ingestion_summary}\n</ingestion_result>"),
        *history,
        HumanMessage(content=message),
    ]

    response = await context.llm.ainvoke(messages)
    return response.content
