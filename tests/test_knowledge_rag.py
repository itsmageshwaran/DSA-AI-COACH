"""Unit and integration test suite for Vector Store, Hybrid RAG Retriever, Memory Store, and Knowledge APIs."""

from __future__ import annotations

import pytest
from fastapi import status
from httpx import AsyncClient

from src.infrastructure.memory.store import memory_store
from src.infrastructure.rag.retriever import rag_retriever
from src.infrastructure.vector.embeddings import cosine_similarity, embedding_service
from src.infrastructure.vector.schemas import VectorDocument
from src.infrastructure.vector.store import InMemoryVectorStore


def test_embedding_service_and_cosine_similarity() -> None:
    """Verify EmbeddingService output dimension and cosine similarity math."""
    v1 = embedding_service.generate_embedding("two sum array search")
    v2 = embedding_service.generate_embedding("two sum array search")
    v3 = embedding_service.generate_embedding("completely unrelated text string")

    assert len(v1) == 128
    assert abs(cosine_similarity(v1, v2) - 1.0) < 1e-4
    assert cosine_similarity(v1, v3) < 1.0


@pytest.mark.anyio
async def test_in_memory_vector_store() -> None:
    """Verify InMemoryVectorStore document addition and vector similarity search."""
    store = InMemoryVectorStore()
    docs = [
        VectorDocument(id="1", text="Binary search on sorted array"),
        VectorDocument(id="2", text="Depth first search on graph tree"),
    ]
    await store.add_documents(docs)

    results = await store.search("binary search", top_k=1)
    assert len(results) == 1
    assert results[0].document.id == "1"


@pytest.mark.anyio
async def test_hybrid_rag_retriever() -> None:
    """Verify HybridRAGRetriever combines dense similarity and keyword matching."""
    results = await rag_retriever.retrieve("sliding window contiguous array", top_k=2)
    assert len(results) > 0
    top_doc = results[0].document
    assert "Sliding Window" in top_doc.text or "doc_sliding_window" in top_doc.id


def test_conversation_memory_store() -> None:
    """Verify ConversationMemoryStore turns accumulation and sliding window summarization."""
    session_id = "test_sess_100"
    memory_store.clear(session_id)

    memory_store.add_turn(session_id, "user", "What is Big-O?")
    memory_store.add_turn(session_id, "assistant", "Big-O characterizes upper bound execution time.")
    memory_store.add_turn(session_id, "user", "Give me an example.")
    memory_store.add_turn(session_id, "assistant", "O(N) for linear array scan.")

    history = memory_store.get_history(session_id)
    assert len(history) == 4

    # Add extra turns to trigger window threshold
    for i in range(5):
        memory_store.add_turn(session_id, "user", f"Followup question {i}")
        memory_store.add_turn(session_id, "assistant", f"Answer {i}")

    context = memory_store.get_summarized_context(session_id, max_turns=4)
    assert "Summary of previous" in context
    assert "User: Followup question 4" in context


@pytest.mark.anyio
async def test_knowledge_api_search(client: AsyncClient) -> None:
    """Verify POST /api/v1/knowledge/search endpoint."""
    payload = {
        "query": "Hash map O(1) lookup",
        "top_k": 2,
    }
    response = await client.post("/api/v1/knowledge/search", json=payload)
    assert response.status_code == status.HTTP_200_OK

    data = response.json()
    assert "results" in data
    assert len(data["results"]) > 0
    assert data["query"] == payload["query"]


@pytest.mark.anyio
async def test_knowledge_api_index(client: AsyncClient) -> None:
    """Verify POST /api/v1/knowledge/index endpoint."""
    payload = {
        "id": "custom_doc_101",
        "text": "Trie prefix tree data structure for autocomplete string search.",
        "metadata": {"concept": "Trees", "topic": "Trie"},
    }
    response = await client.post("/api/v1/knowledge/index", json=payload)
    assert response.status_code == status.HTTP_201_CREATED

    data = response.json()
    assert data["indexed_id"] == "custom_doc_101"
    assert data["status"] == "success"


def test_embedding_services_classification_and_errors() -> None:
    """Verify embedding services classification, dimensions, and unconfigured errors."""
    from src.infrastructure.vector.embeddings import (
        EmbeddingConfigurationError,
        OpenAIEmbeddingService,
        SubwordHashEmbeddingService,
    )

    # 1. Lexical baseline
    lex_svc = SubwordHashEmbeddingService(dimension=128)
    assert lex_svc.dimension == 128
    assert lex_svc.model_identifier == "subword-hash-128d"
    assert lex_svc.is_semantic is False
    v_lex = lex_svc.generate_embedding("hello world")
    assert len(v_lex) == 128

    # 2. Neural semantic service without API key raises EmbeddingConfigurationError
    openai_svc = OpenAIEmbeddingService(model="text-embedding-3-small")
    assert openai_svc.dimension == 1536
    assert openai_svc.model_identifier == "openai-text-embedding-3-small-1536d"
    assert openai_svc.is_semantic is True

    from unittest.mock import patch
    with patch("src.core.config.settings.settings.openai_api_key", None):
        with pytest.raises(EmbeddingConfigurationError) as exc_info:
            openai_svc.generate_embedding("test query")
        assert "unconfigured" in str(exc_info.value)


@pytest.mark.anyio
async def test_vector_store_model_alignment_and_reindexing() -> None:
    """Verify vector store safely detects model/dimension changes and prevents incompatible comparisons."""
    from src.infrastructure.vector.embeddings import (
        DeterministicTestEmbeddingService,
        SubwordHashEmbeddingService,
    )

    store = InMemoryVectorStore()
    docs = [
        VectorDocument(id="doc_1", text="Sliding window maximum in contiguous subarray"),
        VectorDocument(id="doc_2", text="Binary search on ordered array"),
    ]

    # Index first with 128d lexical hashing
    hash_svc = SubwordHashEmbeddingService(dimension=128)
    await store.add_documents(docs, service=hash_svc)
    assert len(store._documents["doc_1"].embedding) == 128
    assert store._doc_model_ids["doc_1"] == "subword-hash-128d"

    # Search using a test service with different dimension (e.g. 64d)
    test_svc = DeterministicTestEmbeddingService(dimension=64)
    results = await store.search("contiguous array", top_k=1, service=test_svc)

    assert len(results) == 1
    # Document should have been re-indexed automatically to 64d matching the query
    assert len(store._documents["doc_1"].embedding) == 64
    assert store._doc_model_ids["doc_1"] == "test-deterministic-64d"
    assert len(results[0].document.embedding) == 64


@pytest.mark.anyio
async def test_hybrid_rag_labels_and_cache_key_signature() -> None:
    """Verify HybridRAGRetriever labels retrieval strategy and includes model in cache key."""
    from src.infrastructure.rag.retriever import HybridRAGRetriever

    retriever = HybridRAGRetriever(relevance_threshold=0.1)
    results = await retriever.retrieve("two sum array indices target", top_k=2)

    assert len(results) > 0
    top = results[0]
    # Check explicitly labelled retrieval strategy
    assert top.document.metadata.get("retrieval_strategy") == "lexical_hash_fallback"
    assert top.document.metadata.get("is_semantic") is False
    assert "subword-hash-128d" in top.document.metadata.get("embedding_model", "")

