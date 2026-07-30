"""
Purpose: Route classified intent to the appropriate agent handler
"""
from collections.abc import Awaitable, Callable

from configs.config import settings
from services.chat.agents import data_collection, general_medical_qa, personal_medical_qa
from services.chat.agents.context import AgentContext
from services.chat.intent.classifier import Intent, classify


Handler = Callable[[str, AgentContext], Awaitable[str]]
HANDLERS: dict[Intent, Handler] = {
    Intent.PERSONAL_MEDICAL_QA: personal_medical_qa.handle,
    Intent.GENERAL_MEDICAL_QA: general_medical_qa.handle,
    Intent.DATA_COLLECTION: data_collection.handle,
}


async def route(message: str, context: AgentContext, intent_override: str | None = None) -> str:
    """
    Dispatch to the matching agent.
    If intent_override is provided, skip classification and use it directly.
    Returns assistant reply string.
    """
    if intent_override:
        try:
            intent = Intent(intent_override)
        except ValueError:
            intent = await classify(message, context.classifier_llm)
    else:
        intent = await classify(message, context.classifier_llm)

    enabled = set(settings.ENABLED_INTENTS)
    if intent.value not in enabled:
        return await general_medical_qa.handle(message, context)

    handler = HANDLERS.get(intent)
    if not handler:
        return await general_medical_qa.handle(message, context)

    return await handler(message, context)
