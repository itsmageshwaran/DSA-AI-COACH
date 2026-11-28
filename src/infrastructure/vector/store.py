"""Vector Store implementations supporting dense vector similarity search and model-safe indexing."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.core.logging.logger import logger
from src.infrastructure.vector.embeddings import (
    BaseEmbeddingService,
    cosine_similarity,
    get_embedding_service,
)
from src.infrastructure.vector.schemas import SearchResult, VectorDocument


class BaseVectorStore(ABC):
    """Abstract Vector Store interface."""

    @abstractmethod
    async def add_documents(
        self, documents: list[VectorDocument], service: BaseEmbeddingService | None = None
    ) -> None:
        """Add documents to vector index."""

    @abstractmethod
    async def search(
        self, query: str, top_k: int = 3, service: BaseEmbeddingService | None = None
    ) -> list[SearchResult]:
        """Search vector store by similarity to query text."""


class InMemoryVectorStore(BaseVectorStore):
    """In-Memory vector store with automatic dimension verification and model alignment.

    Guarantees that stored vectors match the active embedding service's model identifier
    and dimensionality. Re-indexes outdated documents on demand to prevent cross-model
    vector comparisons.
    """

    def __init__(self, embedding_service: BaseEmbeddingService | None = None) -> None:
        self._custom_service = embedding_service
        self._documents: dict[str, VectorDocument] = {}
        self._doc_model_ids: dict[str, str] = {}
        self._doc_dimensions: dict[str, int] = {}

    @property
    def embedding_service(self) -> BaseEmbeddingService:
        """Active embedding service for this store."""
        if self._custom_service is not None:
            return self._custom_service
        return get_embedding_service()

    async def add_documents(
        self, documents: list[VectorDocument], service: BaseEmbeddingService | None = None
    ) -> None:
        """Add documents and ensure embeddings match the target model and dimension."""
        svc = service or self.embedding_service

        for doc in documents:
            stored_model = self._doc_model_ids.get(doc.id) or doc.metadata.get("embedding_model")
            stored_dim = self._doc_dimensions.get(doc.id) or doc.metadata.get("embedding_dimension")

            # Check if embedding needs generation or re-indexing
            needs_embedding = (
                not doc.embedding
                or stored_model != svc.model_identifier
                or stored_dim != svc.dimension
                or len(doc.embedding) != svc.dimension
            )

            if needs_embedding:
                doc.embedding = svc.generate_embedding(doc.text)
                doc.metadata["embedding_model"] = svc.model_identifier
                doc.metadata["embedding_dimension"] = svc.dimension
                doc.metadata["is_semantic"] = svc.is_semantic

            self._documents[doc.id] = doc
            self._doc_model_ids[doc.id] = svc.model_identifier
            self._doc_dimensions[doc.id] = svc.dimension

    async def search(
        self,
        query: str,
        top_k: int = 3,
        service: BaseEmbeddingService | None = None,
        owner_user_id: str | None = None,
        include_user_uploads: bool = False,
    ) -> list[SearchResult]:
        """Perform cosine similarity vector search over permitted documents with model alignment."""
        if not self._documents:
            return []

        svc = service or self.embedding_service

        # Re-index any documents that belong to a different model or dimension
        for doc_id, doc in list(self._documents.items()):
            stored_model = self._doc_model_ids.get(doc_id)
            stored_dim = self._doc_dimensions.get(doc_id)

            if (
                stored_model != svc.model_identifier
                or stored_dim != svc.dimension
                or len(doc.embedding) != svc.dimension
            ):
                logger.info(
                    f"Re-indexing document '{doc_id}' for model '{svc.model_identifier}' "
                    f"({svc.dimension}d, prev: {stored_model})"
                )
                doc.embedding = svc.generate_embedding(doc.text)
                doc.metadata["embedding_model"] = svc.model_identifier
                doc.metadata["embedding_dimension"] = svc.dimension
                doc.metadata["is_semantic"] = svc.is_semantic
                self._doc_model_ids[doc_id] = svc.model_identifier
                self._doc_dimensions[doc_id] = svc.dimension

        query_vector = svc.generate_embedding(query)
        results: list[SearchResult] = []

        for doc in self._documents.values():
            is_upload = doc.metadata.get("source") == "user_upload"
            if is_upload and (
                not include_user_uploads or not owner_user_id or doc.metadata.get("owner_user_id") != owner_user_id
            ):
                continue
            score = cosine_similarity(query_vector, doc.embedding)
            results.append(SearchResult(document=doc, score=round(score, 4)))

        # Sort descending by score
        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]

    def delete_documents(self, doc_ids: list[str]) -> int:
        """Remove documents and their embedding metadata by ID."""
        removed = 0
        for doc_id in doc_ids:
            if doc_id in self._documents:
                self._documents.pop(doc_id, None)
                removed += 1
            self._doc_model_ids.pop(doc_id, None)
            self._doc_dimensions.pop(doc_id, None)
        return removed

    def clear(self) -> None:
        """Clear all indexed documents and metadata."""
        self._documents.clear()
        self._doc_model_ids.clear()
        self._doc_dimensions.clear()


vector_store = InMemoryVectorStore()
