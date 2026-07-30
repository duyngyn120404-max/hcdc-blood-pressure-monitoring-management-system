"""
Purpose: LangChain ChatOpenAI factory — supports OpenAI and vLLM backends.
When base_url points to api.openai.com, base_url is omitted so ChatOpenAI
uses its default httpx client (avoids event-loop binding issues with uvloop).
"""
from langchain_openai import ChatOpenAI
from configs.config import settings

_OPENAI_BASE = "https://api.openai.com/v1"


def _is_openai_native(url: str) -> bool:
    return url.rstrip("/") == _OPENAI_BASE


def create_llm(profile: str = "primary", **overrides) -> ChatOpenAI:
    if profile == "classifier":
        temperature = settings.CLASSIFIER_TEMPERATURE
        max_tokens = settings.CLASSIFIER_MAX_TOKENS
        model = settings.CLASSIFIER_MODEL
        base_url = settings.CLASSIFIER_BASE_URL
        api_key = settings.CLASSIFIER_API_KEY
    elif profile == "summarizer":
        temperature = settings.SUMMARIZER_TEMPERATURE
        max_tokens = settings.SUMMARIZER_MAX_TOKENS
        model = settings.SUMMARIZER_MODEL
        base_url = settings.SUMMARIZER_BASE_URL
        api_key = settings.SUMMARIZER_API_KEY
    else:
        temperature = settings.LLM_TEMPERATURE
        max_tokens = settings.LLM_MAX_TOKENS
        model = settings.LLM_MODEL
        base_url = settings.LLM_BASE_URL
        api_key = settings.LLM_API_KEY

    resolved_base_url = overrides.get("base_url", base_url)
    kwargs = dict(
        model=overrides.get("model", model),
        api_key=overrides.get("api_key", api_key),
        temperature=overrides.get("temperature", temperature),
        max_tokens=overrides.get("max_tokens", max_tokens),
    )
    if not _is_openai_native(resolved_base_url):
        kwargs["base_url"] = resolved_base_url

    return ChatOpenAI(**kwargs)
