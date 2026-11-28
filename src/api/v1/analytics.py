"""FastAPI router for MongoDB learning-session analytics CRUD and aggregations."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status

from src.domain.auth.models import User
from src.modules.analytics.schemas import (
    AnalyticsSummaryResponse,
    LearningSessionResponse,
    SessionCreateRequest,
    SessionEventCreateRequest,
    SessionEventResponse,
    SessionFeedbackUpdateRequest,
)
from src.modules.analytics.service import mongo_analytics_service
from src.modules.auth.dependencies import get_current_active_user

router = APIRouter(prefix="/analytics", tags=["MongoDB Analytics"])


def _is_admin(user: User) -> bool:
    return bool(user.is_superuser or (user.role and user.role.name == "admin"))


@router.post("/sessions", response_model=LearningSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_analytics_session(
    payload: SessionCreateRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> LearningSessionResponse:
    """Create a MongoDB learning-session document."""
    return await mongo_analytics_service.create_session(current_user.id, payload)


@router.get("/sessions", response_model=list[LearningSessionResponse], status_code=status.HTTP_200_OK)
async def list_analytics_sessions(
    current_user: Annotated[User, Depends(get_current_active_user)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[LearningSessionResponse]:
    """List authenticated user's MongoDB learning sessions."""
    return await mongo_analytics_service.list_sessions(current_user.id, limit=limit)


@router.get("/sessions/{session_id}", status_code=status.HTTP_200_OK)
async def get_analytics_session_detail(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> dict[str, Any]:
    """Read a learning session with its referenced events (owner or admin only)."""
    return await mongo_analytics_service.get_session_detail(
        session_id=session_id,
        user_id=current_user.id,
        is_admin=_is_admin(current_user),
    )


@router.post("/sessions/{session_id}/events", response_model=SessionEventResponse, status_code=status.HTTP_201_CREATED)
async def append_session_event(
    session_id: str,
    payload: SessionEventCreateRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> SessionEventResponse:
    """Append a referenced event document to learning_session_events."""
    return await mongo_analytics_service.append_event(
        session_id=session_id,
        user_id=current_user.id,
        payload=payload,
        is_admin=_is_admin(current_user),
    )


@router.patch("/sessions/{session_id}/feedback", response_model=LearningSessionResponse, status_code=status.HTTP_200_OK)
async def update_session_feedback(
    session_id: str,
    payload: SessionFeedbackUpdateRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> LearningSessionResponse:
    """Update embedded coaching feedback inside the learning session document."""
    return await mongo_analytics_service.update_feedback(
        session_id=session_id,
        user_id=current_user.id,
        payload=payload,
        is_admin=_is_admin(current_user),
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_200_OK)
async def delete_analytics_session(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> dict[str, str]:
    """Delete a learning session and its referenced events."""
    return await mongo_analytics_service.delete_session(
        session_id=session_id,
        user_id=current_user.id,
        is_admin=_is_admin(current_user),
    )


@router.get("/summary", response_model=AnalyticsSummaryResponse, status_code=status.HTTP_200_OK)
async def get_analytics_summary(
    current_user: Annotated[User, Depends(get_current_active_user)],
    concept: str | None = Query(default=None),
) -> AnalyticsSummaryResponse:
    """Compute MongoDB aggregation pipeline summary across user's sessions and events."""
    return await mongo_analytics_service.get_summary(current_user.id, concept=concept)
