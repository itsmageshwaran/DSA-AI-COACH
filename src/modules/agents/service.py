"""Agent Application Service managing autonomous state graphs and tool discovery."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status

from src.infrastructure.agents.orchestrator import AgentOrchestrator, agent_orchestrator
from src.infrastructure.agents.state import AgentState
from src.infrastructure.agents.tools.registry import tool_registry
from src.infrastructure.ai.gateway import ai_gateway
from src.infrastructure.ai.schemas import TaskType
from src.modules.agents.schemas import AgentRunRequest, AgentRunResponse


class AgentService:
    """Application Service for Autonomous Agent execution and tool discovery."""

    async def run_agent(
        self,
        request: AgentRunRequest,
        user_id: str | None = None,
    ) -> AgentRunResponse:
        """Run autonomous agent state graph orchestrator with authorization enforcement."""
        is_authenticated = user_id is not None
        if not is_authenticated and request.allowed_tools:
            requested = {t.lower() for t in request.allowed_tools}
            if requested & AgentOrchestrator.EXECUTION_TOOLS:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Authentication required to invoke code execution tools.",
                )

        initial_state = AgentState(
            session_id=request.session_id,
            task_prompt=request.task_prompt,
            code=request.code,
            language=request.language,
            user_id=user_id,
            allowed_tools=request.allowed_tools,
            max_iterations=request.max_iterations,
        )

        final_state = await agent_orchestrator.run(initial_state, is_authenticated=is_authenticated)

        return AgentRunResponse(
            final_output=final_state.final_output,
            iterations_used=final_state.iteration_count,
            total_tokens_used=final_state.total_tokens_used,
            provider_supports_tools=final_state.provider_supports_tools,
            termination_reason=final_state.termination_reason,
            tool_trace=final_state.tool_trace,
            state=final_state,
        )

    def list_tools(self) -> list[dict[str, Any]]:
        """List registered agent tools."""
        return tool_registry.list_tools()

    def get_capabilities(self) -> dict[str, Any]:
        """Return active provider tool-calling capabilities."""
        return ai_gateway.get_capabilities(task_type=TaskType.SOCRATIC_TUTOR)


agent_service = AgentService()
