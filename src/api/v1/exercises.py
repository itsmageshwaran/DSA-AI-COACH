"""Exercises API endpoints (/api/v1/exercises) with SQL JOINs, filtering, sorting, and grouping."""

from __future__ import annotations

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import asc, case, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.domain.auth.models import User
from src.domain.learning.models import Concept, Exercise, Lesson, Progress
from src.infrastructure.database.dependencies import get_db_session
from src.modules.auth.dependencies import get_current_active_user
from src.modules.learning.schemas import ExerciseResponse

router = APIRouter()


class ConceptSummaryItem(BaseModel):
    """Aggregated exercise statistics grouped by DSA Concept."""

    concept_name: str
    concept_id: str | None = None
    total_exercises: int
    easy_count: int
    medium_count: int
    hard_count: int


def _parse_hints(hints_json: str | None) -> list[str]:
    """Safely parse hints_json column into a list of strings."""
    if not hints_json:
        return []
    try:
        parsed = json.loads(hints_json)
        if isinstance(parsed, list):
            return [str(h) for h in parsed]
    except (json.JSONDecodeError, TypeError):
        pass
    return []


def _build_exercise_response(
    e: Exercise,
    concept_name: str | None,
    is_completed: bool,
    verification_type: str | None = None,
) -> ExerciseResponse:
    """Build a fully-populated ExerciseResponse from an ORM Exercise."""
    return ExerciseResponse(
        id=e.id,
        title=e.title,
        instructions=e.instructions,
        starter_code=e.starter_code,
        lesson_id=e.lesson_id,
        difficulty=e.difficulty,
        concept_name=concept_name,
        is_completed=is_completed,
        verification_type=verification_type,
        test_cases_json=e.test_cases_json,
        entrypoint=e.entrypoint,
        created_at=e.created_at,
        hints=_parse_hints(e.hints_json),
        company_tags=e.company_tags,
        required_concept=e.required_concept,
        difficulty_tier=e.difficulty_tier,
        leetcode_slug=getattr(e, "leetcode_slug", None),
        leetcode_url=getattr(e, "leetcode_url", None),
    )


@router.get("/summary/by-concept", response_model=list[ConceptSummaryItem], summary="Group exercises summary by Concept")
async def get_exercises_summary_by_concept(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> list[ConceptSummaryItem]:
    """Demonstrate SQL JOINs and GROUP BY aggregation across Concepts and Exercises."""
    stmt = (
        select(
            Concept.id.label("concept_id"),
            func.coalesce(Concept.name, "General").label("concept_name"),
            func.count(Exercise.id).label("total_exercises"),
            func.sum(case((func.lower(Exercise.difficulty) == "easy", 1), else_=0)).label("easy_count"),
            func.sum(case((func.lower(Exercise.difficulty) == "medium", 1), else_=0)).label("medium_count"),
            func.sum(case((func.lower(Exercise.difficulty) == "hard", 1), else_=0)).label("hard_count"),
        )
        .select_from(Exercise)
        .outerjoin(Lesson, Exercise.lesson_id == Lesson.id)
        .outerjoin(Concept, Lesson.concept_id == Concept.id)
        .group_by(Concept.id, func.coalesce(Concept.name, "General"))
        .order_by(func.count(Exercise.id).desc())
    )

    result = await db.execute(stmt)
    rows = result.all()

    return [
        ConceptSummaryItem(
            concept_name=row.concept_name,
            concept_id=row.concept_id,
            total_exercises=int(row.total_exercises or 0),
            easy_count=int(row.easy_count or 0),
            medium_count=int(row.medium_count or 0),
            hard_count=int(row.hard_count or 0),
        )
        for row in rows
    ]


@router.get("", response_model=list[ExerciseResponse], summary="List exercises with filtering, JOINs, and sorting")
async def list_exercises(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    difficulty: Annotated[str | None, Query(description="Filter by difficulty ('easy', 'medium', 'hard')")] = None,
    concept_name: Annotated[str | None, Query(description="Filter by concept name (e.g. 'Arrays')")] = None,
    search: Annotated[str | None, Query(description="Keyword search in title or instructions")] = None,
    company: Annotated[str | None, Query(description="Filter by company tag")] = None,
    sort_by: Annotated[str, Query(description="Sort field: 'title', 'difficulty', or 'created_at'")] = "title",
    order: Annotated[str, Query(description="Sort direction: 'asc' or 'desc'")] = "asc",
) -> list[ExerciseResponse]:
    """Retrieve exercises with SQL JOINs, predicate filtering, and ordering."""
    # Build query with SQL JOINs across Exercise, Lesson, and Concept
    query = (
        select(Exercise)
        .outerjoin(Lesson, Exercise.lesson_id == Lesson.id)
        .outerjoin(Concept, Lesson.concept_id == Concept.id)
        .options(selectinload(Exercise.lesson).selectinload(Lesson.concept))
    )

    # 1. Predicate Filtering
    if difficulty:
        query = query.where(func.lower(Exercise.difficulty) == difficulty.lower().strip())

    if concept_name:
        query = query.where(func.lower(Concept.name) == concept_name.lower().strip())

    if company:
        query = query.where(Exercise.company_tags.ilike(f"%{company.strip()}%"))

    if search:
        search_term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Exercise.title.ilike(search_term),
                Exercise.instructions.ilike(search_term),
            )
        )

    # 2. Ordering
    order_func = desc if order.lower() == "desc" else asc
    if sort_by.lower() == "difficulty":
        query = query.order_by(order_func(Exercise.difficulty), asc(Exercise.title))
    elif sort_by.lower() == "created_at":
        query = query.order_by(order_func(Exercise.created_at))
    else:
        query = query.order_by(order_func(Exercise.title))

    result = await db.execute(query)
    exercises = result.scalars().all()

    # Fetch user completion progress
    prog_result = await db.execute(select(Progress).where(Progress.user_id == current_user.id))
    progress_records = prog_result.scalars().all()
    completed_lesson_data = {p.lesson_id: p.verification_type for p in progress_records if p.completed}

    responses = []
    for e in exercises:
        c_name = e.lesson.concept.name if e.lesson and e.lesson.concept else "General"
        is_completed = e.lesson_id in completed_lesson_data
        verification_type = completed_lesson_data.get(e.lesson_id)
        responses.append(_build_exercise_response(e, c_name, is_completed, verification_type))

    return responses


@router.get("/{exercise_id}", response_model=ExerciseResponse, summary="Get exercise by ID")
async def get_exercise(
    exercise_id: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> ExerciseResponse:
    """Retrieve a specific exercise by ID with full enriched metadata."""
    stmt = (
        select(Exercise)
        .options(selectinload(Exercise.lesson).selectinload(Lesson.concept))
        .where(Exercise.id == exercise_id)
    )
    result = await db.execute(stmt)
    exercise = result.scalars().first()

    if not exercise:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exercise not found",
        )

    concept_name = (
        exercise.lesson.concept.name
        if exercise.lesson and exercise.lesson.concept
        else None
    )

    prog_result = await db.execute(
        select(Progress).where(
            Progress.user_id == current_user.id,
            Progress.lesson_id == exercise.lesson_id,
            Progress.completed == True,
        )
    )
    progress_record = prog_result.scalars().first()
    is_completed = progress_record is not None
    verification_type = progress_record.verification_type if progress_record else None

    return _build_exercise_response(exercise, concept_name, is_completed, verification_type)
