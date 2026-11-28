"""Embedding generator, vector math utilities, and semantic/lexical provider implementations.

Supports:
- Learned dense neural semantic embeddings via OpenAI API (text-embedding-3-small, 1536d)
- Lexical subword token n-gram feature hashing baseline (subword-hash-128d)
- Deterministic pseudo-random test embeddings (SHA-256, 128d)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import hashlib
import math
import re
from typing import Any

from src.core.logging.logger import logger


class EmbeddingError(Exception):
    """Base exception for vector embedding failures."""


class EmbeddingConfigurationError(EmbeddingError):
    """Raised when an embedding provider lacks required API credentials."""


class EmbeddingProviderError(EmbeddingError):
    """Raised when an upstream embedding provider API call fails."""


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Calculate cosine similarity score between two dense vectors."""
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0

    dot_product = sum(a * b for a, b in zip(v1, v2, strict=False))
    norm_a = math.sqrt(sum(a * a for a in v1))
    norm_b = math.sqrt(sum(b * b for b in v2))

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    return dot_product / (norm_a * norm_b)


class BaseEmbeddingService(ABC):
    """Abstract Base Class for embedding providers."""

    @property
    @abstractmethod
    def model_identifier(self) -> str:
        """Unique model identifier (e.g. 'openai-text-embedding-3-small-1536d' or 'subword-hash-128d')."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimensionality."""

    @property
    @abstractmethod
    def is_semantic(self) -> bool:
        """True if learned neural semantic embeddings; False if lexical/hash baseline."""

    @abstractmethod
    def generate_embedding(self, text: str) -> list[float]:
        """Generate a dense embedding vector for the given text."""


class SubwordHashEmbeddingService(BaseEmbeddingService):
    """Deterministic token n-gram feature hashing embedding service.

    Produces 128-dimensional L2-normalized dense feature hashing vectors.
    NOTE: This is an explicitly labelled LEXICAL FALLBACK baseline based on
    token n-gram feature hashing, NOT a trained neural semantic model.
    For neural semantic retrieval, use OpenAIEmbeddingService.
    """

    def __init__(self, dimension: int = 128) -> None:
        self._dimension = dimension
        self._model_identifier = f"subword-hash-{dimension}d"

    @property
    def model_identifier(self) -> str:
        """Return the stable identifier for this embedding model."""
        return self._model_identifier

    @property
    def dimension(self) -> int:
        """Return the number of dimensions in generated vectors."""
        return self._dimension

    @property
    def is_semantic(self) -> bool:
        """Return whether this provider produces learned semantic vectors."""
        return False

    def _tokenize(self, text: str) -> list[str]:
        """Normalize and tokenize text into lowercase words and 3-char ngrams."""
        clean = re.sub(r"[^\w\s]", " ", text.lower())
        words = clean.split()
        tokens: list[str] = list(words)
        for word in words:
            if len(word) >= 3:
                for i in range(len(word) - 2):
                    tokens.append(word[i : i + 3])
        return tokens

    def generate_embedding(self, text: str) -> list[float]:
        """Generate a dense feature hashing vector embedding."""
        if not text or not text.strip():
            return [0.0] * self._dimension

        tokens = self._tokenize(text)
        if not tokens:
            return [0.0] * self._dimension

        vector = [0.0] * self._dimension

        for token in tokens:
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
            idx = h % self._dimension
            sign = 1.0 if (h >> 16) & 1 else -1.0
            weight = 1.0 if len(token) > 3 else 0.4
            vector[idx] += sign * weight

        norm = math.sqrt(sum(x * x for x in vector))
        if norm > 0.0:
            vector = [x / norm for x in vector]

        return vector


