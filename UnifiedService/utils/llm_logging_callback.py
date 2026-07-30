"""LangChain callback that logs LLM input/output to the app logger, grouped by request_id."""
from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult

from utils.context import request_id_var

logger = logging.getLogger(__name__)

_MAX_CHARS = 2048


def _serialize_messages(messages: list[list[BaseMessage]]) -> str:
    rows = []
    for group in messages:
        for m in group:
            rows.append({"role": getattr(m, "type", "unknown"), "content": str(m.content)[:_MAX_CHARS]})
    return json.dumps(rows, ensure_ascii=False)[:_MAX_CHARS]


def _serialize_result(result: LLMResult) -> str:
    texts = []
    for gen_list in result.generations:
        for gen in gen_list:
            texts.append(getattr(gen, "text", str(gen))[:_MAX_CHARS])
    return json.dumps(texts, ensure_ascii=False)[:_MAX_CHARS]


class RequestLoggingCallback(AsyncCallbackHandler):
    """Attach to a ChatOpenAI instance to log every LLM call grouped by request_id."""

    async def on_llm_start(
        self,
        serialized: dict[str, Any],
        prompts: list[str],
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        request_id = request_id_var.get()
        model = (serialized.get("kwargs") or {}).get("model_name") or serialized.get("name", "unknown")
        logger.info(
            "request_id=%s LLM INPUT run_id=%s model=%s prompts=%s",
            request_id,
            str(run_id)[:8],
            model,
            json.dumps(prompts, ensure_ascii=False)[:_MAX_CHARS],
        )

    async def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        request_id = request_id_var.get()
        model = (serialized.get("kwargs") or {}).get("model_name") or serialized.get("name", "unknown")
        logger.info(
            "request_id=%s LLM INPUT run_id=%s model=%s messages=%s",
            request_id,
            str(run_id)[:8],
            model,
            _serialize_messages(messages),
        )

    async def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        request_id = request_id_var.get()
        logger.info(
            "request_id=%s LLM OUTPUT run_id=%s output=%s",
            request_id,
            str(run_id)[:8],
            _serialize_result(response),
        )

    async def on_llm_error(
        self,
        error: BaseException,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        request_id = request_id_var.get()
        logger.error(
            "request_id=%s LLM ERROR run_id=%s error=%s",
            request_id,
            str(run_id)[:8],
            str(error)[:1024],
        )
