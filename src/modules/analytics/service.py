"""MongoDB service implementing validated CRUD, ownership checks, embedding/referencing, and aggregations."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

from src.infrastructure.mongo.client import mongo_manager
from src.modules.analytics.schemas import (
    AnalyticsSummaryResponse,
    ConceptAnalyticsBucket,
    DailyActivityBucket,
    LearningSessionResponse,
    SessionCreateRequest,
    SessionEventCreateRequest,
    SessionEventResponse,
    SessionFeedbackUpdateRequest,
)


def _require_db() -> Any:
    db = mongo_manager.get_database()
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB analytics database is unavailable. Start MongoDB or configure DSA_MONGODB_URL.",
        )
    return db


def _serialize_session(doc: dict[str, Any]) -> LearningSessionResponse:
    return LearningSessionResponse(
        id=str(doc["_id"]),
        user_id=doc["user_id"],
        exercise_id=doc.get("exercise_id"),
        concept=doc.get("concept", "General"),
        difficulty=doc.get("difficulty", "easy"),
        status=doc.get("status", "active"),
        event_count=int(doc.get("event_count", 0)),
        embedded_feedback=doc.get("embedded_feedback"),
        started_at=doc["started_at"],
        updated_at=doc["updated_at"],
    )


def _serialize_event(doc: dict[str, Any]) -> SessionEventResponse:
    return SessionEventResponse(
        id=str(doc["_id"]),
        session_id=doc["session_id"],
        user_id=doc["user_id"],
        exercise_id=doc.get("exercise_id"),
        concept=doc.get("concept", "General"),
        event_type=doc["event_type"],
        duration_ms=int(doc.get("duration_ms", 0)),
        passed=doc.get("passed"),
        hint_tier=doc.get("hint_tier"),
        metadata=doc.get("metadata", {}),
        timestamp=doc["timestamp"],
    )


class MongoAnalyticsService:
    """Service layer for MongoDB learning-session documents and referenced telemetry events."""

    async def create_session(self, user_id: str, payload: SessionCreateRequest) -> LearningSessionResponse:
        """Create a MongoDB learning-session document owned by user_id."""
        db = _require_db()
        now = datetime.now(timezone.utc)
        doc = {
            "_id": str(uuid.uuid4()),
            "user_id": user_id,
            "exercise_id": payload.exercise_id,
            "concept": payload.concept.strip(),
            "difficulty": payload.difficulty,
            "status": "active",
            "event_count": 0,
            "embedded_feedback": None,
            "started_at": now,
            "updated_at": now,
        }
        await db["learning_sessions"].insert_one(doc)
        return _serialize_session(doc)

    async def list_sessions(self, user_id: str, limit: int = 20) -> list[LearningSessionResponse]:
        """List learning sessions belonging to user_id ordered by latest activity."""
        db = _require_db()
        cursor = db["learning_sessions"].find({"user_id": user_id}).sort("updated_at", -1).limit(limit)
        docs = await cursor.to_list(length=limit)
        return [_serialize_session(d) for d in docs]

    async def _get_owned_session(
        self,
        db: Any,
        session_id: str,
        user_id: str,
        is_admin: bool = False,
    ) -> dict[str, Any]:
        doc = await db["learning_sessions"].find_one({"_id": session_id})
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning session not found")
        if doc["user_id"] != user_id and not is_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this session")
        return dict(doc)

    async def get_session_detail(
        self, session_id: str, user_id: str, is_admin: bool = False
    ) -> dict[str, Any]:
        """Retrieve a session and its referenced events with ownership enforcement."""
        db = _require_db()
        doc = await self._get_owned_session(db, session_id, user_id, is_admin=is_admin)
        cursor = db["learning_session_events"].find({"session_id": session_id}).sort("timestamp", 1).limit(200)
        events = await cursor.to_list(length=200)
        return {
            "session": _serialize_session(doc),
            "events": [_serialize_event(e) for e in events],
        }

    async def append_event(
        self,
        session_id: str,
        user_id: str,
        payload: SessionEventCreateRequest,
        is_admin: bool = False,
    ) -> SessionEventResponse:
        """Append a referenced event document and increment session event_count."""
        db = _require_db()
        session_doc = await self._get_owned_session(db, session_id, user_id, is_admin=is_admin)
        now = datetime.now(timezone.utc)
        event_doc = {
            "_id": str(uuid.uuid4()),
            "session_id": session_id,
            "user_id": session_doc["user_id"],
            "exercise_id": session_doc.get("exercise_id"),
            "concept": (payload.concept or session_doc.get("concept") or "General").strip(),
            "event_type": payload.event_type,
            "duration_ms": payload.duration_ms,
            "passed": payload.passed,
            "hint_tier": payload.hint_tier,
            "metadata": payload.metadata,
            "timestamp": now,
        }
        await db["learning_session_events"].insert_one(event_doc)
        await db["learning_sessions"].update_one(
            {"_id": session_id},
            {"$inc": {"event_count": 1}, "$set": {"updated_at": now}},
        )
        return _serialize_event(event_doc)

    async def update_feedback(
        self,
        session_id: str,
        user_id: str,
        payload: SessionFeedbackUpdateRequest,
        is_admin: bool = False,
    ) -> LearningSessionResponse:
        """Embed validated coaching feedback inside the learning session document."""
        db = _require_db()
        await self._get_owned_session(db, session_id, user_id, is_admin=is_admin)
        now = datetime.now(timezone.utc)
        embedded = {
            "rating": payload.rating,
            "helpful": payload.helpful,
            "comment": payload.comment,
            "updated_at": now,
        }
        await db["learning_sessions"].update_one(
            {"_id": session_id},
            {"$set": {"embedded_feedback": embedded, "updated_at": now}},
        )
        updated = await db["learning_sessions"].find_one({"_id": session_id})
        return _serialize_session(updated)

    async def delete_session(self, session_id: str, user_id: str, is_admin: bool = False) -> dict[str, str]:
        """Delete a learning session and cascade-delete referenced events."""
        db = _require_db()
        await self._get_owned_session(db, session_id, user_id, is_admin=is_admin)
        await db["learning_session_events"].delete_many({"session_id": session_id})
        await db["learning_sessions"].delete_one({"_id": session_id})
        return {"status": "deleted", "session_id": session_id}

    async def get_summary(self, user_id: str, concept: str | None = None) -> AnalyticsSummaryResponse:
        """Compute MongoDB aggregation summary across sessions and referenced events."""
        db = _require_db()
        match_stage: dict[str, Any] = {"user_id": user_id}
        if concept:
            match_stage["concept"] = concept

        # Aggregation pipeline 1: Group referenced events by concept
        concept_pipeline = [
            {"$match": match_stage},
            {
                "$group": {
                    "_id": "$concept",
                    "total_events": {"$sum": 1},
                    "hint_requests": {"$sum": {"$cond": [{"$eq": ["$event_type", "hint_requested"]}, 1, 0]}},
                    "code_runs": {"$sum": {"$cond": [{"$in": ["$event_type", ["code_run", "submission"]]}, 1, 0]}},
                    "passed_runs": {"$sum": {"$cond": [{"$eq": ["$passed", True]}, 1, 0]}},
                    "avg_duration_ms": {"$avg": "$duration_ms"},
                }
            },
            {"$sort": {"total_events": -1}},
        ]
        concept_rows = await db["learning_session_events"].aggregate(concept_pipeline).to_list(length=50)

        # Aggregation pipeline 2: Daily activity timeline
        daily_pipeline = [
            {"$match": match_stage},
            {
                "$group": {
                    "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}},
                    "events": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
            {"$limit": 30},
        ]
        daily_rows = await db["learning_session_events"].aggregate(daily_pipeline).to_list(length=30)

        # Aggregation pipeline 3: Embedded coaching feedback rating stats across sessions
        feedback_pipeline = [
            {"$match": {"user_id": user_id, "embedded_feedback.rating": {"$ne": None}}},
            {
                "$group": {
                    "_id": None,
                    "avg_rating": {"$avg": "$embedded_feedback.rating"},
                    "count": {"$sum": 1},
                }
            },
        ]
        feedback_rows = await db["learning_sessions"].aggregate(feedback_pipeline).to_list(length=1)

        total_sessions = await db["learning_sessions"].count_documents({"user_id": user_id})
        total_events = await db["learning_session_events"].count_documents(match_stage)

        avg_rating = None
        rated_count = 0
        if feedback_rows:
            avg_rating = round(float(feedback_rows[0]["avg_rating"]), 2)
            rated_count = int(feedback_rows[0]["count"])

        return AnalyticsSummaryResponse(
            mongo_status=await mongo_manager.check_health(),
            total_sessions=int(total_sessions),
            total_events=int(total_events),
            avg_feedback_rating=avg_rating,
            rated_sessions_count=rated_count,
            by_concept=[
                ConceptAnalyticsBucket(
                    concept=str(r["_id"] or "General"),
                    total_events=int(r["total_events"]),
                    hint_requests=int(r["hint_requests"]),
                    code_runs=int(r["code_runs"]),
                    passed_runs=int(r["passed_runs"]),
                    avg_duration_ms=round(float(r.get("avg_duration_ms") or 0.0), 1),
                )
                for r in concept_rows
            ],
            daily_activity=[
                DailyActivityBucket(date=str(r["_id"]), events=int(r["events"]))
                for r in daily_rows
            ],
        )


mongo_analytics_service = MongoAnalyticsService()
