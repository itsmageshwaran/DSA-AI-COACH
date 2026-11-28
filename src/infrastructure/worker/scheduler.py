"""Idempotent scheduled jobs for periodic revision scheduling and learning summaries."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.logging.logger import logger
from src.domain.auth.models import User
from src.domain.learning.models import Concept
from src.domain.learning_intelligence.models import (
    ConceptReviewState,
    LearningSummary,
    ReviewLog,
    ScheduledJobRun,
)


def resolve_timezone(tz_name: str | None) -> tuple[tzinfo, str]:
    """Validate and resolve an IANA timezone name, falling back safely to UTC."""
    candidate = (tz_name or "UTC").strip() or "UTC"
    if candidate.upper() == "UTC":
        return timezone.utc, "UTC"
    try:
        return ZoneInfo(candidate), candidate
    except (ZoneInfoNotFoundError, ModuleNotFoundError):
        logger.warning("Unknown timezone requested; defaulting to UTC", requested_tz=candidate)
        return timezone.utc, "UTC"


async def generate_user_learning_summary(
    session: AsyncSession,
    user_id: str,
    tz_name: str = "UTC",
    now_utc: datetime | None = None,
    job_name: str = "daily_revision_summary",
) -> dict[str, Any]:
    """Idempotently compute due revisions and a daily learning summary for one user.

    Prevents duplicate execution within the same local calendar day (period_key)
    in the user's resolved timezone. Never dispatches external emails/messages
    without an explicitly configured delivery integration.
    """
    tz, normalized_tz = resolve_timezone(tz_name)
    reference_now = now_utc or datetime.now(timezone.utc)
    if reference_now.tzinfo is None:
        reference_now = reference_now.replace(tzinfo=timezone.utc)
    local_now = reference_now.astimezone(tz)
    period_key = local_now.strftime("%Y-%m-%d")

    existing_run_stmt = select(ScheduledJobRun).where(
        ScheduledJobRun.job_name == job_name,
        ScheduledJobRun.user_id == user_id,
        ScheduledJobRun.period_key == period_key,
    )
    existing_run = (await session.execute(existing_run_stmt)).scalar_one_or_none()
    if existing_run is not None:
        existing_summary_stmt = select(LearningSummary).where(
            LearningSummary.user_id == user_id,
            LearningSummary.period_key == period_key,
        )
        existing_summary = (await session.execute(existing_summary_stmt)).scalar_one_or_none()
        return {
            "status": "skipped_duplicate",
            "period_key": period_key,
            "timezone": normalized_tz,
            "summary_id": existing_summary.id if existing_summary else None,
        }

    # Query due revisions joined with Concept names
    due_stmt = (
        select(ConceptReviewState, Concept.name)
        .join(Concept, ConceptReviewState.concept_id == Concept.id)
        .where(
            ConceptReviewState.user_id == user_id,
            ConceptReviewState.next_review_date <= reference_now,
        )
        .order_by(ConceptReviewState.interval_days.asc())
    )
    due_rows = (await session.execute(due_stmt)).all()
    due_concepts = [
        {
            "concept_id": state.concept_id,
            "concept_name": concept_name,
            "interval_days": state.interval_days,
            "ease_factor": round(state.ease_factor, 2),
            "next_review_date": state.next_review_date.isoformat(),
        }
        for state, concept_name in due_rows
    ]

    window_start = reference_now - timedelta(days=1)
    reviews_count_stmt = select(func.count(ReviewLog.id)).where(
        ReviewLog.user_id == user_id,
        ReviewLog.reviewed_at >= window_start,
    )
    reviews_completed = int((await session.execute(reviews_count_stmt)).scalar() or 0)

    if due_concepts:
        names_preview = ", ".join(c["concept_name"] for c in due_concepts[:3])
        summary_text = (
            f"{len(due_concepts)} concept revision(s) due ({names_preview}). "
            f"Completed {reviews_completed} spaced-repetition review(s) in the last 24h."
        )
    else:
        summary_text = (
            f"All spaced-repetition revisions are up to date for {period_key} ({normalized_tz}). "
            f"Completed {reviews_completed} review(s) in the last 24h."
        )

    run_record = ScheduledJobRun(
        job_name=job_name,
        user_id=user_id,
        period_key=period_key,
        timezone_name=normalized_tz,
        status="completed",
        executed_at=reference_now,
    )
    summary_record = LearningSummary(
        user_id=user_id,
        period_key=period_key,
        timezone_name=normalized_tz,
        due_revisions_count=len(due_concepts),
        due_concepts_json=json.dumps(due_concepts),
        reviews_completed=reviews_completed,
        summary_text=summary_text,
        delivery_channel="in_app",
        delivery_status="ready",
    )

    try:
        session.add(run_record)
        session.add(summary_record)
        await session.commit()
        await session.refresh(summary_record)
        return {
            "status": "created",
            "period_key": period_key,
            "timezone": normalized_tz,
            "summary_id": summary_record.id,
            "due_revisions_count": len(due_concepts),
            "reviews_completed": reviews_completed,
            "summary_text": summary_text,
        }
    except IntegrityError:
        await session.rollback()
        return {
            "status": "skipped_duplicate",
            "period_key": period_key,
            "timezone": normalized_tz,
        }


async def run_all_users_revision_scheduler(
    session: AsyncSession,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Run idempotent daily revision digest generation across all active users."""
    users_res = await session.execute(select(User.id).where(User.is_active.is_(True)))
    user_ids = list(users_res.scalars().all())
    created = 0
    skipped = 0
    for uid in user_ids:
        res = await generate_user_learning_summary(session=session, user_id=uid, tz_name="UTC", now_utc=now_utc)
        if res["status"] == "created":
            created += 1
        else:
            skipped += 1
    return {"users_scanned": len(user_ids), "created": created, "skipped_duplicate": skipped}


