"""Tests for BYOK encrypted credentials, user isolation, test-connection, streaming, and WS cancellation."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from httpx import AsyncClient

from src.core.config.settings import settings
from src.core.security.crypto import decrypt_secret, encrypt_secret, mask_api_key, sanitize_provider_error
from src.infrastructure.agents.tutor_service import tutor_service
from src.infrastructure.ai.gateway import ai_gateway
from src.main import create_app


def test_byok_encryption_masking_and_production_secret_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Fernet encryption round-trip, masking, log sanitization, and production secret enforcement."""
    monkeypatch.setattr(settings, "ai_key_encryption_secret", "unit-test-encryption-secret-32chars")
    raw = "sk-test-secret-value-1234567890abcd"
    encrypted = encrypt_secret(raw)
    assert encrypted != raw
    assert raw not in encrypted
    assert decrypt_secret(encrypted) == raw
    assert mask_api_key(raw) == "sk-tes...abcd"

    sanitized = sanitize_provider_error(f"Auth failed for Bearer {raw} and nvapi-secret-xyz987")
    assert raw not in sanitized
    assert "nvapi-secret-xyz987" not in sanitized
    assert "[REDACTED]" in sanitized

    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "ai_key_encryption_secret", "")
    with pytest.raises(RuntimeError, match="DSA_AI_KEY_ENCRYPTION_SECRET"):
        encrypt_secret(raw)


