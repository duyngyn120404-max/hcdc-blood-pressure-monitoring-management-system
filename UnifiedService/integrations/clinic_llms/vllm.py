"""LLM client — supports self-hosted vLLM (Cloudflare tunnel) and OpenAI API.

Provider is selected by the LLM_PROVIDER env var ("self_hosted" | "openai").
Both backends expose the same OpenAI-compatible /v1/chat/completions interface,
so a single client class handles both.
"""
from __future__ import annotations

import json
import logging
from typing import Any, AsyncIterator

import httpx

from configs.config import ai_config, settings
from utils.context import request_id_var

logger = logging.getLogger(__name__)

_llm_cfg: dict = ai_config.get("llm", {})

def _resolve_provider() -> str:
    """Return the active provider, env var takes precedence over YAML."""
    return settings.CLINIC_LLM_PROVIDER or _llm_cfg.get("clinic", {}).get("provider", "self_hosted")


def _provider_cfg() -> dict:
    provider = _resolve_provider()
    clinic_cfg = _llm_cfg.get("clinic", {})
    return clinic_cfg.get(provider, {})


def _make_defaults() -> tuple[str, str, float]:
    """Return (base_url, default_model, timeout) for the active provider."""
    cfg = _provider_cfg()
    base_url = cfg.get("base_url", "")
    default_model = cfg.get("default_model", "")
    timeout = cfg.get("timeout", 60.0)
    return base_url, default_model, timeout


def _resolve_api_key() -> str:
    provider = _resolve_provider()
    if provider == "openai":
        return settings.EMBEDDINGS_API_KEY or settings.LLM_API_KEY
    return settings.LLM_API_KEY


class VLLMClient:
    """Async HTTP client for any OpenAI-compatible chat/completions API."""

    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str,
        timeout: float,
    ) -> None:
        self.model = model
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.0,
        max_tokens: int = 1024,
        stream: bool = False,
        **kwargs: Any,
    ) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            **kwargs,
        }
        if stream:
            payload["stream"] = True

        request_id = request_id_var.get()
        logger.info(
            "request_id=%s CLINIC_LLM INPUT model=%s messages=%s",
            request_id,
            self.model,
            json.dumps(messages, ensure_ascii=False)[:2048],
        )

        response = await self._client.post("/chat/completions", json=payload)
        if response.is_error:
            logger.error(
                "request_id=%s CLINIC_LLM ERROR status=%s body=%s",
                request_id_var.get(),
                response.status_code,
                response.text[:2048],
            )
            response.raise_for_status()
        result = response.json()

        output_text = ""
        try:
            output_text = result["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            pass
        logger.info(
            "request_id=%s CLINIC_LLM OUTPUT model=%s output=%s",
            request_id,
            self.model,
            output_text[:2048],
        )

        return result

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.0,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
            **kwargs,
        }
        async with self._client.stream("POST", "/chat/completions", json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                data = line[len("data: "):]
                if data.strip() == "[DONE]":
                    break
                chunk = json.loads(data)
                delta = chunk["choices"][0].get("delta", {})
                if content := delta.get("content"):
                    yield content

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "VLLMClient":
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.close()


def create_llm(profile: str = "primary") -> VLLMClient:
    """Factory used in app lifespan. Reads LLM_PROVIDER to pick the backend."""
    base_url, default_model, timeout = _make_defaults()
    profiles: dict = _provider_cfg().get("profiles", {})
    model = profiles.get(profile, default_model)
    api_key = _resolve_api_key()
    return VLLMClient(model=model, base_url=base_url, api_key=api_key, timeout=timeout)
