"""User-scoped BYOK AI credential management and minimal live connection testing."""

from __future__ import annotations

import time
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security.crypto import decrypt_secret, encrypt_secret, mask_api_key, sanitize_provider_error
from src.domain.auth.models import UserAICredential
from src.infrastructure.ai.gateway import ai_gateway
from src.infrastructure.ai.schemas import LLMMessage
from src.modules.ai.schemas import (
    BYOKCredentialTestRequest,
    BYOKCredentialUpsertRequest,
    BYOKCredentialView,
    BYOKProviderCatalog,
    BYOKSettingsResponse,
    BYOKTestResponse,
)

@dataclass(frozen=True)
class _ProviderSpec:
    label: str
    models: tuple[str, ...]
    default_model: str


SUPPORTED_BYOK_PROVIDERS: dict[str, _ProviderSpec] = {
    "nim": _ProviderSpec(
        label="NVIDIA NIM",
        models=(
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "mistralai/mistral-large-4-1t-a52b",
        ),
        default_model="nvidia/nemotron-3.5-lightning-30b-a3b",
    ),
    "openai": _ProviderSpec(
        label="OpenAI",
        models=("gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"),
        default_model="gpt-4o-mini",
    ),
}


@dataclass(frozen=True)
class ResolvedUserAICredential:
    """Decrypted in-memory credential for a single request (never persisted or logged)."""

    provider: str
    api_key: str
    model: str


def _validate_provider_and_model(provider: str, model: str | None) -> str:
    cfg = SUPPORTED_BYOK_PROVIDERS.get(provider)
    if not cfg:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported AI provider '{provider}'.",
        )
    selected = (model or cfg.default_model).strip()
    if selected not in cfg.models:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Model '{selected}' is not supported for provider '{provider}'.",
        )
    return selected


def _to_view(row: UserAICredential) -> BYOKCredentialView:
    return BYOKCredentialView(
        id=row.id,
        provider=row.provider,
        masked_key=row.masked_key,
        model=row.model,
        is_active=row.is_active,
        updated_at=row.updated_at,
    )


