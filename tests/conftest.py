"""Test fixtures used across the test suite.

The ``app`` fixture instantiates a fresh FastAPI application through ``create_app()``
for each test.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


def pytest_configure() -> None:
    """Configure isolated in-memory test database before importing application modules."""
    os.environ["DSA_DATABASE_URL"] = "sqlite+aiosqlite:///file:testmem?mode=memory&cache=shared&uri=true"
    os.environ["DSA_ENVIRONMENT"] = "development"


@pytest.fixture(autouse=True)
def _reset_rate_limiter_fixture() -> AsyncGenerator[None, None]:
    """Ensure in-memory rate limit buckets start clean for every test."""
    from src.modules.billing.rate_limit import reset_rate_limit_memory

    reset_rate_limit_memory()
    yield
    reset_rate_limit_memory()


@pytest.fixture(autouse=True)
def _mock_ai_gateway_fixture() -> AsyncGenerator[None, None]:
    """Ensure ai_gateway uses mock provider for tests."""
    from src.infrastructure.ai.gateway import ai_gateway

    original_provider = ai_gateway.default_provider_name
    ai_gateway.default_provider_name = "mock"
    yield
    ai_gateway.default_provider_name = original_provider


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    """Use asyncio event loop for anyio-compatible test fixtures."""
    return "asyncio"


@pytest.fixture(autouse=True)
async def _prepare_database_fixture() -> None:
    """Ensure clean test tables before each test."""
    from src.infrastructure.database.engine import engine
    from src.infrastructure.database.models import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


@pytest.fixture()
def app() -> FastAPI:
    """Instantiate fresh application instance via create_app."""
    from src.main import create_app

    return create_app()


@pytest.fixture()
async def client(app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """Provide an async test client for the application."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.fixture()
async def auth_client(client: AsyncClient) -> AsyncClient:
    """Provide an authenticated async test client."""
    user_reg = {"email": "test_auth_client@example.com", "password": "Password123", "full_name": "Test Client"}
    await client.post("/api/v1/auth/register", json=user_reg)
    login_res = await client.post("/api/v1/auth/login", json=user_reg)
    if login_res.status_code == 200:
        token = login_res.json()["access_token"]
        client.headers.update({"Authorization": f"Bearer {token}"})
    return client
