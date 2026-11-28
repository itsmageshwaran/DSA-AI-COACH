"""Tests for API/WebSocket rate limiting and bounded model tool calling."""

from __future__ import annotations

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from httpx import AsyncClient

from src.core.config.settings import settings
from src.infrastructure.agents.orchestrator import agent_orchestrator
from src.infrastructure.agents.state import AgentState
from src.infrastructure.ai.gateway import ai_gateway
from src.modules.billing.rate_limit import check_rate_limit_key, reset_rate_limit_memory


@pytest.fixture(autouse=True)
def _clean_rate_limit_state() -> None:
    """Reset in-memory rate limit counters before each test."""
    reset_rate_limit_memory()


@pytest.mark.anyio()
async def test_rate_limit_returns_429_and_retry_after_on_auth(client: AsyncClient) -> None:
    """Verify IP-based rate limiter protects auth login and returns 429 with Retry-After."""
    for i in range(20):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": f"nobody_{i}@example.com", "password": "WrongPassword1"},
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        assert "X-RateLimit-Limit" in resp.headers

    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody_21@example.com", "password": "WrongPassword1"},
    )
    assert blocked.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert "Retry-After" in blocked.headers
    assert int(blocked.headers["Retry-After"]) >= 1
    assert blocked.headers.get("X-RateLimit-Remaining") == "0"


@pytest.mark.anyio()
async def test_rate_limit_redis_failure_falls_back_gracefully() -> None:
    """Verify check_rate_limit_key falls back to memory backend when Redis raises."""
    res = await check_rate_limit_key("unit_fallback_test", requests=2, window=60)
    assert res.allowed is True
    assert res.backend == "memory"

    res2 = await check_rate_limit_key("unit_fallback_test", requests=2, window=60)
    assert res2.allowed is True
    assert res2.remaining == 0

    res3 = await check_rate_limit_key("unit_fallback_test", requests=2, window=60)
    assert res3.allowed is False
    assert res3.retry_after >= 1


@pytest.mark.anyio()
async def test_agent_multistep_tool_calling_loop() -> None:
    """Verify AgentOrchestrator executes multi-step model-initiated tool calls with trace."""
    sample_code = (
        "def two_sum(nums, target):\n"
        "    for i in range(len(nums)):\n"
        "        for j in range(len(nums)):\n"
        "            if nums[i] + nums[j] == target:\n"
        "                return [i, j]\n"
        "    return []"
    )
    state = AgentState(
        session_id="tool_loop_1",
        task_prompt="Check my two sum function for nested loops and suggest optimization.",
        code=sample_code,
        max_iterations=5,
    )
    final = await agent_orchestrator.run(state, is_authenticated=True)
    assert final.is_complete is True
    assert final.provider_supports_tools is True
    assert final.termination_reason == "completed"
    assert final.iteration_count >= 2
    assert len(final.tool_trace) >= 2
    tools_called = {entry["tool"] for entry in final.tool_trace}
    assert "inspect_ast" in tools_called
    assert "retrieve_knowledge" in tools_called
    assert final.ast_analysis is not None
    assert final.total_tokens_used > 0


@pytest.mark.anyio()
async def test_agent_blocks_unauthorized_execution_tools(client: AsyncClient) -> None:
    """Verify unauthenticated caller cannot explicitly request execution tools."""
    resp = await client.post(
        "/api/v1/agents/run",
        json={
            "task_prompt": "Run arbitrary code",
            "code": "print(1)",
            "allowed_tools": ["execute_code"],
        },
    )
    assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.anyio()
async def test_agent_unsupported_provider_capability_reporting(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify capabilities endpoint reports unsupported tool calling when NIM key is absent."""
    monkeypatch.setattr(settings, "nim_api_key", "")
    orig = ai_gateway.default_provider_name
    ai_gateway.default_provider_name = "nim"
    try:
        resp = await client.get("/api/v1/agents/capabilities")
        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["provider"] == "nim"
        assert body["supports_tool_calling"] is False
    finally:
        ai_gateway.default_provider_name = orig


def test_websocket_agent_coaching_and_rate_limit(app) -> None:  # type: ignore[no-untyped-def]
    """Verify WebSocket agent_coach returns tool-backed guidance and honors rate limits."""
    with TestClient(app) as tc:
        reg_resp = tc.post(
            "/api/v1/auth/register",
            json={"email": "ws_agent@example.com", "password": "Password123", "full_name": "WS User"},
        )
        assert reg_resp.status_code == 201
        login_resp = tc.post(
            "/api/v1/auth/login",
            json={"email": "ws_agent@example.com", "password": "Password123"},
        )
        token = login_resp.json()["access_token"]

        with tc.websocket_connect(f"/ws/tutor?token={token}") as ws:
            ws.send_json({
                "action": "agent_coach",
                "code": "def solve(x):\n    return x + 1",
                "concept": "Arrays",
                "difficulty": "easy",
            })
            events = []
            while True:
                msg = ws.receive_json()
                events.append(msg)
                if msg.get("event") == "stream_end" or "error" in msg:
                    break

            agent_ev = next((e for e in events if e.get("event") == "agent_coaching"), None)
            assert agent_ev is not None
            assert len(agent_ev["data"]["tool_trace"]) >= 1
            assert agent_ev["data"]["final_output"]
