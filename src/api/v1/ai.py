"""FastAPI router for AI Gateway model completion and Socratic tutoring endpoints."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.auth.models import User
from src.infrastructure.ai.circuit_breaker import ProviderUnavailableException
from src.infrastructure.ai.gateway import ServiceUnavailableException, StreamInterruptedException
from src.infrastructure.database.dependencies import get_db_session
from src.modules.auth.dependencies import get_current_active_user
from src.modules.billing.rate_limit import rate_limit
from src.modules.ai.byok_service import byok_service
from src.modules.ai.schemas import (
    AIGenerateRequest,
    AIGenerateResponse,
    BYOKCredentialTestRequest,
    BYOKCredentialUpsertRequest,
    BYOKCredentialView,
    BYOKSettingsResponse,
    BYOKTestResponse,
    SocraticHintRequest,
    SocraticHintResponse,
)
from src.modules.ai.service import ai_service

router = APIRouter()


@router.post(
    "/generate",
    name="ai-generate",
    status_code=status.HTTP_200_OK,
    response_model=AIGenerateResponse,
    tags=["AI Gateway"],
    dependencies=[Depends(rate_limit(requests=30, window=60, policy="user_or_ip", scope="ai_generate"))],
)
async def generate_completion(
    request: AIGenerateRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> AIGenerateResponse:
    """Generate LLM response through AI Gateway with input guardrail validation."""
    return await ai_service.generate_completion(user_id=current_user.id, request=request, session=db)


@router.post(
    "/socratic-hint",
    name="ai-socratic-hint",
    status_code=status.HTTP_200_OK,
    response_model=SocraticHintResponse,
    tags=["AI Gateway"],
    dependencies=[Depends(rate_limit(requests=30, window=60, policy="user_or_ip", scope="ai_hint"))],
)
async def generate_socratic_hint(
    request: SocraticHintRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> SocraticHintResponse:
    """Generate Socratic hint for exercise code submission."""
    return await ai_service.generate_socratic_hint(user_id=current_user.id, request=request, session=db)


@router.post(
    "/generate/stream",
    name="ai-generate-stream",
    tags=["AI Gateway"],
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="user_or_ip", scope="ai_stream"))],
)
async def generate_stream(
    request: AIGenerateRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StreamingResponse:
    """Stream AI token generation response using Server-Sent Events (SSE)."""

    async def sse_event_generator() -> AsyncGenerator[str, None]:
        try:
            async for chunk in ai_service.generate_stream(user_id=current_user.id, request=request, session=db):
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"
        except (ServiceUnavailableException, ProviderUnavailableException):
            yield 'event: error\ndata: {"error": "AI unavailable", "code": "AI_UNAVAILABLE"}\n\n'
        except StreamInterruptedException:
            yield 'event: error\ndata: {"error": "Stream interrupted", "code": "STREAM_INTERRUPTED"}\n\n'

    return StreamingResponse(sse_event_generator(), media_type="text/event-stream")


@router.get(
    "/usage",
    name="ai-usage-summary",
    status_code=status.HTTP_200_OK,
    tags=["AI Gateway"],
)
async def get_ai_usage(
    current_user: Annotated[User, Depends(get_current_active_user)],
    user_id: str | None = None,
    all_users: bool = False,
) -> dict[str, Any]:
    """Retrieve authenticated token consumption, request counts, and estimated costs in USD.

    Scoped strictly to the requesting user. Administrators/superusers may view system-wide
    or user-specific metrics.
    """
    from src.infrastructure.ai.telemetry import usage_tracker

    is_admin = current_user.is_superuser or (current_user.role and current_user.role.name == "admin")

    if is_admin and all_users:
        return usage_tracker.get_summary(user_id=None)
    if is_admin and user_id:
        return usage_tracker.get_summary(user_id=user_id)

    return usage_tracker.get_summary(user_id=current_user.id)


@router.get(
    "/tutor-sessions/latest",
    name="ai-tutor-session-latest",
    status_code=status.HTTP_200_OK,
    tags=["AI Gateway"],
)
async def get_latest_tutor_session(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    exercise_id: str | None = None,
) -> dict[str, Any]:
    """Retrieve the authenticated user's latest saved Socratic tutor session for continuity."""
    import json as _json
    from sqlalchemy import desc, select
    from src.domain.learning.models import TutorSession

    stmt = select(TutorSession).where(TutorSession.user_id == current_user.id)
    if exercise_id:
        stmt = stmt.where(TutorSession.exercise_id == exercise_id)
    stmt = stmt.order_by(desc(TutorSession.updated_at)).limit(1)
    result = await db.execute(stmt)
    sess = result.scalars().first()
    if not sess:
        return {"session_id": None, "messages": []}
    try:
        msgs = _json.loads(sess.messages_json or "[]")
    except Exception:
        msgs = []
    return {
        "session_id": sess.id,
        "exercise_id": sess.exercise_id,
        "messages": msgs,
        "updated_at": sess.updated_at.isoformat() if sess.updated_at else None,
    }


@router.get(
    "/credentials",
    name="ai-byok-list",
    status_code=status.HTTP_200_OK,
    response_model=BYOKSettingsResponse,
    tags=["AI BYOK"],
)
async def get_byok_credentials(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> BYOKSettingsResponse:
    """List masked BYOK AI provider credentials and supported models for the authenticated user."""
    return await byok_service.get_settings(db, current_user.id)


@router.put(
    "/credentials",
    name="ai-byok-upsert",
    status_code=status.HTTP_200_OK,
    response_model=BYOKCredentialView,
    tags=["AI BYOK"],
)
async def upsert_byok_credential(
    payload: BYOKCredentialUpsertRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> BYOKCredentialView:
    """Encrypt and save or replace the authenticated user's BYOK AI provider key."""
    return await byok_service.upsert_credential(db, current_user.id, payload)


@router.delete(
    "/credentials/{provider}",
    name="ai-byok-delete",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    tags=["AI BYOK"],
)
async def delete_byok_credential(
    provider: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    """Delete the authenticated user's stored BYOK credential for the given provider."""
    await byok_service.delete_credential(db, current_user.id, provider)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/credentials/test",
    name="ai-byok-test",
    status_code=status.HTTP_200_OK,
    response_model=BYOKTestResponse,
    tags=["AI BYOK"],
    dependencies=[Depends(rate_limit(requests=15, window=60, policy="user_or_ip", scope="ai_byok_test"))],
)
async def test_byok_credential(
    payload: BYOKCredentialTestRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> BYOKTestResponse:
    """Run a minimal real chat-completion check against the provider without exposing the key."""
    return await byok_service.test_connection(db, current_user.id, payload)
