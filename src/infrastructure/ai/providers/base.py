"""Abstract base class for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from typing import Any

from src.infrastructure.ai.schemas import LLMMessage, LLMResponse


class ToolCallingUnsupportedError(Exception):
    """Raised when a provider or model does not support native function/tool calling."""


class BaseLLMProvider(ABC):
    """Abstract base LLM provider."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier name (e.g., 'openai', 'nim', 'mock')."""

    @property
    @abstractmethod
    def supported_models(self) -> list[str]:
        """List of supported model identifiers."""

    def supports_tool_calling(self, model: str | None = None) -> bool:
        """Return True if the provider/model supports native OpenAI-compatible tool calling."""
        return False

    @abstractmethod
    async def generate(
        self,
        messages: list[LLMMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = None,
        api_key_override: str | None = None,
    ) -> LLMResponse:
        """Generate complete LLM response asynchronously."""

    @abstractmethod
    def generate_stream(
        self,
        messages: list[LLMMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        api_key_override: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream LLM response tokens asynchronously."""