@pytest.mark.anyio()
async def test_byok_endpoints_user_isolation_replace_delete_and_test(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify auth enforcement, masked storage, per-user isolation, replacement, deletion, and test-connection."""
    monkeypatch.setattr(settings, "ai_key_encryption_secret", "integration-test-secret-key")

    # Unauthorized caller rejected
    unauth = await client.get("/api/v1/ai/credentials")
    assert unauth.status_code == status.HTTP_401_UNAUTHORIZED

    # Register User A & User B
    await client.post("/api/v1/auth/register", json={"email": "byok_a@example.com", "password": "Password123"})
    await client.post("/api/v1/auth/register", json={"email": "byok_b@example.com", "password": "Password123"})
    tok_a = (
        await client.post("/api/v1/auth/login", json={"email": "byok_a@example.com", "password": "Password123"})
    ).json()["access_token"]
    tok_b = (
        await client.post("/api/v1/auth/login", json={"email": "byok_b@example.com", "password": "Password123"})
    ).json()["access_token"]
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    # User A saves an OpenAI key -> response contains masked key only
    secret_a = "sk-userA-live-token-9988776655"
    put_a = await client.put(
        "/api/v1/ai/credentials",
        json={"provider": "openai", "api_key": secret_a, "model": "gpt-4o-mini", "activate": True},
        headers=hdr_a,
    )
    assert put_a.status_code == status.HTTP_200_OK
    body_a = put_a.json()
    assert body_a["provider"] == "openai"
    assert body_a["model"] == "gpt-4o-mini"
    assert secret_a not in json.dumps(body_a)
    assert body_a["masked_key"].endswith("6655")

    # User B cannot see or delete User A's key
    list_b = await client.get("/api/v1/ai/credentials", headers=hdr_b)
    assert list_b.status_code == status.HTTP_200_OK
    assert list_b.json()["credentials"] == []
    assert list_b.json()["active_provider"] is None

    del_b = await client.delete("/api/v1/ai/credentials/openai", headers=hdr_b)
    assert del_b.status_code == status.HTTP_404_NOT_FOUND

    test_b = await client.post("/api/v1/ai/credentials/test", json={"provider": "openai"}, headers=hdr_b)
    assert test_b.status_code == status.HTTP_200_OK
    assert test_b.json()["ok"] is False
    assert "No OPENAI key saved" in test_b.json()["message"]

    # User A replaces key -> masked key updates
    secret_a2 = "sk-userA-rotated-token-11223344"
    put_a2 = await client.put(
        "/api/v1/ai/credentials",
        json={"provider": "openai", "api_key": secret_a2, "model": "gpt-4o", "activate": True},
        headers=hdr_a,
    )
    assert put_a2.status_code == status.HTTP_200_OK
    assert put_a2.json()["masked_key"].endswith("3344")
    assert put_a2.json()["model"] == "gpt-4o"

    # Test connection: mock provider failure (401) -> sanitized error, no key leaked
    err_401 = SimpleNamespace(status_code=401)
    exc = RuntimeError(f"Incorrect API key provided: Bearer {secret_a2}")
    exc.status_code = err_401.status_code  # type: ignore[attr-defined]
    with patch.object(
        ai_gateway._providers["openai"],
        "generate",
        new_callable=AsyncMock,
        side_effect=exc,
    ) as mock_test_gen:
        test_fail = await client.post(
            "/api/v1/ai/credentials/test",
            json={"provider": "openai"},
            headers=hdr_a,
        )
        assert test_fail.status_code == status.HTTP_200_OK
        assert test_fail.json()["ok"] is False
        assert test_fail.json()["status_code"] == 401
        assert secret_a2 not in test_fail.json()["message"]
        assert mock_test_gen.call_args.kwargs["api_key_override"] == secret_a2

    # User A deletes key
    del_a = await client.delete("/api/v1/ai/credentials/openai", headers=hdr_a)
    assert del_a.status_code == status.HTTP_204_NO_CONTENT
    assert (await client.get("/api/v1/ai/credentials", headers=hdr_a)).json()["credentials"] == []


@pytest.mark.anyio()
async def test_byok_sse_streaming_uses_user_key_and_rejects_mock_fallback(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify SSE /ai/generate/stream streams real chunks using the user's BYOK key."""
    monkeypatch.setattr(settings, "ai_key_encryption_secret", "sse-byok-test-secret")
    await client.post("/api/v1/auth/register", json={"email": "byok_sse@example.com", "password": "Password123"})
    tok = (
        await client.post("/api/v1/auth/login", json={"email": "byok_sse@example.com", "password": "Password123"})
    ).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    await client.put(
        "/api/v1/ai/credentials",
        json={"provider": "openai", "api_key": "sk-sse-user-key-7788", "model": "gpt-4o-mini"},
        headers=hdr,
    )

    seen_overrides: list[str | None] = []

    async def fake_stream(
        messages: object,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        api_key_override: str | None = None,
    ) -> AsyncGenerator[str, None]:
        seen_overrides.append(api_key_override)
        yield "Chunk-1 "
        yield "Chunk-2"

    with patch.object(ai_gateway._providers["openai"], "generate_stream", side_effect=fake_stream):
        resp = await client.post(
            "/api/v1/ai/generate/stream",
            json={"prompt": "Explain sliding window"},
            headers=hdr,
        )
        assert resp.status_code == status.HTTP_200_OK
        assert seen_overrides == ["sk-sse-user-key-7788"]
        assert "data: Chunk-1 " in resp.text
        assert "data: Chunk-2" in resp.text
        assert "data: [DONE]" in resp.text


def test_ws_streaming_chunks_and_cancel_cleanup() -> None:
    """Verify WebSocket incremental chunk streaming and client-initiated stream cancellation."""
    app = create_app()
    with TestClient(app) as tc:
        tc.post("/api/v1/auth/register", json={"email": "ws_cancel@example.com", "password": "Password123"})
        tok = tc.post(
            "/api/v1/auth/login", json={"email": "ws_cancel@example.com", "password": "Password123"}
        ).json()["access_token"]

        async def slow_stream(*_args: object, **_kwargs: object) -> AsyncGenerator[str, None]:
            yield "Part-1 "
            await asyncio.sleep(5.0)
            yield "Part-2"

        with patch.object(tutor_service.gateway, "generate_stream", side_effect=slow_stream):
            with tc.websocket_connect(f"/ws/tutor?token={tok}") as ws:
                ws.send_text(json.dumps({"action": "code_auditor", "code": "def f(x): return x"}))
                assert ws.receive_json()["event"] == "stream_start"
                tok1 = ws.receive_json()
                assert tok1["event"] == "token"
                assert tok1["chunk"] == "Part-1 "

                ws.send_text(json.dumps({"action": "cancel"}))
                cancelled = ws.receive_json()
                assert cancelled["event"] == "stream_cancelled"
                end_evt = ws.receive_json()
                assert end_evt["event"] == "stream_end"
