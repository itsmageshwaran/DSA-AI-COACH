"""FastAPI router for Autonomous Agent execution and tool registry endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, status

from src.core.security.jwt import InvalidTokenError, decode_token
from src.modules.agents.schemas import AgentRunRequest, AgentRunResponse
from src.modules.agents.service import agent_service
from src.modules.billing.rate_limit import rate_limit

router = APIRouter()


def _get_optional_user_id(request: Request) -> str | None:
    auth_header = request.headers.get("authorization") or ""
    if not auth_header.lower().startswith("bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None
    try:
        payload = decode_token(token)
        if payload.get("type") == "access" and payload.get("sub"):
            return str(payload["sub"])
    except InvalidTokenError:
        return None
    return None


@router.post(
    "/run",
    name="agents-run",
    status_code=status.HTTP_200_OK,
    response_model=AgentRunResponse,
    tags=["Agent Framework"],
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="user_or_ip", scope="agents_run"))],
)
async def run_agent(
    request: AgentRunRequest,
    http_request: Request,
) -> AgentRunResponse:
    """Run autonomous agent bounded tool-calling orchestrator loop."""
    user_id = _get_optional_user_id(http_request)
    return await agent_service.run_agent(request, user_id=user_id)


@router.get(
    "/tools",
    name="agents-tools",
    status_code=status.HTTP_200_OK,
    tags=["Agent Framework"],
)
async def list_tools() -> list[dict[str, Any]]:
    """List registered platform tools and their argument JSON schemas."""
    return agent_service.list_tools()


@router.get(
    "/capabilities",
    name="agents-capabilities",
    status_code=status.HTTP_200_OK,
    tags=["Agent Framework"],
)
async def get_capabilities() -> dict[str, Any]:
    """Report active provider/model tool-calling capability status honestly."""
    return agent_service.get_capabilities()
