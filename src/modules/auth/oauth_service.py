"""GitHub OAuth 2.0 + PKCE authentication service with safe verified-email account linking."""

from __future__ import annotations

import base64
import hashlib
import secrets
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select

from src.core.config.settings import settings
from src.domain.auth.models import OAuthAccount, User
from src.infrastructure.cache.cache import cache
from src.infrastructure.cache.keys import CacheKey
from src.infrastructure.database.unit_of_work import UnitOfWork
from src.modules.auth.schemas import TokenResponse
from src.modules.auth.service import create_tokens_for_user


class GitHubOAuthService:
    """Implements OAuth 2.0 Authorization Code + PKCE (S256) and verified identity linking."""

    AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
    TOKEN_URL = "https://github.com/login/oauth/access_token"
    USER_URL = "https://api.github.com/user"
    EMAILS_URL = "https://api.github.com/user/emails"

    @staticmethod
    def is_configured() -> bool:
        """Return whether GitHub OAuth client credentials are configured."""
        return bool(settings.github_client_id.strip() and settings.github_client_secret.strip())

    @staticmethod
    def get_provider_status() -> list[dict[str, Any]]:
        """Report OAuth provider configuration metadata honestly."""
        return [
            {
                "provider": "github",
                "configured": GitHubOAuthService.is_configured(),
                "redirect_uri": settings.github_redirect_uri,
                "pkce_supported": True,
                "required_env_vars": [
                    "DSA_GITHUB_CLIENT_ID",
                    "DSA_GITHUB_CLIENT_SECRET",
                    "DSA_GITHUB_REDIRECT_URI",
                ],
            }
        ]

    @staticmethod
    def _build_pkce_pair() -> tuple[str, str]:
        verifier = secrets.token_urlsafe(64)
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        return verifier, challenge

    @staticmethod
    def _validate_redirect_uri(redirect_uri: str | None) -> str:
        configured = settings.github_redirect_uri.strip()
        if not redirect_uri:
            return configured
        candidate = redirect_uri.strip()
        if candidate == configured:
            return candidate
        parsed_cand = urlparse(candidate)
        parsed_conf = urlparse(configured)
        allowed_hosts = {parsed_conf.netloc}
        for origin in settings.cors_origins:
            if origin and origin != "*":
                parsed_org = urlparse(origin)
                if parsed_org.netloc:
                    allowed_hosts.add(parsed_org.netloc)
        if (
            parsed_cand.scheme in ("http", "https")
            and parsed_cand.netloc in allowed_hosts
            and parsed_cand.path == parsed_conf.path
        ):
            return candidate
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Redirect URI is not in the allowlist of configured OAuth callbacks.",
        )

    async def create_authorization_url(self, redirect_uri: str | None = None) -> dict[str, str]:
        """Build a GitHub OAuth 2.0 + S256 PKCE authorization URL with single-use state."""
        if not self.is_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "GitHub OAuth is not configured. Set DSA_GITHUB_CLIENT_ID, "
                    "DSA_GITHUB_CLIENT_SECRET, and DSA_GITHUB_REDIRECT_URI."
                ),
            )

        state = secrets.token_urlsafe(32)
        verifier, challenge = self._build_pkce_pair()
        effective_redirect = self._validate_redirect_uri(redirect_uri)

        await cache.set(
            CacheKey.custom("oauth_state", state),
            {"code_verifier": verifier, "redirect_uri": effective_redirect, "provider": "github"},
            ttl=600,
        )

        params = urlencode(
            {
                "client_id": settings.github_client_id.strip(),
                "redirect_uri": effective_redirect,
                "scope": "read:user user:email",
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
        return {
            "provider": "github",
            "authorization_url": f"{self.AUTHORIZE_URL}?{params}",
            "state": state,
        }

    async def _consume_state(self, state: str) -> dict[str, Any]:
        if not state:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing OAuth state parameter")
        cache_key = CacheKey.custom("oauth_state", state)
        stored = await cache.consume(cache_key)
        if not stored or not isinstance(stored, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired OAuth state parameter",
            )
        return dict(stored)

    async def _fetch_github_identity(
        self,
        code: str,
        code_verifier: str,
        redirect_uri: str,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            token_res = await client.post(
                self.TOKEN_URL,
                headers={"Accept": "application/json"},
                data={
                    "client_id": settings.github_client_id.strip(),
                    "client_secret": settings.github_client_secret.strip(),
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "code_verifier": code_verifier,
                },
            )
            if token_res.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Failed to exchange GitHub authorization code",
                )
            token_data = token_res.json()
            access_token = token_data.get("access_token")
            if not access_token:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=token_data.get("error_description") or "GitHub OAuth token missing",
                )

            auth_headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
            }
            user_res = await client.get(self.USER_URL, headers=auth_headers)
            if user_res.status_code != 200:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Failed to fetch GitHub profile")
            user_data = user_res.json()

            emails_res = await client.get(self.EMAILS_URL, headers=auth_headers)
            emails = emails_res.json() if emails_res.status_code == 200 else []

        verified_emails = [e for e in emails if isinstance(e, dict) and e.get("verified") is True and e.get("email")]
        primary_verified = next((e for e in verified_emails if e.get("primary")), None) or (
            verified_emails[0] if verified_emails else None
        )
        if not primary_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="GitHub account must have a verified email address to sign in or link accounts.",
            )

        return {
            "provider_user_id": str(user_data["id"]),
            "email": str(primary_verified["email"]).lower(),
            "email_verified": True,
            "full_name": user_data.get("name") or user_data.get("login"),
        }

    async def exchange_code(
        self,
        uow: UnitOfWork,
        code: str,
        state: str,
    ) -> TokenResponse:
        """Validate state/PKCE, fetch verified GitHub identity, safely link or create user, and issue JWTs."""
        if not self.is_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="GitHub OAuth is not configured on this server.",
            )

        state_payload = await self._consume_state(state)
        identity = await self._fetch_github_identity(
            code=code,
            code_verifier=str(state_payload["code_verifier"]),
            redirect_uri=str(state_payload["redirect_uri"]),
        )
        if not identity.get("email_verified"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verified email required for OAuth account linking.",
            )

        provider = "github"
        provider_uid = identity["provider_user_id"]
        email = identity["email"]

        # 1. Look up existing linked OAuth account
        oauth_stmt = select(OAuthAccount).where(
            OAuthAccount.provider == provider,
            OAuthAccount.provider_user_id == provider_uid,
        )
        oauth_acct = (await uow.session.execute(oauth_stmt)).scalar_one_or_none()
        if oauth_acct:
            user_stmt = select(User).where(User.id == oauth_acct.user_id)
            user = (await uow.session.execute(user_stmt)).scalar_one_or_none()
            if not user or not user.is_active:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Linked user account is inactive")
            return await create_tokens_for_user(uow, user)

        # 2. Safe account linking by verified email ONLY
        user_stmt = select(User).where(User.email == email)
        user = (await uow.session.execute(user_stmt)).scalar_one_or_none()
        if not user:
            user = User(
                email=email,
                hashed_password="!oauth_only_no_password_login",
                full_name=identity.get("full_name"),
                is_active=True,
                is_superuser=False,
            )
            uow.session.add(user)
            await uow.session.flush()
        elif not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Existing user account is inactive")
        else:
            existing_link_stmt = select(OAuthAccount).where(
                OAuthAccount.user_id == user.id,
                OAuthAccount.provider == provider,
            )
            existing_link = (await uow.session.execute(existing_link_stmt)).scalar_one_or_none()
            if existing_link and existing_link.provider_user_id != provider_uid:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Account is already linked to a different GitHub identity.",
                )

        linked = OAuthAccount(
            user_id=user.id,
            provider=provider,
            provider_user_id=provider_uid,
            provider_email=email,
            email_verified=True,
        )
        uow.session.add(linked)
        await uow.commit()
        return await create_tokens_for_user(uow, user)


github_oauth_service = GitHubOAuthService()