async def get_user_revision_digest(
    session: AsyncSession,
    user_id: str,
    tz_name: str = "UTC",
) -> dict[str, Any]:
    """Return currently due concept revisions and recent scheduled learning summaries."""
    _, normalized_tz = resolve_timezone(tz_name)
    now_utc = datetime.now(timezone.utc)

    due_stmt = (
        select(ConceptReviewState, Concept.name)
        .join(Concept, ConceptReviewState.concept_id == Concept.id)
        .where(
            ConceptReviewState.user_id == user_id,
            ConceptReviewState.next_review_date <= now_utc,
        )
        .order_by(ConceptReviewState.interval_days.asc())
    )
    due_rows = (await session.execute(due_stmt)).all()
    due_revisions = [
        {
            "concept_id": state.concept_id,
            "concept_name": concept_name,
            "interval_days": state.interval_days,
            "ease_factor": round(state.ease_factor, 2),
            "repetitions": state.repetitions,
            "next_review_date": state.next_review_date.isoformat(),
        }
        for state, concept_name in due_rows
    ]

    summaries_stmt = (
        select(LearningSummary)
        .where(LearningSummary.user_id == user_id)
        .order_by(desc(LearningSummary.period_key))
        .limit(7)
    )
    summaries = list((await session.execute(summaries_stmt)).scalars().all())

    return {
        "timezone": normalized_tz,
        "due_revisions_count": len(due_revisions),
        "due_revisions": due_revisions,
        "summaries": [
            {
                "id": s.id,
                "period_key": s.period_key,
                "timezone_name": s.timezone_name,
                "due_revisions_count": s.due_revisions_count,
                "due_concepts": json.loads(s.due_concepts_json or "[]"),
                "reviews_completed": s.reviews_completed,
                "summary_text": s.summary_text,
                "delivery_channel": s.delivery_channel,
                "delivery_status": s.delivery_status,
            }
            for s in summaries
        ],
    }
