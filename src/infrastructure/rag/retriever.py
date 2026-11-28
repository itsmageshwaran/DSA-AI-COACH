"""Hybrid RAG retriever combining dense vector search with genuine BM25 keyword matching and Redis caching."""

from __future__ import annotations

import hashlib
import math
import re

from src.infrastructure.cache.cache import Cache
from src.infrastructure.cache.keys import CacheKey
from src.infrastructure.rag.corpus import CANONICAL_DSA_DOCUMENTS
from src.infrastructure.vector.schemas import SearchResult, VectorDocument
from src.infrastructure.vector.store import vector_store


class BM25Scorer:
    """Standard Okapi BM25 implementation for text ranking."""

    def __init__(self, documents: list[VectorDocument], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_count = len(documents)
        self.doc_tokens: dict[str, list[str]] = {}
        self.doc_lengths: dict[str, int] = {}
        self.doc_freqs: dict[str, int] = {}

        total_length = 0
        for doc in documents:
            tokens = self._tokenize(doc.text)
            self.doc_tokens[doc.id] = tokens
            self.doc_lengths[doc.id] = len(tokens)
            total_length += len(tokens)

            # Document frequency for each unique term
            unique_tokens = set(tokens)
            for t in unique_tokens:
                self.doc_freqs[t] = self.doc_freqs.get(t, 0) + 1

        self.avg_doc_len = (total_length / max(1, self.doc_count)) if self.doc_count > 0 else 1.0

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """Normalize and tokenize text into words."""
        return re.findall(r"\b[a-zA-Z0-9_]+\b", text.lower())

    def idf(self, term: str) -> float:
        """Calculate Lucene/BM25 inverse document frequency."""
        df = self.doc_freqs.get(term, 0)
        return math.log(1.0 + (self.doc_count - df + 0.5) / (df + 0.5))

    def score(self, query: str, doc_id: str) -> float:
        """Compute BM25 score for query against document id."""
        tokens = self.doc_tokens.get(doc_id)
        if not tokens:
            return 0.0

        query_terms = self._tokenize(query)
        if not query_terms:
            return 0.0

        doc_len = self.doc_lengths.get(doc_id, 0)
        # Term frequencies in document
        tf_map: dict[str, int] = {}
        for t in tokens:
            tf_map[t] = tf_map.get(t, 0) + 1

        score = 0.0
        for term in query_terms:
            if term not in tf_map:
                continue
            tf = tf_map[term]
            term_idf = self.idf(term)
            numerator = tf * (self.k1 + 1.0)
            denominator = tf + self.k1 * (1.0 - self.b + self.b * (doc_len / self.avg_doc_len))
            score += term_idf * (numerator / denominator)

        # Normalize score into range [0.0, 1.0]
        max_possible = len(query_terms) * 4.0
        return min(1.0, max(0.0, score / max(1.0, max_possible)))


class HybridRAGRetriever:
    """Hybrid RAG retriever combining dense vector search, BM25 scoring, and caching."""

    def __init__(self, relevance_threshold: float = 0.15) -> None:
        self.store = vector_store
        self.relevance_threshold = relevance_threshold
        self._bm25: BM25Scorer | None = None
        self._is_seeded = False
        self._seeded_model_id: str | None = None
        self.cache = Cache()

    async def seed_knowledge_base(self) -> None:
        """Seed vector store and BM25 index with canonical DSA corpus, ensuring model alignment."""
        svc = self.store.embedding_service
        if not self._is_seeded or self._seeded_model_id != svc.model_identifier:
            await self.store.add_documents(CANONICAL_DSA_DOCUMENTS, service=svc)
            self._bm25 = BM25Scorer(CANONICAL_DSA_DOCUMENTS)
            self._is_seeded = True
            self._seeded_model_id = svc.model_identifier

    async def retrieve(self, query: str, top_k: int = 3, use_cache: bool = True) -> list[SearchResult]:
        """Perform hybrid RAG retrieval combining dense vector similarity and BM25 score.

        Applies a relevance threshold to filter out weak or unrelated matches.
        """
        if not query or not query.strip():
            return []

        await self.seed_knowledge_base()

        query_clean = query.strip()
        corpus_version = "v16"
        svc = self.store.embedding_service
        signature = (
            f"c_{corpus_version}:m_{svc.model_identifier}:d_{svc.dimension}:"
            f"k_{top_k}:t_{self.relevance_threshold}"
        )
        query_hash = hashlib.sha256(f"{signature}:{query_clean.lower()}".encode()).hexdigest()[:16]
        cache_key = CacheKey.custom("rag", f"query:{query_hash}")

        # 1. Check Redis Cache
        if use_cache:
            try:
                cached = await self.cache.get(cache_key)
                if cached and isinstance(cached, list):
                    # Reconstruct SearchResult list from cache
                    return [
                        SearchResult(
                            document=VectorDocument(**item["document"]),
                            score=item["score"],
                        )
                        for item in cached
                    ]
            except Exception:
                pass  # Transparent degraded mode when Redis is unavailable

        # 2. Vector search (canonical corpus only unless explicitly scoped in upload search)
        vector_results = await self.store.search(
            query_clean,
            top_k=top_k * 3,
            service=svc,
            include_user_uploads=False,
        )

        # 3. Hybrid score combining dense cosine similarity and BM25
        hybrid_results: list[SearchResult] = []
        for res in vector_results:
            bm25_score = self._bm25.score(query_clean, res.document.id) if self._bm25 else 0.0
            # Hybrid ensemble: 60% semantic vector + 40% BM25 keyword score
            hybrid_score = round(0.6 * max(0.0, res.score) + 0.4 * bm25_score, 4)

            # Apply relevance threshold
            if hybrid_score >= self.relevance_threshold:
                # Attach retrieval metadata to document
                res.document.metadata["embedding_model"] = svc.model_identifier
                res.document.metadata["embedding_dimension"] = svc.dimension
                res.document.metadata["is_semantic"] = svc.is_semantic
                res.document.metadata["retrieval_strategy"] = (
                    "semantic_neural" if svc.is_semantic else "lexical_hash_fallback"
                )
                hybrid_results.append(SearchResult(document=res.document, score=hybrid_score))

        hybrid_results.sort(key=lambda r: r.score, reverse=True)
        final_results = hybrid_results[:top_k]

        # 4. Save to Cache with 1 hour TTL
        if use_cache and final_results:
            try:
                cache_payload = [
                    {
                        "document": {
                            "id": r.document.id,
                            "text": r.document.text,
                            "metadata": r.document.metadata,
                        },
                        "score": r.score,
                    }
                    for r in final_results
                ]
                await self.cache.set(cache_key, cache_payload, ttl=3600)
            except Exception:
                pass

        return final_results


rag_retriever = HybridRAGRetriever()
