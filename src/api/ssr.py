"""Server-Side Rendered (SSR) public landing and course/problem catalogue routes."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.domain.learning.models import Concept, Course, Exercise, Lesson
from src.infrastructure.database.dependencies import get_db_session

router = APIRouter(tags=["Public SSR"])

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))


async def _render_catalog_page(
    request: Request,
    db: AsyncSession,
    q: str | None = None,
    difficulty: str | None = None,
) -> HTMLResponse:
    total_courses = int((await db.execute(select(func.count(Course.id)))).scalar() or 0)
    total_concepts = int((await db.execute(select(func.count(Concept.id)))).scalar() or 0)
    total_exercises = int((await db.execute(select(func.count(Exercise.id)))).scalar() or 0)

    courses = list((await db.execute(select(Course).order_by(Course.title.asc()).limit(12))).scalars().all())

    ex_stmt = (
        select(Exercise)
        .outerjoin(Lesson, Exercise.lesson_id == Lesson.id)
        .outerjoin(Concept, Lesson.concept_id == Concept.id)
        .options(selectinload(Exercise.lesson).selectinload(Lesson.concept))
    )
    if difficulty:
        ex_stmt = ex_stmt.where(func.lower(Exercise.difficulty) == difficulty.strip().lower())
    if q:
        term = f"%{q.strip()}%"
        ex_stmt = ex_stmt.where(
            or_(
                Exercise.title.ilike(term),
                Exercise.instructions.ilike(term),
                Concept.name.ilike(term),
            )
        )
    ex_stmt = ex_stmt.order_by(Exercise.title.asc()).limit(30)
    raw_exercises = list((await db.execute(ex_stmt)).scalars().all())

    exercises = [
        {
            "id": ex.id,
            "title": ex.title,
            "difficulty": ex.difficulty,
            "instructions": ex.instructions,
            "company_tags": ex.company_tags,
            "concept_name": ex.lesson.concept.name if ex.lesson and ex.lesson.concept else "General",
        }
        for ex in raw_exercises
    ]

    response = templates.TemplateResponse(
        request=request,
        name="catalog.html",
        context={
            "total_courses": total_courses,
            "total_concepts": total_concepts,
            "total_exercises": total_exercises,
            "courses": courses,
            "exercises": exercises,
            "search_query": q or "",
            "selected_difficulty": (difficulty or "").lower(),
            "rendered_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        },
    )
    response.headers["X-Render-Mode"] = "server-side-jinja2"
    return response


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
async def ssr_landing(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    q: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
) -> HTMLResponse:
    """Server-side rendered public landing and curriculum catalogue."""
    return await _render_catalog_page(request, db, q=q, difficulty=difficulty)


@router.get("/catalog", response_class=HTMLResponse)
async def ssr_catalog(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    q: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
) -> HTMLResponse:
    """Server-side rendered public course and problem catalogue."""
    return await _render_catalog_page(request, db, q=q, difficulty=difficulty)
