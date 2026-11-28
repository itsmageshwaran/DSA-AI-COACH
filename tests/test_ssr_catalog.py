"""Tests verifying genuine Server-Side Rendering (SSR) of the public catalogue from live DB data."""

from __future__ import annotations

import pytest
from fastapi import status
from httpx import AsyncClient

from src.domain.learning.models import Concept, Course, Exercise, Lesson, Module
from src.infrastructure.database.session import AsyncSessionFactory


@pytest.mark.anyio()
async def test_ssr_catalog_renders_live_db_content_in_html(client: AsyncClient) -> None:
    """Verify GET /catalog and GET / return server-rendered HTML reflecting live DB records."""
    async with AsyncSessionFactory() as session:
        course = Course(title="SSR Graph Mastery", description="Live server-rendered course card")
        session.add(course)
        await session.flush()

        mod = Module(title="Graphs", course_id=course.id, order=1)
        concept = Concept(name="Breadth First Search", description="Level order traversal")
        session.add_all([mod, concept])
        await session.flush()

        lesson = Lesson(title="BFS Intro", content="Queue traversal", module_id=mod.id, concept_id=concept.id)
        session.add(lesson)
        await session.flush()

        ex = Exercise(
            title="SSR Shortest Grid Path",
            instructions="Find the shortest path in a binary matrix using BFS.",
            difficulty="medium",
            lesson_id=lesson.id,
        )
        session.add(ex)
        await session.commit()

    res = await client.get("/catalog")
    assert res.status_code == status.HTTP_200_OK
    assert "text/html" in res.headers["content-type"]
    assert res.headers.get("X-Render-Mode") == "server-side-jinja2"
    html = res.text
    assert "SSR Graph Mastery" in html
    assert "SSR Shortest Grid Path" in html
    assert "Breadth First Search" in html

    # Filter query works server-side too
    filtered = await client.get("/catalog?difficulty=hard")
    assert filtered.status_code == status.HTTP_200_OK
    assert "SSR Shortest Grid Path" not in filtered.text

    # Root / also serves SSR landing
    root_res = await client.get("/")
    assert root_res.status_code == status.HTTP_200_OK
    assert "SSR Graph Mastery" in root_res.text
