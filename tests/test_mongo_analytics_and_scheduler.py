"""Tests for MongoDB learning-session analytics and scheduled jobs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi import status
from httpx import AsyncClient

from src.domain.learning.models import Concept
from src.domain.learning_intelligence.models import ConceptReviewState
from src.infrastructure.database.session import AsyncSessionFactory
from src.infrastructure.mongo.client import mongo_manager
from src.infrastructure.worker.scheduler import generate_user_learning_summary
from src.infrastructure.worker.worker import WorkerSettings, periodic_revision_cron


class _FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, field: str, direction: int) -> _FakeCursor:
        self._docs.sort(key=lambda d: d.get(field), reverse=(direction < 0))
        return self

    def limit(self, n: int) -> _FakeCursor:
        self._docs = self._docs[:n]
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        return self._docs[:length] if length else list(self._docs)


class _FakeAggregateCursor:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        return self._rows[:length] if length else list(self._rows)


class _FakeCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []
        self.indexes: list[Any] = []

    async def create_index(self, keys: list[tuple[str, int]], name: str = "") -> str:
        self.indexes.append({"keys": keys, "name": name})
        return name

    async def insert_one(self, doc: dict[str, Any]) -> None:
        self.docs.append(dict(doc))

    def _matches(self, doc: dict[str, Any], filt: dict[str, Any]) -> bool:
        for k, v in filt.items():
            # Support dotted path like embedded_feedback.rating
            val: Any = doc
            for part in k.split("."):
                val = val.get(part) if isinstance(val, dict) else None
            if isinstance(v, dict) and "$ne" in v:
                if val == v["$ne"]:
                    return False
            elif val != v:
                return False
        return True

    def find(self, filt: dict[str, Any]) -> _FakeCursor:
        return _FakeCursor([dict(d) for d in self.docs if self._matches(d, filt)])

    async def find_one(self, filt: dict[str, Any]) -> dict[str, Any] | None:
        for d in self.docs:
            if self._matches(d, filt):
                return dict(d)
        return None

    async def update_one(self, filt: dict[str, Any], update: dict[str, Any]) -> None:
        for d in self.docs:
            if self._matches(d, filt):
                for k, v in update.get("$inc", {}).items():
                    d[k] = d.get(k, 0) + v
                for k, v in update.get("$set", {}).items():
                    d[k] = v
                break

    async def delete_one(self, filt: dict[str, Any]) -> None:
        self.docs = [d for d in self.docs if not self._matches(d, filt)]

    async def delete_many(self, filt: dict[str, Any]) -> None:
        self.docs = [d for d in self.docs if not self._matches(d, filt)]

    async def count_documents(self, filt: dict[str, Any]) -> int:
        return sum(1 for d in self.docs if self._matches(d, filt))

    @staticmethod
    def _eval_group_key(group_key: Any, row: dict[str, Any]) -> Any:
        if group_key is None:
            return None
        if isinstance(group_key, str) and group_key.startswith("$"):
            return row.get(group_key[1:])
        if isinstance(group_key, dict) and "$dateToString" in group_key:
            dt = row.get("timestamp")
            return dt.strftime("%Y-%m-%d") if isinstance(dt, datetime) else "1970-01-01"
        return str(group_key)

    @staticmethod
    def _eval_group_field(expr: dict[str, Any], items: list[dict[str, Any]]) -> Any:
        if "$sum" in expr:
            s = expr["$sum"]
            if s == 1:
                return len(items)
            if isinstance(s, dict) and "$cond" in s:
                cond = s["$cond"][0]
                if "$eq" in cond:
                    lhs, rhs = cond["$eq"]
                    return sum(1 for it in items if it.get(lhs[1:]) == rhs)
                if "$in" in cond:
                    lhs, rhs = cond["$in"]
                    return sum(1 for it in items if it.get(lhs[1:]) in rhs)
        if "$avg" in expr:
            target = expr["$avg"][1:]
            vals: list[float] = []
            for it in items:
                val: Any = it
                for p in target.split("."):
                    val = val.get(p) if isinstance(val, dict) else None
                if val is not None:
                    vals.append(float(val))
            return sum(vals) / len(vals) if vals else 0.0
        return 0

    def _run_group_stage(self, rows: list[dict[str, Any]], spec: dict[str, Any]) -> list[dict[str, Any]]:
        buckets: dict[Any, list[dict[str, Any]]] = {}
        for r in rows:
            buckets.setdefault(self._eval_group_key(spec["_id"], r), []).append(r)
        out: list[dict[str, Any]] = []
        for k, items in buckets.items():
            rec: dict[str, Any] = {"_id": k}
            for field, expr in spec.items():
                if field != "_id":
                    rec[field] = self._eval_group_field(expr, items)
            out.append(rec)
        return out

    def aggregate(self, pipeline: list[dict[str, Any]]) -> _FakeAggregateCursor:
        # Execute the exact $match / $group / $sort stages used by MongoAnalyticsService
        rows = [dict(d) for d in self.docs]
        for stage in pipeline:
            if "$match" in stage:
                rows = [r for r in rows if self._matches(r, stage["$match"])]
            elif "$group" in stage:
                rows = self._run_group_stage(rows, stage["$group"])
            elif "$sort" in stage:
                for k, direction in reversed(list(stage["$sort"].items())):
                    rows.sort(key=lambda r: r.get(k, 0), reverse=(direction < 0))
            elif "$limit" in stage:
                rows = rows[: stage["$limit"]]
        return _FakeAggregateCursor(rows)


class _FakeMongoDB:
    def __init__(self) -> None:
        self._cols: dict[str, _FakeCollection] = {}

    def __getitem__(self, name: str) -> _FakeCollection:
        if name not in self._cols:
            self._cols[name] = _FakeCollection(name)
        return self._cols[name]


@pytest.mark.anyio()
async def test_mongo_analytics_crud_ownership_and_aggregation(
    client: AsyncClient, auth_client: AsyncClient
) -> None:
    """Verify MongoDB session CRUD, embedded feedback, referenced events, ownership, indexes, and aggregations."""
    fake_db = _FakeMongoDB()
    mongo_manager.set_override_db(fake_db)
    try:
        await mongo_manager.ensure_indexes()
        assert len(fake_db["learning_sessions"].indexes) == 2
        assert len(fake_db["learning_session_events"].indexes) == 3

        # 1. Create session
        create_res = await auth_client.post(
            "/api/v1/analytics/sessions",
            json={"exercise_id": "ex_two_sum", "concept": "Arrays", "difficulty": "easy"},
        )
        assert create_res.status_code == status.HTTP_201_CREATED
        sess_id = create_res.json()["id"]

        # 2. Append referenced events
        ev1 = await auth_client.post(
            f"/api/v1/analytics/sessions/{sess_id}/events",
            json={"event_type": "hint_requested", "hint_tier": 1, "duration_ms": 1200},
        )
        assert ev1.status_code == status.HTTP_201_CREATED
        ev2 = await auth_client.post(
            f"/api/v1/analytics/sessions/{sess_id}/events",
            json={"event_type": "code_run", "passed": True, "duration_ms": 400},
        )
        assert ev2.status_code == status.HTTP_201_CREATED

        # 3. Update embedded feedback
        fb_res = await auth_client.patch(
            f"/api/v1/analytics/sessions/{sess_id}/feedback",
            json={"rating": 5, "helpful": True, "comment": "Great Socratic hint!"},
        )
        assert fb_res.status_code == status.HTTP_200_OK
        assert fb_res.json()["embedded_feedback"]["rating"] == 5
        assert fb_res.json()["event_count"] == 2

        # 4. Aggregation summary
        sum_res = await auth_client.get("/api/v1/analytics/summary")
        assert sum_res.status_code == status.HTTP_200_OK
        summary = sum_res.json()
        assert summary["total_sessions"] == 1
        assert summary["total_events"] == 2
        assert summary["avg_feedback_rating"] == 5.0
        assert summary["by_concept"][0]["concept"] == "Arrays"
        assert summary["by_concept"][0]["hint_requests"] == 1
        assert summary["by_concept"][0]["passed_runs"] == 1

        # 5. Ownership check with second user -> 403 Forbidden
        other_user = {"email": "other_mongo@example.com", "password": "Password123", "full_name": "Other"}
        await client.post("/api/v1/auth/register", json=other_user)
        other_login = await client.post("/api/v1/auth/login", json=other_user)
        other_token = other_login.json()["access_token"]
        forbidden = await client.get(
            f"/api/v1/analytics/sessions/{sess_id}",
            headers={"Authorization": f"Bearer {other_token}"},
        )
        assert forbidden.status_code == status.HTTP_403_FORBIDDEN

        # 6. Delete session cascades referenced events
        del_res = await auth_client.delete(f"/api/v1/analytics/sessions/{sess_id}")
        assert del_res.status_code == status.HTTP_200_OK
        assert await fake_db["learning_session_events"].count_documents({"session_id": sess_id}) == 0
    finally:
        mongo_manager.set_override_db(None)


@pytest.mark.anyio()
async def test_mongo_unavailable_returns_503_honestly(auth_client: AsyncClient) -> None:
    """Verify analytics endpoints return 503 instead of faking data when MongoDB is disconnected."""
    mongo_manager.set_override_db(None)
    orig_client = mongo_manager.set_client_for_test(None)
    try:
        resp = await auth_client.get("/api/v1/analytics/summary")
        assert resp.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    finally:
        mongo_manager.set_client_for_test(orig_client)


@pytest.mark.anyio()
async def test_scheduled_revision_job_idempotency_and_timezone(auth_client: AsyncClient) -> None:
    """Verify cron registration, timezone period_key calculation, and duplicate prevention."""
    assert periodic_revision_cron in WorkerSettings.functions
    assert len(WorkerSettings.cron_jobs) >= 1

    # Resolve current user id and create a due review
    me_res = await auth_client.get("/api/v1/users/me")
    user_id = me_res.json()["id"]

    async with AsyncSessionFactory() as session:
        concept = Concept(name="Sliding Window Cron Test", description="Window technique")
        session.add(concept)
        await session.commit()
        await session.refresh(concept)

        fixed_now = datetime(2026, 11, 27, 20, 0, tzinfo=timezone.utc)
        due_state = ConceptReviewState(
            user_id=user_id,
            concept_id=concept.id,
            ease_factor=2.5,
            interval_days=1,
            repetitions=1,
            next_review_date=fixed_now - timedelta(hours=2),
        )
        session.add(due_state)
        await session.commit()

        # In Asia/Kolkata (+05:30), 20:00 UTC is 2026-11-28 01:30
        first = await generate_user_learning_summary(
            session=session, user_id=user_id, tz_name="Asia/Kolkata", now_utc=fixed_now
        )
        assert first["status"] == "created"
        assert first["period_key"] == "2026-11-28"
        assert first["due_revisions_count"] == 1

        # Re-running same period must skip duplicate
        second = await generate_user_learning_summary(
            session=session, user_id=user_id, tz_name="Asia/Kolkata", now_utc=fixed_now
        )
        assert second["status"] == "skipped_duplicate"
        assert second["period_key"] == "2026-11-28"

    # Verify API digest surfaces due revisions & scheduled summaries
    digest_res = await auth_client.get("/api/v1/learning-intelligence/revisions/summary?tz=Asia/Kolkata")
    assert digest_res.status_code == status.HTTP_200_OK
    digest = digest_res.json()
    assert digest["due_revisions_count"] >= 1
    assert any(s["period_key"] == "2026-11-28" for s in digest["summaries"])
