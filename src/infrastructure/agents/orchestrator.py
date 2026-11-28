"""Autonomous Agent Orchestrator managing bounded model tool-calling loops and AI Gateway synthesis."""

from __future__ import annotations

import json
import time
from typing import Any

from loguru import logger

from src.infrastructure.agents.state import AgentState
from src.infrastructure.agents.tools.registry import tool_registry
from src.infrastructure.ai.gateway import ai_gateway
from src.infrastructure.ai.providers.base import ToolCallingUnsupportedError
from src.infrastructure.ai.schemas import LLMMessage, TaskType, ToolCall


class AgentOrchestrator:
    """Orchestrates bounded multi-step tool-calling loops and grounded coaching synthesis."""

    EXECUTION_TOOLS = {"execute_code", "evaluate_test_cases"}
    READ_ONLY_TOOLS = {"inspect_ast", "retrieve_knowledge"}

    def __init__(self) -> None:
        self.tools = tool_registry
        self.gateway = ai_gateway

    def _build_openai_tool_schemas(self, allowed_names: set[str]) -> list[dict[str, Any]]:
        schemas: list[dict[str, Any]] = []
        for item in self.tools.list_tools():
            if item["name"].lower() in allowed_names:
                schemas.append(
                    {
                        "type": "function",
                        "function": {
                            "name": item["name"],
                            "description": item["description"],
                            "parameters": item["parameters_schema"],
                        },
                    }
                )
        return schemas

    @staticmethod
    def _validate_tool_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> str | None:
        if not isinstance(arguments, dict):
            return "Tool arguments must be a JSON object."
        required = schema.get("required", [])
        for req_key in required:
            if req_key not in arguments or arguments[req_key] is None:
                return f"Missing required argument '{req_key}'."
        return None

    async def _execute_authorized_tool(
        self,
        state: AgentState,
        tool_call: ToolCall,
        allowed_names: set[str],
    ) -> dict[str, Any]:
        started = time.perf_counter()
        name_lower = tool_call.name.lower()

        if name_lower not in allowed_names:
            err = f"Authorization error: tool '{tool_call.name}' is not permitted for this session."
            state.tool_trace.append(
                {
                    "tool": tool_call.name,
                    "success": False,
                    "authorized": False,
                    "error": err,
                    "latency_ms": 0.0,
                }
            )
            return {"success": False, "error": err}

        tool = self.tools.get_tool(name_lower)
        if not tool:
            err = f"Unknown tool '{tool_call.name}'."
            state.tool_trace.append(
                {
                    "tool": tool_call.name,
                    "success": False,
                    "authorized": True,
                    "error": err,
                    "latency_ms": 0.0,
                }
            )
            return {"success": False, "error": err}

        arg_error = self._validate_tool_arguments(tool.parameters_schema, tool_call.arguments)
        if arg_error:
            state.tool_trace.append(
                {
                    "tool": tool_call.name,
                    "success": False,
                    "authorized": True,
                    "error": arg_error,
                    "latency_ms": 0.0,
                }
            )
            return {"success": False, "error": arg_error}

        # Execute registered tool safely
        res = await self.tools.execute_tool(name_lower, tool_call.arguments)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

        if name_lower == "inspect_ast":
            state.ast_analysis = res.data if res.success else {"is_safe": False, "error": res.error}
        elif name_lower in ("execute_code", "evaluate_test_cases"):
            state.execution_result = res.data if res.success else {"status": "error", "error": res.error}
        elif name_lower == "retrieve_knowledge" and res.success and isinstance(res.data, dict):
            state.rag_context = res.data.get("results", [])

        state.tool_trace.append(
            {
                "tool": tool_call.name,
                "arguments_keys": sorted(tool_call.arguments.keys()),
                "success": res.success,
                "authorized": True,
                "error": res.error,
                "latency_ms": latency_ms,
            }
        )
        return res.model_dump()

    async def _run_deterministic_fallback(
        self,
        state: AgentState,
        allowed_names: set[str],
        reason: str,
    ) -> AgentState:
        """Fallback path when configured provider/model does not support native tool calling."""
        state.provider_supports_tools = False
        state.termination_reason = reason
        state.iteration_count += 1

        if state.code and state.ast_analysis is None and "inspect_ast" in allowed_names:
            await self._execute_authorized_tool(
                state,
                ToolCall(id="det_ast", name="inspect_ast", arguments={"code": state.code}),
                allowed_names,
            )

        if state.code and state.execution_result is None and "execute_code" in allowed_names:
            await self._execute_authorized_tool(
                state,
                ToolCall(
                    id="det_exec",
                    name="execute_code",
                    arguments={"code": state.code, "language": state.language},
                ),
                allowed_names,
            )

        if not state.rag_context and "retrieve_knowledge" in allowed_names:
            await self._execute_authorized_tool(
                state,
                ToolCall(id="det_rag", name="retrieve_knowledge", arguments={"query": state.task_prompt, "top_k": 2}),
                allowed_names,
            )

        system_prompt = (
            "You are an Autonomous AI Engineering Coach. Synthesize execution results, "
            "AST findings, and RAG knowledge into a concise Socratic response without giving away the full solution."
        )
        prompt_body = (
            f"Task Goal: {state.task_prompt}\n"
            f"Code:\n{state.code}\n"
            f"AST Findings: {state.ast_analysis}\n"
            f"Execution Output: {state.execution_result}\n"
            f"Knowledge Context: {state.rag_context}\n"
        )
        llm_res = await self.gateway.generate(
            messages=[
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=prompt_body),
            ],
            task_type=TaskType.SOCRATIC_TUTOR,
            temperature=0.5,
            max_tokens=600,
            user_id=state.user_id,
        )
        state.total_tokens_used += llm_res.total_tokens
        state.final_output = llm_res.content
        state.is_complete = True
        return state

    def _resolve_allowed_tools(self, state: AgentState, is_authenticated: bool) -> set[str]:
        all_tool_names = {t["name"].lower() for t in self.tools.list_tools()}
        if state.allowed_tools is not None:
            return {t.lower() for t in state.allowed_tools} & all_tool_names
        if is_authenticated:
            return all_tool_names
        return self.READ_ONLY_TOOLS & all_tool_names

    async def _append_tool_calls(
        self,
        state: AgentState,
        messages: list[LLMMessage],
        tool_calls: list[ToolCall],
        allowed_names: set[str],
    ) -> None:
        messages.append(
            LLMMessage(
                role="assistant",
                content="",
                tool_calls=[
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in tool_calls
                ],
            )
        )
        for tc in tool_calls:
            tool_output = await self._execute_authorized_tool(state, tc, allowed_names)
            messages.append(
                LLMMessage(
                    role="tool",
                    tool_call_id=tc.id,
                    name=tc.name,
                    content=json.dumps(tool_output)[:2500],
                )
            )

    async def _finalize_incomplete(self, state: AgentState, messages: list[LLMMessage]) -> None:
        if not state.termination_reason:
            state.termination_reason = "max_iterations_reached"
        summary_prompt = "Summarize your coaching guidance now based only on the tool observations gathered so far."
        final_res = await self.gateway.generate(
            messages=[*messages, LLMMessage(role="user", content=summary_prompt)],
            task_type=TaskType.SOCRATIC_TUTOR,
            temperature=0.3,
            max_tokens=450,
            user_id=state.user_id,
            tools=None,
            tool_choice=None,
        )
        state.total_tokens_used += final_res.total_tokens
        state.final_output = final_res.content
        state.is_complete = True

    async def run(
        self,
        state: AgentState,
        is_authenticated: bool = True,
    ) -> AgentState:
        """Execute bounded multi-step tool-calling loop until completion or budget exhaustion."""
        allowed_names = self._resolve_allowed_tools(state, is_authenticated)

        capabilities = self.gateway.get_capabilities(task_type=TaskType.SOCRATIC_TUTOR)
        if not capabilities.get("supports_tool_calling", False):
            return await self._run_deterministic_fallback(
                state,
                allowed_names,
                reason="provider_tool_calling_unsupported",
            )

        openai_tools = self._build_openai_tool_schemas(allowed_names)
        system_prompt = (
            "You are Miss Minutes, an AI Engineering Coach with access to diagnostic tools "
            "(inspect_ast, execute_code, evaluate_test_cases, retrieve_knowledge). "
            "Use tools to verify syntax/security, runtime behavior, and DSA concepts before giving Socratic guidance. "
            "Never fabricate execution outputs; cite actual tool observations concisely."
        )
        user_prompt = (
            f"Goal: {state.task_prompt}\nCode:\n{state.code or '# No code provided'}\nLanguage: {state.language}\n"
        )
        messages: list[LLMMessage] = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt),
        ]

        start_ts = time.monotonic()

        while not state.is_complete and state.iteration_count < state.max_iterations:
            if (time.monotonic() - start_ts) >= state.max_elapsed_seconds:
                state.termination_reason = "time_budget_exceeded"
                break
            if state.total_tokens_used >= state.max_total_tokens:
                state.termination_reason = "token_budget_exceeded"
                break

            state.iteration_count += 1
            try:
                llm_res = await self.gateway.generate(
                    messages=messages,
                    task_type=TaskType.SOCRATIC_TUTOR,
                    temperature=0.3,
                    max_tokens=600,
                    user_id=state.user_id,
                    tools=openai_tools if openai_tools else None,
                    tool_choice="auto" if openai_tools else None,
                )
            except ToolCallingUnsupportedError as err:
                logger.warning(f"Provider rejected native tool calling dynamically: {err}")
                return await self._run_deterministic_fallback(
                    state,
                    allowed_names,
                    reason="provider_rejected_tools",
                )

            state.total_tokens_used += llm_res.total_tokens

            if llm_res.tool_calls:
                await self._append_tool_calls(state, messages, llm_res.tool_calls, allowed_names)
                continue

            state.final_output = llm_res.content
            state.is_complete = True
            state.termination_reason = "completed"

        if not state.is_complete:
            await self._finalize_incomplete(state, messages)

        return state


agent_orchestrator = AgentOrchestrator()
