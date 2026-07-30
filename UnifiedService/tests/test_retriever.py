from __future__ import annotations

import pytest

from services.chat.rag.query_pipeline import retriever


@pytest.mark.asyncio
async def test_retrieve_elasticsearch_returns_empty_results_on_provider_error(monkeypatch):
    def failing_bm25_search_elasticsearch(**_kwargs):
        raise RuntimeError("ApiError(503, resource unavailable)")

    monkeypatch.setattr(
        retriever,
        "bm25_search_elasticsearch",
        failing_bm25_search_elasticsearch,
    )

    results = await retriever.retrieve_elasticsearch(
        query="what is hypertension?",
        top_k=3,
        index_name="medical",
        es_url="http://localhost:9200",
        boost_factor=1.0,
        match_type="best_fields",
    )

    assert results == []
