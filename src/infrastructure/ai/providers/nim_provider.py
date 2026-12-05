"""NVIDIA NIM LLM Provider wrapper with OpenAI-compatible tool calling."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator
from typing import Any, cast

from loguru import logger
from openai import AsyncOpenAI, AsyncStream, BadRequestError
from openai.types.chat import ChatCompletionChunk

from src.core.config.settings import settings
from src.core.security.crypto import sanitize_provider_error
from src.infrastructure.ai.providers.base import BaseLLMProvider, ToolCallingUnsupportedError
from src.infrastructure.ai.schemas import LLMMessage, LLMResponse, ToolCall


def _serialize_messages(messages: list[LLMMessage]) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for msg in messages:
        payload: dict[str, Any] = {"role": msg.role, "content": msg.content}
        if msg.tool_calls:
            payload["tool_calls"] = msg.tool_calls
        if msg.tool_call_id:
            payload["tool_call_id"] = msg.tool_call_id
        if msg.name:
            payload["name"] = msg.name
        formatted.append(payload)
    return formatted


def _parse_tool_calls(raw_calls: Any) -> list[ToolCall]:
    parsed: list[ToolCall] = []
    if not raw_calls:
        return parsed
    for tc in raw_calls:
        fn = getattr(tc, "function", None)
        if not fn:
            continue
        raw_args = getattr(fn, "arguments", "{}") or "{}"
        try:
            args_dict = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
        except Exception:
            args_dict = {"_raw_arguments": str(raw_args)}
        parsed.append(
            ToolCall(
                id=str(getattr(tc, "id", "")),
                name=str(getattr(fn, "name", "")),
                arguments=args_dict if isinstance(args_dict, dict) else {},
            )
        )
    return parsed


class NimLLMProvider(BaseLLMProvider):
    """NVIDIA NIM LLM provider integration."""

    _TOOL_CAPABLE_MODELS = {
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "nvidia/nemotron-3-ultra-550b-a55b",
        "mistralai/mistral-large-4-1t-a52b",
    }

    @property
    def name(self) -> str:
        """Provider name."""
        return "nim"

    @property
    def supported_models(self) -> list[str]:
        """Supported active NVIDIA NIM model names."""
        return [
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "mistralai/mistral-large-4-1t-a52b",
        ]

    def supports_tool_calling(self, model: str | None = None) -> bool:
        """Report whether NIM API key is configured and target model supports tool calling."""
        if not settings.nim_api_key:
            return False
        selected = (model or self.supported_models[0]).lower()
        return selected in self._TOOL_CAPABLE_MODELS

    def _get_client(self, api_key_override: str | None = None) -> AsyncOpenAI | None:
        """Get an initialized AsyncOpenAI client configured for NIM."""
        key = (api_key_override if api_key_override is not None else settings.nim_api_key or "").strip()
        if not key:
            return None
        return AsyncOpenAI(
            base_url=settings.nim_base_url,
            api_key=key,
        )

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
        """Generate response via NIM API with optional tool calling."""
        start_time = time.perf_counter()
        selected_model = model or self.supported_models[0]
        client = self._get_client(api_key_override)

        if not client:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return LLMResponse(
                content="NIM Gateway (Fallback): API Key not configured.",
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
            formatted_messages = _serialize_messages(messages)
            kwargs: dict[str, Any] = {
                "model": selected_model,
                "messages": formatted_messages,
                "temperature": temperature,
                "max_tokens": max_tokens or 1024,
                "top_p": 0.9,
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = tool_choice or "auto"

            response = await client.chat.completions.create(**kwargs)

            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            choice = response.choices[0]
            content = choice.message.content or ""
            tool_calls = _parse_tool_calls(getattr(choice.message, "tool_calls", None))

            return LLMResponse(
                content=content,
                model_name=selected_model,
                provider_name=self.name,
                prompt_tokens=response.usage.prompt_tokens if response.usage else 0,
                completion_tokens=response.usage.completion_tokens if response.usage else 0,
                total_tokens=response.usage.total_tokens if response.usage else 0,
                latency_ms=round(elapsed_ms, 2),
                finish_reason=choice.finish_reason or "stop",
                tool_calls=tool_calls,
                supports_tool_calling=self.supports_tool_calling(selected_model),
            )
        except BadRequestError as e:
            if tools and "tool" in str(e).lower():
                err_msg = f"NIM model '{selected_model}' rejected tool calls: {sanitize_provider_error(e)}"
                raise ToolCallingUnsupportedError(err_msg) from e
            logger.error(f"NIM bad request error: {sanitize_provider_error(e)}")
            raise
        except Exception as e:
            logger.error(f"NIM generation error: {sanitize_provider_error(e)}")
            raise

    async def generate_stream(
        self,
        messages: list[LLMMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        api_key_override: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream response tokens via NIM API."""
        selected_model = model or self.supported_models[0]
        client = self._get_client(api_key_override)

        if not client:
            msg = "NVIDIA NIM API key is not configured."
            raise RuntimeError(msg)

        formatted_messages = _serialize_messages(messages)

        try:
            stream = cast(
                AsyncStream[ChatCompletionChunk],
                await client.chat.completions.create(
                    model=selected_model,
                    messages=formatted_messages,  # type: ignore[arg-type]
                    temperature=temperature,
                    max_tokens=max_tokens or 1024,
                    top_p=0.9,
                    stream=True,
                ),
            )

            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content is not None:
                    yield delta.content

        except Exception as e:
            logger.error(f"NIM stream error: {sanitize_provider_error(e)}")
            raise
