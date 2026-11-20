"""Tests for Semantic Vector Embeddings, BM25 Scoring, and Hybrid RAG Retrieval."""

from __future__ import annotations

import pytest

from src.infrastructure.rag.corpus import CANONICAL_DSA_DOCUMENTS
from src.infrastructure.rag.retriever import BM25Scorer, HybridRAGRetriever
from src.infrastructure.vector.embeddings import (
    SemanticEmbeddingService,
    cosine_similarity,
)


def test_semantic_embedding_cosine_similarity() -> None:
    """Verify semantic embeddings yield high similarity for related texts and low for unrelated."""
    embedder = SemanticEmbeddingService(dimension=128)

    v_two_sum = embedder.generate_embedding("two pointers technique on sorted arrays to find target sum")
    v_pair_sum = embedder.generate_embedding("find pairs summing to target with left and right pointers")
    v_graph_bfs = embedder.generate_embedding("breadth first search using a queue for shortest path in graphs")

    sim_related = cosine_similarity(v_two_sum, v_pair_sum)
    sim_unrelated = cosine_similarity(v_two_sum, v_graph_bfs)

    assert sim_related > 0.40, f"Expected high similarity for related topics, got {sim_related}"
    assert sim_related > sim_unrelated, f"Related {sim_related} should exceed unrelated {sim_unrelated}"


def test_bm25_scorer_ranking() -> None:
    """Verify BM25 scorer ranks documents containing query keywords higher than non-matching ones."""
    scorer = BM25Scorer(CANONICAL_DSA_DOCUMENTS)

    score_sliding_window = scorer.score("sliding window minimum size subarray", "doc_sliding_window")
    score_unrelated = scorer.score("sliding window minimum size subarray", "doc_bfs_graph")

    assert score_sliding_window > 0.05
    assert score_sliding_window > score_unrelated


@pytest.mark.anyio
async def test_hybrid_rag_retriever_relevant_query() -> None:
    """Verify hybrid RAG retriever retrieves top matching document for relevant algorithmic queries."""
    retriever = HybridRAGRetriever(relevance_threshold=0.15)
    results = await retriever.retrieve("how to find cycle in linked list", top_k=2)

    assert len(results) >= 1
    top_doc_id = results[0].document.id
    assert top_doc_id == "doc_fast_slow_pointers"
    assert results[0].score >= 0.15


@pytest.mark.anyio
async def test_hybrid_rag_retriever_low_relevance_threshold() -> None:
    """Verify retriever filters out completely unrelated queries below relevance threshold."""
    retriever = HybridRAGRetriever(relevance_threshold=0.25)
    # Query completely orthogonal to DSA knowledge base
    results = await retriever.retrieve("chocolate chip cookie baking recipe ingredients oven temperature", top_k=3)

    assert len(results) == 0


@pytest.mark.anyio
async def test_hybrid_rag_caching_behavior() -> None:
    """Verify subsequent retrieval queries hit cache."""
    retriever = HybridRAGRetriever(relevance_threshold=0.15)
    query = "binary search sorted array range"

    # First retrieval (computes and caches)
    res1 = await retriever.retrieve(query, top_k=2, use_cache=True)
    assert len(res1) > 0

    # Second retrieval (should retrieve from cache seamlessly)
    res2 = await retriever.retrieve(query, top_k=2, use_cache=True)
    assert len(res2) == len(res1)
    assert res2[0].document.id == res1[0].document.id


@pytest.mark.anyio
async def test_hybrid_rag_paraphrase_and_related_queries() -> None:
    """Verify retriever handles semantic paraphrases and related algorithm queries."""
    retriever = HybridRAGRetriever(relevance_threshold=0.15)
    
    # Paraphrase 1: Floyd's Tortoise and Hare
    results_paraphrase = await retriever.retrieve("Floyd tortoise hare cycle pointer detection", top_k=2)
    assert len(results_paraphrase) >= 1
    assert results_paraphrase[0].document.id == "doc_fast_slow_pointers"

    # Related query: Subarray window
    results_window = await retriever.retrieve("longest substring contiguous window without repeating", top_k=2)
    assert len(results_window) >= 1
    assert results_window[0].document.id == "doc_sliding_window"


@pytest.mark.anyio
async def test_hybrid_rag_empty_and_whitespace_queries() -> None:
    """Verify empty or whitespace-only queries cleanly return empty list without error."""
    retriever = HybridRAGRetriever(relevance_threshold=0.15)
    assert await retriever.retrieve("") == []
    assert await retriever.retrieve("   \n\t  ") == []
