"""Unified config loader for Health Platform API (Chatbot + Clinic)."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

_CONFIG_PATH = Path(__file__).parent / "config.yaml"
_AI_CONFIG_PATH = Path(__file__).parent / "ai_config.yaml"
_PROMPTS_PATH = Path(__file__).parent / "prompts.yaml"
_ENV_PATH = _CONFIG_PATH.parent.parent / ".env"
_ENV_PATTERN = re.compile(r"^\$\{([A-Z0-9_]+)(?::([^}]*))?\}$")


def _load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    with env_path.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, value)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        content = yaml.safe_load(f) or {}
        if not isinstance(content, dict):
            raise ValueError(f"Invalid config format in {path.name}: expected YAML object")
        return content


def _resolve_env_placeholders(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _resolve_env_placeholders(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_env_placeholders(v) for v in value]
    if not isinstance(value, str):
        return value
    match = _ENV_PATTERN.match(value.strip())
    if not match:
        return value
    env_key, default = match.group(1), match.group(2)
    env_value = os.getenv(env_key)
    if env_value is not None:
        return env_value
    if default is not None:
        return default
    return ""


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off"}:
            return False
    return default


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _env_or(env_key: str, fallback: Any) -> Any:
    env_value = os.getenv(env_key)
    if env_value is None:
        return fallback
    return env_value


class Settings:
    def __init__(self) -> None:
        _load_env_file(_ENV_PATH)

        self._cfg = _resolve_env_placeholders(_read_yaml(_CONFIG_PATH))
        self._ai = _resolve_env_placeholders(_read_yaml(_AI_CONFIG_PATH))

        self._load_general_settings()
        self._load_ai_settings()
        self._validate_settings()

    # ------------------------------------------------------------------
    # General settings
    # ------------------------------------------------------------------
    def _load_general_settings(self) -> None:
        app = _as_dict(self._cfg.get("app"))
        server = _as_dict(self._cfg.get("server"))
        database = _as_dict(self._cfg.get("database"))
        auth = _as_dict(self._cfg.get("auth"))

        self.APP_NAME = str(_env_or("APP_NAME", app.get("name", "Health Platform API")))
        self.APP_VERSION = str(_env_or("APP_VERSION", app.get("version", "1.0.0")))
        self.DEBUG = _as_bool(_env_or("DEBUG", app.get("debug", False)), False)

        self.HOST = str(_env_or("HOST", server.get("host", "0.0.0.0")))
        self.PORT = _as_int(_env_or("PORT", server.get("port", 8000)), 8000)

        # Supabase / PostgreSQL connection string
        self.DATABASE_URL = str(_env_or("DATABASE_URL", database.get("url", "")))

        self.SECRET_KEY = str(_env_or("SECRET_KEY", auth.get("secret_key", "change-me-in-production")))
        self.INTERNAL_API_KEY = str(_env_or("AI_SERVICE_API_KEY", "development-ai-service-key"))
        # Supabase JWT secret — Project Settings → API → JWT Secret
        self.SUPABASE_JWT_SECRET = str(_env_or("SUPABASE_JWT_SECRET", auth.get("supabase_jwt_secret", "")))

        self.ENVIRONMENT = str(_env_or("ENVIRONMENT", "production"))

        # Langfuse (cloud)
        lf = _as_dict(self._cfg.get("langfuse"))
        self.LANGFUSE_ENABLED = _as_bool(_env_or("LANGFUSE_ENABLED", lf.get("enabled", True)), True)
        self.LANGFUSE_HOST = str(_env_or("LANGFUSE_HOST", lf.get("host", "https://cloud.langfuse.com")))
        self.LANGFUSE_PUBLIC_KEY = str(_env_or("LANGFUSE_PUBLIC_KEY", ""))
        self.LANGFUSE_SECRET_KEY = str(_env_or("LANGFUSE_SECRET_KEY", ""))

    # ------------------------------------------------------------------
    # AI / LLM settings
    # ------------------------------------------------------------------
    def _load_ai_settings(self) -> None:
        llm = _as_dict(self._ai.get("llm"))

        # --- Chatbot LLM profiles (LangChain ChatOpenAI) ---
        primary = _as_dict(llm.get("primary"))
        primary_h = _as_dict(primary.get("hyperparameters"))
        classifier = _as_dict(llm.get("classifier"))
        classifier_h = _as_dict(classifier.get("hyperparameters"))
        summarizer = _as_dict(llm.get("summarizer"))
        summarizer_h = _as_dict(summarizer.get("hyperparameters"))

        self.LLM_BASE_URL = str(_env_or("LLM_BASE_URL", primary.get("base_url", "http://localhost:8380/v1")))
        self.LLM_MODEL = str(_env_or("LLM_MODEL", primary.get("model_id", "cyankiwi/Qwen3-30B-A3B-Instruct-2507-AWQ-4bit")))
        self.LLM_API_KEY = str(_env_or("LLM_API_KEY", primary.get("api_key", "dummy")))
        self.LLM_TEMPERATURE = _as_float(_env_or("LLM_TEMPERATURE", primary_h.get("temperature", 0.0)), 0.0)
        self.LLM_MAX_TOKENS = _as_int(_env_or("LLM_MAX_TOKENS", primary_h.get("max_tokens", 1572)), 1572)
        self.LLM_CONTEXT_WINDOW = _as_int(_env_or("LLM_CONTEXT_WINDOW", 8192), 8192)

        self.CLASSIFIER_TEMPERATURE = _as_float(_env_or("CLASSIFIER_TEMPERATURE", classifier_h.get("temperature", 0.0)), 0.0)
        self.CLASSIFIER_MAX_TOKENS = _as_int(_env_or("CLASSIFIER_MAX_TOKENS", classifier_h.get("max_tokens", 10)), 10)
        self.CLASSIFIER_BASE_URL = str(_env_or("CLASSIFIER_BASE_URL", classifier.get("base_url", self.LLM_BASE_URL)))
        self.CLASSIFIER_MODEL = str(_env_or("CLASSIFIER_MODEL", classifier.get("model_id", self.LLM_MODEL)))
        self.CLASSIFIER_API_KEY = str(_env_or("CLASSIFIER_API_KEY", classifier.get("api_key", self.LLM_API_KEY)))

        self.SUMMARIZER_TEMPERATURE = _as_float(_env_or("SUMMARIZER_TEMPERATURE", summarizer_h.get("temperature", 0.0)), 0.0)
        self.SUMMARIZER_MAX_TOKENS = _as_int(_env_or("SUMMARIZER_MAX_TOKENS", summarizer_h.get("max_tokens", 512)), 512)
        self.SUMMARIZER_BASE_URL = str(_env_or("SUMMARIZER_BASE_URL", summarizer.get("base_url", self.LLM_BASE_URL)))
        self.SUMMARIZER_MODEL = str(_env_or("SUMMARIZER_MODEL", summarizer.get("model_id", self.LLM_MODEL)))
        self.SUMMARIZER_API_KEY = str(_env_or("SUMMARIZER_API_KEY", summarizer.get("api_key", self.LLM_API_KEY)))

        # --- Clinic LLM (direct async HTTP client) ---
        clinic_llm = _as_dict(llm.get("clinic"))
        self.CLINIC_LLM_PROVIDER = str(_env_or("LLM_PROVIDER", clinic_llm.get("provider", "self_hosted")))
        sh = _as_dict(clinic_llm.get("self_hosted"))
        oa = _as_dict(clinic_llm.get("openai"))
        if self.CLINIC_LLM_PROVIDER == "openai":
            self.CLINIC_LLM_BASE_URL = str(_env_or("CLINIC_LLM_BASE_URL", oa.get("base_url", "https://api.openai.com/v1")))
            self.CLINIC_LLM_DEFAULT_MODEL = str(_env_or("CLINIC_LLM_MODEL", oa.get("default_model", "gpt-4o-mini")))
            self.CLINIC_LLM_TIMEOUT = _as_float(oa.get("timeout", 30.0), 30.0)
        else:
            self.CLINIC_LLM_BASE_URL = str(_env_or("CLINIC_LLM_BASE_URL", sh.get("base_url", self.LLM_BASE_URL)))
            self.CLINIC_LLM_DEFAULT_MODEL = str(_env_or("CLINIC_LLM_MODEL", sh.get("default_model", self.LLM_MODEL)))
            self.CLINIC_LLM_TIMEOUT = _as_float(sh.get("timeout", 60.0), 60.0)

        # --- Embeddings ---
        embeddings = _as_dict(self._ai.get("embeddings"))
        ep = _as_dict(embeddings.get("primary"))
        ep_h = _as_dict(ep.get("hyperparameters"))
        self.EMBEDDINGS_PROVIDER = str(_env_or("EMBEDDINGS_PROVIDER", ep.get("provider", "openai")))
        self.EMBEDDINGS_MODEL = str(_env_or("EMBEDDINGS_MODEL", ep.get("model", "text-embedding-3-large")))
        self.EMBEDDINGS_API_KEY = str(_env_or("OPENAI_API_KEY", ep.get("api_key", "")))
        self.EMBEDDINGS_BASE_URL = _env_or("EMBEDDINGS_BASE_URL", ep.get("base_url"))
        self.EMBEDDINGS_BATCH_SIZE = _as_int(_env_or("EMBEDDINGS_BATCH_SIZE", ep_h.get("batch_size", 100)), 100)
        self.EMBEDDINGS_DIMENSION = _as_int(_env_or("EMBEDDINGS_DIMENSION", ep_h.get("embedding_dimension", 3072)), 3072)

        # --- Memory ---
        memory = _as_dict(self._ai.get("memory"))
        st = _as_dict(memory.get("short_term"))
        st_h = _as_dict(st.get("hyperparameters"))
        sum_cfg = _as_dict(st.get("summarization"))
        tok_cfg = _as_dict(sum_cfg.get("tokenizer"))
        ingestion_mem = _as_dict(memory.get("ingestion_pipeline"))
        lt = _as_dict(memory.get("long_term"))
        lt_h = _as_dict(lt.get("hyperparameters"))

        self.MEMORY_RECENT_TURNS_LIMIT = _as_int(st_h.get("max_recent_turns", 10), 10)
        self.INGESTION_HISTORY_TURNS_LIMIT = _as_int(ingestion_mem.get("max_history_turns", 4), 4)
        self.MEMORY_PROMPT_TURNS_LIMIT = _as_int(st_h.get("max_turns_in_prompt", 3), 3)
        self.MEMORY_SUMMARIZATION_ENABLED = _as_bool(sum_cfg.get("enabled", True), True)
        self.MEMORY_SUMMARIZATION_THRESHOLD_TOKENS = _as_int(sum_cfg.get("threshold_tokens", 1800), 1800)
        self.MEMORY_SUMMARIZATION_KEEP_RECENT_TURNS = _as_int(sum_cfg.get("keep_recent_turns", 3), 3)
        self.MEMORY_SUMMARIZATION_RESERVE_TOKENS = _as_int(sum_cfg.get("reserve_tokens", 320), 320)
        self.MEMORY_TOKENIZER_STRATEGY = str(tok_cfg.get("strategy", "auto"))
        self.MEMORY_TOKENIZER_MODEL_NAME = tok_cfg.get("model_name")
        self.MEMORY_TOKENIZER_HF_LOCAL_FILES_ONLY = _as_bool(tok_cfg.get("hf_local_files_only", True), True)
        self.LONG_TERM_MEMORY_ENABLED = _as_bool(lt.get("enabled", True), True)
        self.LONG_TERM_MEMORY_PROVIDER = str(lt.get("provider", "qdrant"))
        self.LONG_TERM_MEMORY_COLLECTION_NAME = str(_env_or("LONG_TERM_MEMORY_COLLECTION_NAME", lt.get("collection_name", "unified_chatbot_memories")))
        self.LONG_TERM_MEMORY_TOP_K = _as_int(_env_or("LONG_TERM_MEMORY_TOP_K", lt_h.get("top_k", 5)), 5)
        self.LONG_TERM_MEMORY_FALLBACK_LIMIT = _as_int(_env_or("LONG_TERM_MEMORY_FALLBACK_LIMIT", lt_h.get("fallback_limit", 5)), 5)
        self.LONG_TERM_MEMORY_MAX_WRITE_ITEMS = _as_int(_env_or("LONG_TERM_MEMORY_MAX_WRITE_ITEMS", lt_h.get("max_write_items", 3)), 3)
        self.LONG_TERM_MEMORY_MAX_CONTENT_CHARS = _as_int(_env_or("LONG_TERM_MEMORY_MAX_CONTENT_CHARS", lt_h.get("max_content_chars", 200)), 200)
        self.LONG_TERM_MEMORY_MIN_CONFIDENCE = _as_float(_env_or("LONG_TERM_MEMORY_MIN_CONFIDENCE", lt_h.get("min_confidence", 0.8)), 0.8)

        # --- RAG ---
        rag = _as_dict(self._ai.get("rag"))
        rq = _as_dict(rag.get("query"))
        rr = _as_dict(rq.get("retrieval"))
        dense = _as_dict(rr.get("dense"))
        dense_h = _as_dict(dense.get("hyperparameters"))
        sparse = _as_dict(rr.get("sparse"))
        sparse_h = _as_dict(sparse.get("hyperparameters"))
        fusion = _as_dict(rr.get("fusion"))
        rerank = _as_dict(rq.get("reranking"))
        rerank_h = _as_dict(rerank.get("hyperparameters"))
        gen = _as_dict(rq.get("generation"))
        flags = _as_dict(self._ai.get("feature_flags"))

        self.RETRIEVAL_MODE = str(_env_or("RETRIEVAL_MODE", flags.get("retrieval_mode", "hybrid"))).lower()
        self.ENABLED_INTENTS = [str(v).lower() for v in _as_list(flags.get("enabled_intents", ["personal_medical_qa", "general_medical_qa", "data_collection"]))]
        self.TRANSLATE_INPUT_ENABLED = _as_bool(_env_or("TRANSLATE_INPUT_ENABLED", flags.get("translate_input", False)), False)
        self.TRANSLATE_OUTPUT_ENABLED = _as_bool(_env_or("TRANSLATE_OUTPUT_ENABLED", flags.get("translate_output", False)), False)

        self.QDRANT_TOP_K = _as_int(_env_or("QDRANT_TOP_K", dense_h.get("top_k", 5)), 5)
        self.QDRANT_COLLECTION_NAME = str(_env_or("QDRANT_COLLECTION_NAME", dense.get("collection_name", "unified_chatbot_chunks")))
        self.QDRANT_URL = str(_env_or("QDRANT_URL", dense.get("url", "")))
        self.QDRANT_API_KEY = _env_or("QDRANT_API_KEY", dense.get("api_key")) or None
        # For local Qdrant (no auth), clear the key
        if self.QDRANT_URL.startswith("http://"):
            self.QDRANT_API_KEY = None

        self.ELASTICSEARCH_TOP_K = _as_int(_env_or("ELASTICSEARCH_TOP_K", sparse_h.get("top_k", 5)), 5)
        self.ELASTICSEARCH_INDEX_NAME = str(_env_or("ELASTICSEARCH_INDEX_NAME", sparse.get("index_name", "unified_chatbot_chunks")))
        self.ELASTICSEARCH_URL = str(_env_or("ELASTICSEARCH_URL", sparse.get("url", "")))
        self.ELASTICSEARCH_API_KEY = str(_env_or("ELASTICSEARCH_API_KEY", sparse.get("api_key", "")))
        self.ELASTICSEARCH_BOOST_FACTOR = _as_float(sparse_h.get("boost_factor", 1.5), 1.5)
        self.ELASTICSEARCH_MATCH_TYPE = str(sparse_h.get("match_type", "best_fields"))

        self.FUSION_METHOD = str(fusion.get("method", "reciprocal_rank_fusion"))
        self.FUSION_WEIGHT_DENSE = _as_float(_env_or("RAG_SEMANTIC_WEIGHT", fusion.get("weight_dense", 0.7)), 0.7)
        self.FUSION_WEIGHT_SPARSE = _as_float(_env_or("RAG_BM25_WEIGHT", fusion.get("weight_sparse", 0.3)), 0.3)
        self.FUSION_FINAL_TOP_K = _as_int(_env_or("RAG_FINAL_TOP_K", fusion.get("final_top_k", 5)), 5)

        self.RERANK_ENABLED = _as_bool(rerank.get("enabled", True), True)
        self.RERANK_PROVIDER = str(rerank.get("provider", "cohere"))
        self.RERANK_MODEL = str(_env_or("COHERE_RERANK_MODEL", rerank.get("model", "rerank-v3.5")))
        self.RERANK_API_KEY = str(_env_or("COHERE_API_KEY", rerank.get("api_key", "")))
        self.RERANK_TOP_K = _as_int(_env_or("RERANK_TOP_K", rerank_h.get("top_k", 3)), 3)
        self.RERANK_SCORE_THRESHOLD = _as_float(rerank_h.get("score_threshold", 0.0), 0.0)
        self.RERANK_TIMEOUT_SEC = _as_float(_env_or("COHERE_TIMEOUT_SEC", rerank_h.get("timeout_seconds", 30)), 30.0)
        self.RERANK_URL = str(_env_or("COHERE_RERANK_URL", rerank.get("url", "https://api.cohere.com/v2/rerank")))

        self.RAG_GENERATION_MAX_HISTORY_TURNS = _as_int(gen.get("max_history_turns", 2), 2)
        self.RAG_GENERATION_SAFETY_MARGIN_TOKENS = _as_int(gen.get("safety_margin_tokens", 160), 160)
        self.RAG_GENERATION_DOC_BUDGET_RATIO = _as_float(gen.get("doc_budget_ratio", 0.60), 0.60)
        self.RAG_GENERATION_DOC_PREFIX_TOKENS = _as_int(gen.get("doc_prefix_tokens", 10), 10)
        self.RAG_GENERATION_TAG_TOKENS = _as_int(gen.get("tag_tokens", 96), 96)
        self.RAG_GENERATION_ROLE_FORMAT_OVERHEAD = _as_int(gen.get("role_format_overhead", 5), 5)

        ri = _as_dict(rag.get("ingestion"))
        chunking = _as_dict(ri.get("chunking"))
        embedding = _as_dict(ri.get("embedding"))
        indexing = _as_dict(ri.get("indexing"))
        qi = _as_dict(indexing.get("qdrant"))
        ei = _as_dict(indexing.get("elasticsearch"))
        self.INGESTION_CHUNK_SIZE = _as_int(chunking.get("chunk_size", 500), 500)
        self.INGESTION_CHUNK_OVERLAP = _as_int(chunking.get("chunk_overlap", 100), 100)
        self.INGESTION_EMBED_BATCH_SIZE = _as_int(embedding.get("batch_size", 32), 32)
        self.INGESTION_QDRANT_BATCH_SIZE = _as_int(qi.get("batch_size", 32), 32)
        self.INGESTION_QDRANT_DISTANCE = str(qi.get("distance", "cosine"))
        self.INGESTION_ES_BATCH_SIZE = _as_int(ei.get("batch_size", 128), 128)

        # --- Prompts ---
        prompts = _as_dict(self._ai.get("prompts"))
        mem_sum = _as_dict(prompts.get("memory_summarization"))
        self.MEMORY_SUMMARY_PROMPT_TEMPLATE = str(mem_sum.get("template", "Summarize conversation history.\n\n{turns_text}\n\nSummary:"))
        lt_mem = _as_dict(prompts.get("long_term_memory_extraction"))
        self.LONG_TERM_MEMORY_EXTRACTION_PROMPT_TEMPLATE = str(lt_mem.get("template", "Extract durable patient memory facts.\n\nLatest user message:\n{user_message}"))
        intent_p = _as_dict(prompts.get("intent_classification"))
        intent_desc = _as_dict(intent_p.get("intent_descriptions"))
        self.INTENT_PROMPT_TEMPLATE = str(intent_p.get("template", "Classify: {message}"))
        self.INTENT_DESCRIPTIONS = {
            "personal_medical_qa": str(intent_desc.get("personal_medical_qa", "Question about the user's own health data or personal medical report.")),
            "general_medical_qa": str(intent_desc.get("general_medical_qa", "General medical or hypertension knowledge question.")),
            "data_collection": str(intent_desc.get("data_collection", "User is providing their own health data such as blood pressure readings.")),
        }
        chitchat_p = _as_dict(prompts.get("chitchat_system"))
        self.CHITCHAT_SYSTEM_PROMPT_TEMPLATE = str(chitchat_p.get("template", "You are a helpful healthcare assistant."))
        rag_p = _as_dict(prompts.get("rag_generation"))
        self.RAG_SYSTEM_PROMPT_TEMPLATE = str(rag_p.get("template", "You are a healthcare assistant. Use ONLY the provided context to answer."))

        data = _as_dict(self._ai.get("data"))
        self.DATA_RAW_DIR = str(data.get("raw_dir", "data/raw_files"))
        self.DATA_TEMP_DIR = str(data.get("temp_dir", "data/temp_files"))

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def _validate_settings(self) -> None:
        if not self.DATABASE_URL:
            raise ValueError("Missing required configuration: DATABASE_URL")

        if self.RETRIEVAL_MODE not in {"hybrid", "semantic"}:
            raise ValueError("Invalid feature_flags.retrieval_mode. Expected: hybrid | semantic")

        if self.LONG_TERM_MEMORY_PROVIDER not in {"qdrant"}:
            raise ValueError("Invalid memory.long_term.provider. Expected: qdrant")

        allowed_intents = {"personal_medical_qa", "general_medical_qa", "data_collection"}
        bad = [i for i in self.ENABLED_INTENTS if i not in allowed_intents]
        if bad:
            raise ValueError(f"Invalid enabled_intents: {bad}. Allowed: {sorted(allowed_intents)}")

        if self.QDRANT_TOP_K <= 0:
            raise ValueError("rag.query.retrieval.dense.hyperparameters.top_k must be > 0")


# Exported singletons — importable everywhere as `from configs.config import settings, config, ai_config`
settings = Settings()

# Raw YAML dicts (needed by Clinic routes that read cors config, etc.)
_load_env_file(_ENV_PATH)
config: dict = _resolve_env_placeholders(_read_yaml(_CONFIG_PATH))
ai_config: dict = _resolve_env_placeholders(_read_yaml(_AI_CONFIG_PATH))
prompts: dict = {**_read_yaml(_PROMPTS_PATH), **ai_config.get("prompts", {})}