class OpenAIEmbeddingService(BaseEmbeddingService):
    """Learned neural semantic embedding service via OpenAI API (text-embedding-3-small).

    Produces 1536-dimensional learned dense semantic embeddings.
    Requires configured DSA_OPENAI_API_KEY (or OPENAI_API_KEY).
    Records token usage to AIUsageTracker under task_type='EMBEDDING'.
    """

    def __init__(self, model: str = "text-embedding-3-small", timeout: float = 10.0) -> None:
        self.model_name = model
        self._dimension = 1536
        self._model_identifier = f"openai-{model}-{self._dimension}d"
        self.timeout = timeout

    @property
    def model_identifier(self) -> str:
        """Return the stable identifier for this embedding model."""
        return self._model_identifier

    @property
    def dimension(self) -> int:
        """Return the number of dimensions in generated vectors."""
        return self._dimension

    @property
    def is_semantic(self) -> bool:
        """Return whether this provider produces learned semantic vectors."""
        return True

    def generate_embedding(self, text: str) -> list[float]:
        """Generate learned 1536-dimensional semantic embedding via OpenAI API."""
        if not text or not text.strip():
            return [0.0] * self._dimension

        from src.core.config.settings import settings

        api_key = settings.openai_api_key
        if not api_key or api_key.strip() in ("", "mock-key"):
            msg = "OpenAI embedding provider is unconfigured. Set DSA_OPENAI_API_KEY or OPENAI_API_KEY."
            raise EmbeddingConfigurationError(msg)

        import httpx

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={
                        "Authorization": f"Bearer {api_key.strip()}",
                        "Content-Type": "application/json",
                    },
                    json={"input": text, "model": self.model_name},
                )
                if res.status_code != 200:
                    sanitized_body = res.text.replace(api_key.strip(), "[REDACTED]")[:250]
                    msg = f"OpenAI embedding provider returned HTTP {res.status_code}: {sanitized_body}"
                    raise EmbeddingProviderError(msg)

                data = res.json()
                embedding: list[float] = [float(val) for val in data["data"][0]["embedding"]]

                # Usage & Telemetry attribution
                usage_info = data.get("usage", {})
                tokens = usage_info.get("total_tokens") or max(1, len(text.split()))

                try:
                    from src.infrastructure.ai.telemetry import usage_tracker

                    usage_tracker.record_usage(
                        provider="openai",
                        model=self.model_name,
                        prompt_tokens=tokens,
                        completion_tokens=0,
                        latency_ms=0.0,
                        task_type="EMBEDDING",
                        user_id=None,
                        is_estimated=False,
                    )
                except Exception as tel_err:
                    logger.debug(f"Telemetry recording skipped for embeddings: {tel_err}")

                return embedding

        except httpx.RequestError as exc:
            sanitized_exc = str(exc).replace(api_key.strip(), "[REDACTED]")
            msg = f"OpenAI embedding network error: {sanitized_exc}"
            raise EmbeddingProviderError(msg) from exc


class DeterministicTestEmbeddingService(BaseEmbeddingService):
    """Explicitly labelled deterministic test double using SHA-256 for unit tests."""

    def __init__(self, dimension: int = 128) -> None:
        self._dimension = dimension
        self._model_identifier = f"test-deterministic-{dimension}d"

    @property
    def model_identifier(self) -> str:
        """Return the stable identifier for this embedding model."""
        return self._model_identifier

    @property
    def dimension(self) -> int:
        """Return the number of dimensions in generated vectors."""
        return self._dimension

    @property
    def is_semantic(self) -> bool:
        """Return whether this provider produces learned semantic vectors."""
        return True

    def generate_embedding(self, text: str) -> list[float]:
        """Generate deterministic pseudo-random vector for predictable test assertions."""
        if not text:
            return [0.0] * self._dimension

        vector: list[float] = []
        for i in range(self._dimension):
            seed = f"{text}:{i}"
            digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
            val = (int(digest[:8], 16) / 0xFFFFFFFF) * 2.0 - 1.0
            vector.append(val)

        norm = math.sqrt(sum(x * x for x in vector))
        if norm > 0:
            vector = [x / norm for x in vector]

        return vector


# Global Service Registry & Selection
_active_embedding_service: BaseEmbeddingService | None = None


def get_embedding_service(prefer_semantic: bool = True) -> BaseEmbeddingService:
    """Retrieve the currently configured embedding service.

    Returns OpenAIEmbeddingService if credentials are configured and prefer_semantic=True;
    otherwise returns SubwordHashEmbeddingService as the explicitly labelled lexical fallback.
    """
    global _active_embedding_service
    if _active_embedding_service is not None:
        return _active_embedding_service

    from src.core.config.settings import settings

    if prefer_semantic and settings.openai_api_key and settings.openai_api_key.strip() not in ("", "mock-key"):
        return OpenAIEmbeddingService()

    return SubwordHashEmbeddingService(dimension=128)


def set_embedding_service(service: BaseEmbeddingService | None) -> None:
    """Override or reset the active embedding service (used for testing and configuration changes)."""
    global _active_embedding_service
    _active_embedding_service = service


class _EmbeddingServiceProxy:
    """Dynamic proxy ensuring module-level `embedding_service` always delegates to current service."""

    def __getattr__(self, name: str) -> Any:
        return getattr(get_embedding_service(), name)

    def generate_embedding(self, text: str) -> list[float]:
        return get_embedding_service().generate_embedding(text)

    @property
    def model_identifier(self) -> str:
        return get_embedding_service().model_identifier

    @property
    def dimension(self) -> int:
        return get_embedding_service().dimension

    @property
    def is_semantic(self) -> bool:
        return get_embedding_service().is_semantic


embedding_service = _EmbeddingServiceProxy()

# Aliases for backward compatibility
SemanticEmbeddingService = SubwordHashEmbeddingService
EmbeddingService = SubwordHashEmbeddingService
