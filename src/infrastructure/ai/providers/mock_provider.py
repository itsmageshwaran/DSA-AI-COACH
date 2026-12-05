"""Mock LLM provider for offline testing and deterministic evaluation."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncGenerator
from typing import Any

from src.infrastructure.ai.providers.base import BaseLLMProvider
from src.infrastructure.ai.schemas import LLMMessage, LLMResponse, ToolCall


class MockLLMProvider(BaseLLMProvider):
    """Mock LLM provider for deterministic testing, including multi-step tool calling."""

    @property
    def name(self) -> str:
        """Provider name."""
        return "mock"

    @property
    def supported_models(self) -> list[str]:
        """Supported mock model names."""
        return ["mock-gpt-4o", "mock-claude-3-5-sonnet", "mock-local-deepseek"]

    def supports_tool_calling(self, model: str | None = None) -> bool:
        """Mock provider deterministically simulates OpenAI-compatible tool calling."""
        selected = (model or self.supported_models[0]).lower()
        return selected != "mock-no-tools"

    @staticmethod
    def _extract_code_and_prompt(user_prompt: str) -> tuple[str, str]:
        code = ""
        if "Code:\n" in user_prompt:
            part = user_prompt.split("Code:\n", 1)[1]
            code = part.split("\nLanguage:", 1)[0].strip()
        if code == "# No code provided":
            code = ""
        return code, user_prompt

    def _build_mock_tool_response(
        self,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]],
        selected_model: str,
        start_time: float,
    ) -> LLMResponse:
        first_user_prompt = next((m.content for m in messages if m.role == "user"), "")
        tool_names = {
            t["function"]["name"]
            for t in tools
            if isinstance(t, dict) and isinstance(t.get("function"), dict) and t["function"].get("name")
        }
        executed_tools = [m.name for m in messages if m.role == "tool" and m.name]
        code, _ = self._extract_code_and_prompt(first_user_prompt)
        step_calls: list[ToolCall] = []

        if not executed_tools:
            if code and "inspect_ast" in tool_names:
                step_calls.append(ToolCall(id="call_mock_ast_1", name="inspect_ast", arguments={"code": code}))
            if "retrieve_knowledge" in tool_names:
                step_calls.append(
                    ToolCall(
                        id="call_mock_rag_1",
                        name="retrieve_knowledge",
                        arguments={"query": first_user_prompt[:180], "top_k": 2},
                    )
                )
        elif "execute_code" in tool_names and code and "execute_code" not in executed_tools:
            step_calls.append(
                ToolCall(id="call_mock_exec_2", name="execute_code", arguments={"code": code, "language": "python"})
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        prompt_tokens = sum(max(1, len(m.content.split())) for m in messages)
        if step_calls:
            return LLMResponse(
                content="",
                model_name=selected_model,
                provider_name=self.name,
                prompt_tokens=prompt_tokens,
                completion_tokens=15 * len(step_calls),
                total_tokens=prompt_tokens + 15 * len(step_calls),
                latency_ms=round(elapsed_ms, 2),
                finish_reason="tool_calls",
                tool_calls=step_calls,
                supports_tool_calling=True,
            )

        tool_summaries = [f"{m.name}: {m.content[:140]}" for m in messages if m.role == "tool"]
        reply = (
            "Based on tool inspection ("
            + "; ".join(tool_summaries)
            + "), check your loop bounds and consider trading space for O(1) lookups with a hash map."
        )
        completion_tokens = len(reply.split())
        return LLMResponse(
            content=reply,
            model_name=selected_model,
            provider_name=self.name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            latency_ms=round(elapsed_ms, 2),
            finish_reason="stop",
            supports_tool_calling=True,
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
        """Generate deterministic mock LLM response or tool-call sequence."""
        start_time = time.perf_counter()
        selected_model = model or self.supported_models[0]
        system_prompt = next((m.content for m in messages if m.role == "system"), "")
        user_prompt = next((m.content for m in reversed(messages) if m.role == "user"), "")

        # Deterministic multi-step tool calling simulation when tools are supplied
        if tools and self.supports_tool_calling(selected_model) and tool_choice != "none":
            return self._build_mock_tool_response(messages, tools, selected_model, start_time)

        # Formulate intelligent mock response
        if (
            "structured json" in system_prompt.lower()
            or "socraticcoachingoutput" in system_prompt.lower()
            or "socratic dsa coach" in system_prompt.lower()
        ):
            reply = json.dumps(
                {
                    "observation": "Your current code uses a brute-force approach iterating over all possible pairs.",
                    "key_question": "Could you trade space for time by storing seen values to check complements in O(1)?",  # noqa: E501
                    "hint": (
                        "Consider using a Hash Map to store elements and their indices as you iterate through the array."  # noqa: E501
                    ),
                }
            )
        elif "socratic" in user_prompt.lower() or "socratic" in system_prompt.lower() or "hint" in user_prompt.lower():
            reply = (
                "What is the time complexity of your inner loop? "
                "Consider using a hash map or checking loop bounds for duplicate or missing elements."
            )
        elif "complexity" in user_prompt.lower():
            reply = "The current solution operates in O(N^2) time complexity and O(1) auxiliary space complexity."
        elif "review" in user_prompt.lower():
            reply = "Code structure looks clean. Recommendation: add input bounds check for empty list scenarios."
        else:
            reply = f"Mock AI Coach response to: '{user_prompt[:50]}...'"

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        prompt_tokens = sum(len(m.content.split()) for m in messages)
        completion_tokens = len(reply.split())

        return LLMResponse(
            content=reply,
            model_name=selected_model,
            provider_name=self.name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            latency_ms=round(elapsed_ms, 2),
            finish_reason="stop",
            supports_tool_calling=self.supports_tool_calling(selected_model),
        )

    async def generate_stream(
        self,
        messages: list[LLMMessage],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        api_key_override: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream mock response tokens with small artificial delays."""
        res = await self.generate(messages, model, temperature, max_tokens)
        words = res.content.split(" ")
        for word in words:
            yield word + " "
            await asyncio.sleep(0.01)
