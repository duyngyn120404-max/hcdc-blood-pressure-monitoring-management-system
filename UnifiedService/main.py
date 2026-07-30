"""Entry point for Health Platform API (Chatbot + Clinic unified service)."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from configs.config import settings, config
from api.routes.chat import router as chat_router
from api.routes.assessment import router as assessment_router
from api.routes.ingestion import router as ingestion_router
from api.routes.health import router as health_router
from api.routes.health_data import router as health_data_router
from api.routes.notifications import router as notifications_router
from api.routes.odoo_sync import router as odoo_sync_router
from integrations.llms.vllm import create_llm
from integrations.clinic_llms.vllm import create_llm as create_clinic_llm
from middleware.error_handler import register_error_handlers
from middleware.logging import RequestLoggingMiddleware
from utils.logger import setup_logging
from utils.llm_logging_callback import RequestLoggingCallback
from observability import langfuse_client
from db.connection import create_db_pool

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    langfuse_client.init()

    # Supabase PostgreSQL pool (statement_cache_size=0 for pgBouncer compat)
    app.state.db_pool = await create_db_pool(settings.DATABASE_URL)
    app.state.pool = app.state.db_pool  # backward compat alias

    # Chatbot LLM profiles (LangChain ChatOpenAI wrapper)
    _log_cb = RequestLoggingCallback()
    app.state.llm = create_llm(profile="primary").with_config(callbacks=[_log_cb])
    app.state.classifier_llm = create_llm(profile="classifier").with_config(callbacks=[_log_cb])
    app.state.summarizer_llm = create_llm(profile="summarizer").with_config(callbacks=[_log_cb])

    # Clinic LLM (direct async HTTP client)
    app.state.clinic_llm = create_clinic_llm(profile="primary")

    yield

    await app.state.db_pool.close()
    await app.state.clinic_llm.close()
    langfuse_client.flush()


def create_app() -> FastAPI:
    setup_logging(debug=settings.DEBUG)

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    register_error_handlers(app)

    app.add_middleware(RequestLoggingMiddleware)

    _cors = config.get("cors", {})
    _allow_methods = _cors.get("allow_methods") or ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    if _allow_methods == ["*"]:
        _allow_methods = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors.get("allow_origins", ["*"]),
        allow_credentials=_cors.get("allow_credentials", True),
        allow_methods=_allow_methods,
        allow_headers=_cors.get("allow_headers", ["*"]),
    )

    app.include_router(health_router, prefix="/health", tags=["Health"])
    app.include_router(chat_router, prefix="/api/v1", tags=["Chat"])
    app.include_router(chat_router, prefix="/api/v1/ai", tags=["Chat"])
    app.include_router(assessment_router, prefix="/api/v1", tags=["Assessment"])
    app.include_router(assessment_router, prefix="/api/v1/ai", tags=["Assessment"])
    app.include_router(health_data_router, prefix="/api/v1", tags=["Health Data"])
    app.include_router(health_data_router, prefix="/api/v1/ai", tags=["Health Data"])
    app.include_router(notifications_router, prefix="/api/v1", tags=["Notifications"])
    app.include_router(notifications_router, prefix="/api/v1/ai", tags=["Notifications"])
    app.include_router(ingestion_router, prefix="/api/v1", tags=["Ingestion"])
    app.include_router(odoo_sync_router, prefix="/api/v1", tags=["Odoo Sync"])
    app.include_router(odoo_sync_router, prefix="/api/v1/ai", tags=["Odoo Sync"])

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        loop="asyncio",
    )
