"""Unified AI Gateway and LLM Model Router."""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import AsyncGenerator
from typing import Any, ClassVar

import openai
from loguru import logger

from src.core.config.settings import settings
from src.infrastructure.ai.circuit_breaker import breaker_registry, ProviderUnavailableException
from src.infrastructure.ai.providers.base import BaseLLMProvider
from src.infrastructure.ai.providers.mock_provider import MockLLMProvider
from src.infrastructure.ai.providers.openai_provider import OpenAILLMProvider
from src.infrastructure.ai.providers.nim_provider import NimLLMProvider
from src.infrastructure.ai.schemas import LLMMessage, LLMResponse, TaskType


class ServiceUnavailableException(Exception):
    """Raised when no provider is available to handle the request."""


class StreamInterruptedException(Exception):
    """Raised when a stream fails mid-way and cannot be retried."""


class AIGateway:
    """Unified AI Gateway orchestrating model routing, provider failover, and telemetry."""

    _task_model_map: ClassVar[dict[TaskType, tuple[str, str]]] = {
        TaskType.SOCRATIC_TUTOR: ("nim", "nvidia/nemotron-3.5-lightning-30b-a3b"),
        TaskType.CODE_REVIEW: ("nim", "nvidia/nemotron-3.5-super-vl-120b-a12b"),
        TaskType.COMPLEXITY_ANALYSIS: ("nim", "nvidia/nemotron-3.5-lightning-30b-a3b"),
        TaskType.HINT_GENERATION: ("nim", "nvidia/nemotron-3.5-lightning-30b-a3b"),
        TaskType.GENERAL_QA: ("nim", "nvidia/nemotron-3.5-lightning-30b-a3b"),
    }

    def __init__(self, default_provider: str = "mock") -> None:
        self.default_provider_name = default_provider
        self._providers: dict[str, BaseLLMProvider] = {
            "openai": OpenAILLMProvider(),
            "nim": NimLLMProvider(),
        }

        # Production Mock Isolation
        if settings.environment.lower() != "production":
            self._providers["mock"] = MockLLMProvider()
        elif self.default_provider_name == "mock":
            # If default is mock but we are in production, default to nim
            self.default_provider_name = "nim"

    def register_provider(self, provider: BaseLLMProvider) -> None:
        """Register a custom LLM provider strategy."""
        if settings.environment.lower() == "production" and provider.name.lower() == "mock":
            return
        self._providers[provider.name.lower()] = provider

    def resolve_provider_and_model(
        self,
        task_type: TaskType | None = None,
        provider_override: str | None = None,
        model_override: str | None = None,
    ) -> tuple[BaseLLMProvider, str]:
        """Resolve target provider instance and model identifier based on task type or overrides."""
        target_provider_name = provider_override or self.default_provider_name
        target_model = model_override

        if task_type and not provider_override and not model_override:
            task_provider_name, task_model = self._task_model_map.get(
                task_type, (self.default_provider_name, "mock-gpt-4o")
            )
            if self.default_provider_name == "mock" and "mock" in self._providers:
                target_provider_name = "mock"
                target_model = f"mock-{task_model}"
            else:
                target_provider_name = task_provider_name
                target_model = task_model

        provider: BaseLLMProvider
        if target_provider_name.lower() == "mock":
            if "mock" in self._providers:
                provider = self._providers["mock"]
            else:
                msg = "Mock AI provider is not available in production."
                raise ServiceUnavailableException(msg)
        else:
            found_provider = self._providers.get(target_provider_name.lower())
            if found_provider is not None:
                provider = found_provider
            else:
                # Live provider failover only; never silently substitute mock in normal application mode
                fallback_names = [
                    name
                    for name in ["nim", "openai"]
                    if name in self._providers and name != target_provider_name.lower()
                ]
                if fallback_names:
                    provider = self._providers[fallback_names[0]]
                else:
                    msg = (
                        f"AI provider '{target_provider_name}' is unavailable. "
                        "Mock substitution is disabled in normal application mode."
                    )
                    raise ServiceUnavailableException(msg)

        final_model = target_model or provider.supported_models[0]
        return provider, final_model

    def _is_retryable_error(self, e: Exception) -> bool:
        if isinstance(e, openai.RateLimitError):
            return True
        if isinstance(e, (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError)):
            return True
        if isinstance(e, openai.APIStatusError):
            status = e.status_code
            if status in [429, 502, 503, 504]:
                return True

        # Also check for any exception that has a status_code attribute
        raw_status = getattr(e, "status_code", None)
        return bool(isinstance(raw_status, int) and raw_status in [429, 502, 503, 504])

    def _get_retry_after(self, e: Exception) -> float:
        if isinstance(e, openai.RateLimitError) and e.response is not None:
            retry_after = e.response.headers.get("Retry-After")
            if retry_after:
                try:
                    return float(retry_after)
                except ValueError:
                    pass
        return 0.0

    async def _execute_with_resilience(
        self,
        provider: BaseLLMProvider,
        func: Any,
        timeout: float,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        breaker = breaker_registry.get_breaker(provider.name)

        max_retries = 3
        base_delay = 1.0

        for attempt in range(max_retries + 1):
            if not breaker.can_execute():
                logger.error(f"Circuit OPEN for provider {provider.name}.")
                msg = f"Provider {provider.name} circuit is OPEN."
                raise ProviderUnavailableException(msg)

            try:
                result = await asyncio.wait_for(func(*args, **kwargs), timeout=timeout)
                breaker.record_success()
                return result
            except TimeoutError:
                e: Exception = openai.APITimeoutError(request=None)  # type: ignore[arg-type]
            except Exception as e_actual:
                e = e_actual

            breaker.record_failure()
            is_retryable = self._is_retryable_error(e)
            status_code = getattr(e, "status_code", "N/A")

            logger.error(
                f"Provider failure. provider_name={provider.name}, "
                f"attempt_number={attempt + 1}, status_code={status_code}, error={e}"
            )

            if attempt == max_retries or not is_retryable:
                raise e

            retry_after = self._get_retry_after(e)
            delay = retry_after if retry_after > 0 else (base_delay * (2**attempt)) + random.uniform(0, 1)

            logger.info(f"Retrying provider {provider.name} in {delay:.2f}s...")
            await asyncio.sleep(delay)

        msg = f"Provider {provider.name} exhausted retries."
        raise ProviderUnavailableException(msg)

    def get_capabilities(
        self,
        task_type: TaskType | None = None,
        provider: str | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Inspect resolved provider/model capabilities honestly without fabricating support."""
        resolved_provider, resolved_model = self.resolve_provider_and_model(
            task_type=task_type,
            provider_override=provider,
            model_override=model,
        )
        return {
            "provider": resolved_provider.name,
            "model": resolved_model,
            "supports_tool_calling": resolved_provider.supports_tool_calling(resolved_model),
            "available_providers": sorted(self._providers.keys()),
        }

    async def generate(
        self,
        messages: list[LLMMessage],
        task_type: TaskType | None = None,
        provider: str | None = None,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        user_id: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = None,
    ) -> LLMResponse:
        """Dispatch generation request through resolved provider strategy."""
        resolved_provider, resolved_model = self.resolve_provider_and_model(
            task_type=task_type,
            provider_override=provider,
            model_override=model,
        )

        extra_kwargs: dict[str, Any] = {}
        if tools is not None:
            extra_kwargs["tools"] = tools
        if tool_choice is not None:
            extra_kwargs["tool_choice"] = tool_choice

        try:
            resp: LLMResponse = await self._execute_with_resilience(
                resolved_provider,
                resolved_provider.generate,
                15.0,
                messages=messages,
                model=resolved_model,
                temperature=temperature,
                max_tokens=max_tokens,
                **extra_kwargs,
            )
            from src.infrastructure.ai.telemetry import record_llm_telemetry

            if hasattr(resp, "provider_name"):
                record_llm_telemetry(resp, user_id=user_id, task_type=task_type.value if task_type else None)
            return resp
        except Exception as e:
            logger.error(f"Failed to generate response using {resolved_provider.name}: {e}")

            # Failover across non-mock providers without masking unconfigured credentials
            fallback_providers = [
                p for p in self._providers.values() if p.name != resolved_provider.name and p.name != "mock"
            ]
            for fallback in fallback_providers:
                logger.info(f"Failing over to {fallback.name}")
                try:
                    fallback_resp: LLMResponse = await self._execute_with_resilience(
                        fallback,
                        fallback.generate,
                        15.0,
                        messages=messages,
                        model=fallback.supported_models[0],
                        temperature=temperature,
                        max_tokens=max_tokens,
                        **extra_kwargs,
                    )
                    if getattr(fallback_resp, "finish_reason", None) == "unconfigured":
                        logger.warning(f"Skipping unconfigured failover provider {fallback.name}")
                        continue
                    from src.infrastructure.ai.telemetry import record_llm_telemetry

                    if hasattr(fallback_resp, "provider_name"):
                        record_llm_telemetry(
                            fallback_resp, user_id=user_id, task_type=task_type.value if task_type else None
                        )
                    return fallback_resp
                except Exception as e_fallback:
                    logger.error(f"Failover to {fallback.name} also failed: {e_fallback}")

            msg = "All available LLM providers failed."
            raise ServiceUnavailableException(msg) from e

    @staticmethod
    def _record_stream_usage(
        resolved_provider: BaseLLMProvider,
        resolved_model: str,
        messages: list[LLMMessage],
        chunks: list[str],
        elapsed_ms: float,
        task_type: TaskType | None,
        user_id: str | None,
    ) -> None:
        full_stream_text = "".join(chunks)
        prompt_toks = sum(max(1, len(m.content.split())) for m in messages)
        comp_toks = max(1, len(full_stream_text.split()))
        from src.infrastructure.ai.telemetry import usage_tracker

        usage_tracker.record_usage(
            provider=resolved_provider.name,
            model=resolved_model,
            prompt_tokens=prompt_toks,
            completion_tokens=comp_toks,
            latency_ms=round(elapsed_ms, 2),
            task_type=task_type.value if task_type else None,
            user_id=user_id,
            is_estimated=True,
        )

    async def generate_stream(
        self,
        messages: list[LLMMessage],
        task_type: TaskType | None = None,
        provider: str | None = None,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        user_id: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream generation response tokens through resolved provider strategy."""
        resolved_provider, resolved_model = self.resolve_provider_and_model(
            task_type=task_type,
            provider_override=provider,
            model_override=model,
        )

        breaker = breaker_registry.get_breaker(resolved_provider.name)
        max_retries = 3
        base_delay = 1.0
        stream_started = False

        for attempt in range(max_retries + 1):
            if not breaker.can_execute():
                logger.error(f"Circuit OPEN for provider {resolved_provider.name}.")
                if stream_started:
                    open_msg = "Stream interrupted and circuit is OPEN."
                    raise StreamInterruptedException(open_msg)
                unavail_msg = f"Provider {resolved_provider.name} circuit is OPEN."
                raise ProviderUnavailableException(unavail_msg)

            try:
                gen = resolved_provider.generate_stream(
                    messages=messages,
                    model=resolved_model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )

                full_stream_chunks: list[str] = []
                start_stream_time = time.perf_counter()

                try:
                    first_chunk = await asyncio.wait_for(gen.__anext__(), timeout=10.0)
                    stream_started = True
                    breaker.record_success()
                    full_stream_chunks.append(first_chunk)
                    yield first_chunk
                except StopAsyncIteration:
                    breaker.record_success()
                    return
                except TimeoutError as timeout_err:
                    raise openai.APITimeoutError(request=None) from timeout_err  # type: ignore[arg-type]

                async for chunk in gen:
                    full_stream_chunks.append(chunk)
                    yield chunk

                elapsed_ms = (time.perf_counter() - start_stream_time) * 1000.0
                self._record_stream_usage(
                    resolved_provider, resolved_model, messages, full_stream_chunks, elapsed_ms, task_type, user_id
                )
                return

            except Exception as e_actual:
                e: Exception = (
                    openai.APITimeoutError(request=None)  # type: ignore[arg-type]
                    if isinstance(e_actual, asyncio.TimeoutError)
                    else e_actual
                )
                status_code = getattr(e, "status_code", "N/A")
                logger.error(
                    f"Provider stream failure. provider_name={resolved_provider.name}, "
                    f"attempt_number={attempt + 1}, stream_started={stream_started}, "
                    f"status_code={status_code}, error={e}"
                )
                breaker.record_failure()

                if stream_started:
                    logger.error("Stream failed mid-flight. Cannot retry.")
                    interrupted_msg = "Stream interrupted mid-flight."
                    raise StreamInterruptedException(interrupted_msg) from e

                if attempt == max_retries or not self._is_retryable_error(e):
                    raise

                retry_after = self._get_retry_after(e)
                delay = retry_after if retry_after > 0 else (base_delay * (2**attempt)) + random.uniform(0, 1)
                logger.info(f"Retrying provider {resolved_provider.name} stream in {delay:.2f}s...")
                await asyncio.sleep(delay)

        exhausted_msg = "Stream generation failed after retries."
        raise ServiceUnavailableException(exhausted_msg)


ai_gateway = AIGateway(default_provider=settings.ai_default_provider)
