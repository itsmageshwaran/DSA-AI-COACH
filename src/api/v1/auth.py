"""Auth API endpoints (/api/v1/auth)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel

from src.infrastructure.database.dependencies import get_unit_of_work
from src.infrastructure.database.unit_of_work import UnitOfWork
from src.modules.auth.oauth_service import github_oauth_service
from src.modules.billing.rate_limit import rate_limit
from src.modules.auth.schemas import (
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from src.modules.auth.service import (
    authenticate_user,
    create_tokens_for_user,
    logout_user,
    refresh_tokens,
    register_user,
)
from src.modules.users.schemas import UserResponse

router = APIRouter()


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="ip", scope="auth_register"))],
)
async def register(
    payload: RegisterRequest,
    uow: UnitOfWork = Depends(get_unit_of_work),
) -> UserResponse:
    """Register a new user account."""
    user = await register_user(uow, payload)
    role_name = user.role.name if user.role else None
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        role=role_name,
        created_at=user.created_at,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue tokens",
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="ip", scope="auth_login"))],
)
async def login(
    request: Request,
    uow: UnitOfWork = Depends(get_unit_of_work),
) -> TokenResponse:
    """Authenticate user credentials using JSON body or form data."""
    content_type = request.headers.get("content-type", "")
    if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
        form = await request.form()
        email = str(form.get("username") or form.get("email") or "")
        password = str(form.get("password") or "")
    else:
        body = await request.json()
        email = str(body.get("email") or body.get("username") or "")
        password = str(body.get("password") or "")

    user = await authenticate_user(uow, email=email, password=password)
    return await create_tokens_for_user(uow, user)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token",
    dependencies=[Depends(rate_limit(requests=30, window=60, policy="ip", scope="auth_refresh"))],
)
async def refresh(
    payload: RefreshRequest,
    uow: UnitOfWork = Depends(get_unit_of_work),
) -> TokenResponse:
    """Issue a new access and refresh token pair using a valid refresh token."""
    return await refresh_tokens(uow, payload.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    summary="Revoke refresh token",
)
async def logout(
    payload: LogoutRequest,
    uow: UnitOfWork = Depends(get_unit_of_work),
) -> dict[str, str]:
    """Revoke active refresh token on logout."""
    await logout_user(uow, payload.refresh_token)
    return {"message": "Successfully logged out"}


class OAuthExchangeRequest(BaseModel):
    """Payload exchanging an OAuth authorization code and PKCE state for JWTs."""

    code: str
    state: str


@router.get(
    "/oauth/providers",
    status_code=status.HTTP_200_OK,
    summary="List third-party OAuth providers and configuration status",
)
async def list_oauth_providers() -> list[dict[str, Any]]:
    """Return configured OAuth providers honestly without exposing secrets."""
    return github_oauth_service.get_provider_status()


@router.get(
    "/oauth/github/authorize",
    status_code=status.HTTP_200_OK,
    summary="Generate GitHub OAuth 2.0 + PKCE authorization URL",
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="ip", scope="oauth_authorize"))],
)
async def github_oauth_authorize(
    redirect_uri: str | None = Query(default=None),
) -> dict[str, str]:
    """Generate GitHub authorization URL with cryptographic state and S256 PKCE challenge."""
    return await github_oauth_service.create_authorization_url(redirect_uri=redirect_uri)


@router.post(
    "/oauth/github/exchange",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Exchange GitHub authorization code + PKCE verifier for JWT tokens",
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="ip", scope="oauth_exchange"))],
)
async def github_oauth_exchange(
    payload: OAuthExchangeRequest,
    uow: UnitOfWork = Depends(get_unit_of_work),
) -> TokenResponse:
    """Validate OAuth state, exchange code with PKCE, verify email, and issue tokens."""
    return await github_oauth_service.exchange_code(uow, code=payload.code, state=payload.state)


@router.get(
    "/oauth/github/callback",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="GitHub OAuth GET callback",
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="ip", scope="oauth_callback"))],
)
async def github_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    uow: UnitOfWork = Depends(get_unit_of_work),
) -> TokenResponse:
    """Handle direct GET callback from GitHub OAuth."""
    return await github_oauth_service.exchange_code(uow, code=code, state=state)
