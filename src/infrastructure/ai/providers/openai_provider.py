"""OpenAI LLM Provider wrapper supporting chat completions and tool calling."""

from __future__ import annotations

import time
from collections.abc import AsyncGenerator
from typing import Any, cast

from loguru import logger
from openai import AsyncOpenAI, AsyncStream, BadRequestError
from openai.types.chat import ChatCompletionChunk

from src.core.config.settings import settings
from src.core.security.crypto import sanitize_provider_error
from src.infrastructure.ai.providers.base import BaseLLMProvider, ToolCallingUnsupportedError
from src.infrastructure.ai.providers.nim_provider import _parse_tool_calls, _serialize_messages
from src.infrastructure.ai.schemas import LLMMessage, LLMResponse


class OpenAILLMProvider(BaseLLMProvider):
    """OpenAI LLM provider integration."""

    _TOOL_CAPABLE_MODELS = {"gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"}

    @property
    def name(self) -> str:
        """Provider name."""
        return "openai"

    @property
    def supported_models(self) -> list[str]:
        """Supported OpenAI model names."""
        return ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"]

    def supports_tool_calling(self, model: str | None = None) -> bool:
        """Report whether OpenAI key is configured and model supports tool calling."""
        key = (settings.openai_api_key or "").strip()
        if not key or key == "mock-key":
            return False
        selected = (model or self.supported_models[1]).lower()
        return selected in self._TOOL_CAPABLE_MODELS

    def _get_client(self, api_key_override: str | None = None) -> AsyncOpenAI | None:
        key = (api_key_override if api_key_override is not None else settings.openai_api_key or "").strip()
        if not key or key == "mock-key":
            return None
        return AsyncOpenAI(api_key=key)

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
        """Generate response via OpenAI API or report unconfigured fallback cleanly."""
        start_time = time.perf_counter()
        selected_model = model or "gpt-4o-mini"
        client = self._get_client(api_key_override)

        if not client:
            user_prompt = next((m.content for m in reversed(messages) if m.role == "user"), "")
            reply = f"OpenAI Gateway (Fallback Mode): API key not configured for '{user_prompt[:40]}...'."
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return LLMResponse(
                content=reply,
                model_name=selected_model,
                provider_name=self.name,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=round(elapsed_ms, 2),
                finish_reason="unconfigured",
                supports_tool_calling=False,
            )

        try:
            kwargs: dict[str, Any] = {
                "model": selected_model,
                "messages": _serialize_messages(messages),
                "temperature": temperature,
                "max_tokens": max_tokens or 1000,
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = tool_choice or "auto"

            response = await client.chat.completions.create(**kwargs)
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            choice = response.choices[0]
            return LLMResponse(
                content=choice.message.content or "",
                model_name=selected_model,
                provider_name=self.name,
                prompt_tokens=response.usage.prompt_tokens if response.usage else 0,
                completion_tokens=response.usage.completion_tokens if response.usage else 0,
                total_tokens=response.usage.total_tokens if response.usage else 0,
                latency_ms=round(elapsed_ms, 2),
                finish_reason=choice.finish_reason or "stop",
                tool_calls=_parse_tool_calls(getattr(choice.message, "tool_calls", None)),
                supports_tool_calling=self.supports_tool_calling(selected_model),
            )
        except BadRequestError as e:
            if tools and "tool" in str(e).lower():
                err_msg = f"OpenAI model '{selected_model}' rejected tool calls: {sanitize_provider_error(e)}"
                raise ToolCallingUnsupportedError(err_msg) from e
            logger.error(f"OpenAI bad request error: {sanitize_provider_error(e)}")
            raise
        except Exception as e:
            logger.error(f"OpenAI generation error: {sanitize_provider_error(e)}")
            raise

    async def generate_stream(
        self,
        messages: list[LLMMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        api_key_override: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream response tokens via OpenAI API."""
        selected_model = model or "gpt-4o-mini"
        client = self._get_client(api_key_override)
        if not client:
            msg = "OpenAI API key is not configured."
            raise RuntimeError(msg)

        stream = cast(
            AsyncStream[ChatCompletionChunk],
            await client.chat.completions.create(
                model=selected_model,
                messages=_serialize_messages(messages),  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens or 1000,
                stream=True,
            ),
        )
        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta.content is not None:
                yield delta.content
