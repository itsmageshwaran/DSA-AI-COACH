"""Pydantic schemas for MongoDB learning-session documents, events, and aggregations."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


EventType = Literal[
    "hint_requested",
    "code_run",
    "submission",
    "agent_review",
    "js_lab_prediction",
    "note_imported",
]


class EmbeddedCoachingFeedback(BaseModel):
    """Embedded 1:1 coaching feedback snapshot stored inside a learning_session document."""

    rating: int = Field(..., ge=1, le=5, description="Helpfulness rating 1-5")
    helpful: bool = Field(default=True)
    comment: str | None = Field(default=None, max_length=500)
    updated_at: datetime


class SessionCreateRequest(BaseModel):
    """Request to create a learning-session analytics document."""

    exercise_id: str | None = Field(default=None, max_length=64)
    concept: str = Field(default="General", min_length=1, max_length=120)
    difficulty: str = Field(default="easy", max_length=40)


class SessionEventCreateRequest(BaseModel):
    """Request to append a referenced event to learning_session_events."""

    event_type: EventType
    concept: str | None = Field(default=None, max_length=120)
    duration_ms: int = Field(default=0, ge=0, le=3_600_000)
    passed: bool | None = None
    hint_tier: int | None = Field(default=None, ge=1, le=5)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SessionFeedbackUpdateRequest(BaseModel):
    """Request to update embedded coaching feedback on a learning session."""

    rating: int = Field(..., ge=1, le=5)
    helpful: bool = True
    comment: str | None = Field(default=None, max_length=500)


class LearningSessionResponse(BaseModel):
    """Serialized learning_session document."""

    id: str
    user_id: str
    exercise_id: str | None = None
    concept: str
    difficulty: str
    status: str
    event_count: int = 0
    embedded_feedback: EmbeddedCoachingFeedback | None = None
    started_at: datetime
    updated_at: datetime


class SessionEventResponse(BaseModel):
    """Serialized learning_session_events document."""

    id: str
    session_id: str
    user_id: str
    exercise_id: str | None = None
    concept: str
    event_type: EventType
    duration_ms: int
    passed: bool | None = None
    hint_tier: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime


class ConceptAnalyticsBucket(BaseModel):
    """Aggregated concept analytics bucket from MongoDB aggregation pipeline."""

    concept: str
    total_events: int
    hint_requests: int
    code_runs: int
    passed_runs: int
    avg_duration_ms: float


class DailyActivityBucket(BaseModel):
    """Daily activity bucket computed via $dateToString."""

    date: str
    events: int


class AnalyticsSummaryResponse(BaseModel):
    """Aggregated learning analytics across sessions and referenced events."""

    mongo_status: str
    total_sessions: int
    total_events: int
    avg_feedback_rating: float | None = None
    rated_sessions_count: int = 0
    by_concept: list[ConceptAnalyticsBucket] = Field(default_factory=list)
    daily_activity: list[DailyActivityBucket] = Field(default_factory=list)