class BYOKService:
    """Manages encrypted per-user BYOK AI credentials with strict user isolation."""

    async def get_settings(self, session: AsyncSession, user_id: str) -> BYOKSettingsResponse:
        """Return masked credentials and provider catalog for the authenticated user."""
        stmt = (
            select(UserAICredential)
            .where(UserAICredential.user_id == user_id)
            .order_by(UserAICredential.updated_at.desc())
        )
        rows = list((await session.execute(stmt)).scalars().all())
        views = [_to_view(r) for r in rows]
        active = next((r for r in rows if r.is_active), None)
        catalog = [
            BYOKProviderCatalog(
                provider=pid,
                label=meta.label,
                models=list(meta.models),
                default_model=meta.default_model,
            )
            for pid, meta in SUPPORTED_BYOK_PROVIDERS.items()
        ]
        return BYOKSettingsResponse(
            credentials=views,
            providers=catalog,
            active_provider=active.provider if active else None,
            active_model=active.model if active else None,
        )

    async def upsert_credential(
        self,
        session: AsyncSession,
        user_id: str,
        payload: BYOKCredentialUpsertRequest,
    ) -> BYOKCredentialView:
        """Encrypt and save/replace a user's API key for a provider."""
        selected_model = _validate_provider_and_model(payload.provider, payload.model)
        raw_key = payload.api_key.strip()
        if not raw_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="API key cannot be empty.")

        encrypted = encrypt_secret(raw_key)
        masked = mask_api_key(raw_key)

        stmt = select(UserAICredential).where(UserAICredential.user_id == user_id)
        existing_rows = list((await session.execute(stmt)).scalars().all())

        target_row: UserAICredential | None = None
        for row in existing_rows:
            if row.provider == payload.provider:
                target_row = row
            elif payload.activate:
                row.is_active = False

        if target_row is not None:
            target_row.encrypted_api_key = encrypted
            target_row.masked_key = masked
            target_row.model = selected_model
            if payload.activate:
                target_row.is_active = True
        else:
            target_row = UserAICredential(
                user_id=user_id,
                provider=payload.provider,
                encrypted_api_key=encrypted,
                masked_key=masked,
                model=selected_model,
                is_active=payload.activate,
            )
            session.add(target_row)

        await session.commit()
        await session.refresh(target_row)
        return _to_view(target_row)

    async def delete_credential(self, session: AsyncSession, user_id: str, provider: str) -> None:
        """Delete the authenticated user's credential for the specified provider."""
        stmt = select(UserAICredential).where(
            UserAICredential.user_id == user_id,
            UserAICredential.provider == provider,
        )
        row = (await session.execute(stmt)).scalars().first()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No saved credential found for provider '{provider}'.",
            )
        await session.delete(row)
        await session.commit()

    async def resolve_user_credential(
        self,
        session: AsyncSession,
        user_id: str,
        preferred_provider: str | None = None,
    ) -> ResolvedUserAICredential | None:
        """Resolve and decrypt the active BYOK credential strictly for `user_id`."""
        stmt = select(UserAICredential).where(UserAICredential.user_id == user_id)
        rows = list((await session.execute(stmt)).scalars().all())
        if not rows:
            return None

        selected: UserAICredential | None = None
        if preferred_provider:
            selected = next((r for r in rows if r.provider == preferred_provider), None)
        if selected is None:
            selected = next((r for r in rows if r.is_active), None)
        if selected is None:
            return None

        decrypted = decrypt_secret(selected.encrypted_api_key)
        return ResolvedUserAICredential(
            provider=selected.provider,
            api_key=decrypted,
            model=selected.model,
        )

    async def test_connection(
        self,
        session: AsyncSession,
        user_id: str,
        payload: BYOKCredentialTestRequest,
    ) -> BYOKTestResponse:
        """Run a minimal real chat-completion probe using the provided or stored user key."""
        selected_model = _validate_provider_and_model(payload.provider, payload.model)
        raw_key = (payload.api_key or "").strip()

        if not raw_key:
            stmt = select(UserAICredential).where(
                UserAICredential.user_id == user_id,
                UserAICredential.provider == payload.provider,
            )
            row = (await session.execute(stmt)).scalars().first()
            if row is None:
                return BYOKTestResponse(
                    ok=False,
                    provider=payload.provider,
                    model=selected_model,
                    status_code=None,
                    message=f"No {payload.provider.upper()} key saved. Paste a key to test.",
                    latency_ms=0.0,
                )
            raw_key = decrypt_secret(row.encrypted_api_key)
            if not payload.model:
                selected_model = row.model

        provider_obj = ai_gateway.get_provider(payload.provider)
        if provider_obj is None:
            return BYOKTestResponse(
                ok=False,
                provider=payload.provider,
                model=selected_model,
                status_code=None,
                message=f"Provider '{payload.provider}' is not registered.",
                latency_ms=0.0,
            )

        start = time.perf_counter()
        try:
            resp = await provider_obj.generate(
                messages=[LLMMessage(role="user", content="Reply with OK.")],
                model=selected_model,
                temperature=0.0,
                max_tokens=8,
                api_key_override=raw_key,
            )
            elapsed = round((time.perf_counter() - start) * 1000.0, 2)
            if resp.finish_reason == "unconfigured":
                return BYOKTestResponse(
                    ok=False,
                    provider=payload.provider,
                    model=selected_model,
                    status_code=None,
                    message="API key is empty or invalid.",
                    latency_ms=elapsed,
                )
            return BYOKTestResponse(
                ok=True,
                provider=payload.provider,
                model=selected_model,
                status_code=200,
                message=f"Connected to {payload.provider.upper()} ({selected_model}).",
                latency_ms=elapsed,
            )
        except Exception as exc:
            elapsed = round((time.perf_counter() - start) * 1000.0, 2)
            code = getattr(exc, "status_code", None)
            if code in (401, 403):
                msg = (
                    f"{payload.provider.upper()} rejected the key (HTTP {code}). "
                    "Verify the key is active and authorized for chat completions."
                )
            elif code == 429:
                msg = f"{payload.provider.upper()} returned HTTP 429 (rate limit or quota exhausted)."
            else:
                msg = f"{payload.provider.upper()} connection failed: {sanitize_provider_error(exc)}"
            return BYOKTestResponse(
                ok=False,
                provider=payload.provider,
                model=selected_model,
                status_code=code if isinstance(code, int) else None,
                message=msg,
                latency_ms=elapsed,
            )


byok_service = BYOKService()
