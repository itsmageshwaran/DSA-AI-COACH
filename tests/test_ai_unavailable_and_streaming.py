"""Tests for explicit AI unavailable state, stream interruption, and WebSocket reconnect."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from httpx import AsyncClient

from src.infrastructure.agents.tutor_service import tutor_service
from src.infrastructure.ai.circuit_breaker import ProviderUnavailableException
from src.infrastructure.ai.gateway import ServiceUnavailableException, StreamInterruptedException
from src.main import create_app


@pytest.fixture
def sync_client() -> TestClient:
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def ws_auth_token(sync_client: TestClient) -> str:
    user_reg = {"email": "ws_unavail@example.com", "password": "Password123"}
    sync_client.post("/api/v1/auth/register", json=user_reg)
    login_res = sync_client.post("/api/v1/auth/login", json=user_reg)
    return str(login_res.json()["access_token"])


def test_ws_structured_provider_unavailable_emits_ai_unavailable(
    ws_auth_token: str, sync_client: TestClient
) -> None:
    """When LLM provider raises ServiceUnavailableException, WS emits AI_UNAVAILABLE without faking coaching."""
    with patch.object(
        tutor_service.gateway,
        "generate",
        new_callable=AsyncMock,
        side_effect=ServiceUnavailableException("NIM 403 Authorization failed"),
    ):
        with sync_client.websocket_connect(f"/ws/tutor?token={ws_auth_token}") as ws:
            ws.send_text(
                json.dumps({
                    "action": "socratic_guide",
                    "code": "def two_sum(nums, target):\n    pass\n",
                    "structured": True,
                })
            )
            evt1 = ws.receive_json()
            assert evt1["event"] == "stream_start"

            evt2 = ws.receive_json()
            assert evt2["code"] == "AI_UNAVAILABLE"
            assert "AI unavailable" in evt2["error"]

            evt3 = ws.receive_json()
            assert evt3["event"] == "stream_end"


def test_ws_stream_interrupted_and_reconnect_recovery(
    ws_auth_token: str, sync_client: TestClient
) -> None:
    """Mid-stream StreamInterruptedException emits STREAM_INTERRUPTED and client can reconnect cleanly."""

    async def interrupted_stream(*_args: object, **_kwargs: object) -> AsyncGenerator[str, None]:
        yield "First chunk "
        raise StreamInterruptedException("Upstream stream dropped mid-response")

    with patch.object(tutor_service.gateway, "generate_stream", side_effect=interrupted_stream):
        with sync_client.websocket_connect(f"/ws/tutor?token={ws_auth_token}") as ws:
            ws.send_text(
                json.dumps({
                    "action": "code_auditor",
                    "code": "def solve(x):\n    return x\n",
                })
            )
            assert ws.receive_json()["event"] == "stream_start"
            tok = ws.receive_json()
            assert tok["event"] == "token"
            assert tok["chunk"] == "First chunk "

            err = ws.receive_json()
            assert err["code"] == "STREAM_INTERRUPTED"
            assert "interrupted" in err["error"].lower()
            assert ws.receive_json()["event"] == "stream_end"

    # Reconnect after interruption succeeds
    async def healthy_stream(*_args: object, **_kwargs: object) -> AsyncGenerator[str, None]:
        yield "Recovered "
        yield "guidance."

    with patch.object(tutor_service.gateway, "generate_stream", side_effect=healthy_stream):
        with sync_client.websocket_connect(f"/ws/tutor?token={ws_auth_token}") as ws2:
            ws2.send_text(
                json.dumps({
                    "action": "code_auditor",
                    "code": "def solve(x):\n    return x\n",
                })
            )
            assert ws2.receive_json()["event"] == "stream_start"
            assert ws2.receive_json()["chunk"] == "Recovered "
            assert ws2.receive_json()["chunk"] == "guidance."
            assert ws2.receive_json()["event"] == "stream_end"


@pytest.mark.anyio()
async def test_rest_ai_generate_and_sse_return_ai_unavailable(client: AsyncClient) -> None:
    """REST /ai/generate returns 503 AI unavailable and /ai/generate/stream emits SSE error event."""
    await client.post("/api/v1/auth/register", json={"email": "rest_ai@example.com", "password": "Password123"})
    login = await client.post("/api/v1/auth/login", json={"email": "rest_ai@example.com", "password": "Password123"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    with patch(
        "src.modules.ai.service.ai_gateway.generate",
        new_callable=AsyncMock,
        side_effect=ProviderUnavailableException("nim circuit open"),
    ):
        resp = await client.post(
            "/api/v1/ai/generate",
            json={"prompt": "Explain binary search"},
            headers=headers,
        )
        assert resp.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert "AI unavailable" in resp.json()["error"]["message"]

    async def failing_stream(*_args: object, **_kwargs: object) -> AsyncGenerator[str, None]:
        if False:
            yield ""
        raise ServiceUnavailableException("NIM 403")

    with patch("src.modules.ai.service.ai_gateway.generate_stream", side_effect=failing_stream):
        sse_resp = await client.post(
            "/api/v1/ai/generate/stream",
            json={"prompt": "Explain binary search"},
            headers=headers,
        )
        assert sse_resp.status_code == status.HTTP_200_OK
        assert "AI_UNAVAILABLE" in sse_resp.text
        assert "AI unavailable" in sse_resp.text
