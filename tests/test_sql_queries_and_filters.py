"""Tests for SQL JOINs, predicate filtering, ordering, and GROUP BY aggregations."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from src.domain.learning.models import Concept, Course, Exercise, Lesson, Module
from src.infrastructure.database.session import AsyncSessionFactory


@pytest.mark.anyio
async def test_sql_joins_filtering_and_sorting(auth_client: AsyncClient) -> None:
    """Verify GET /api/v1/exercises executes SQL JOINs across Exercise, Lesson, and Concept."""
    async with AsyncSessionFactory() as session:
        course = Course(title="SQL Mastery Course", description="Testing SQL operations")
        session.add(course)
        await session.commit()
        await session.refresh(course)

        module = Module(title="Data Structures", course_id=course.id)
        session.add(module)
        await session.commit()
        await session.refresh(module)

        concept_arrays = Concept(name="Arrays & Hashing", description="Array fundamentals")
        concept_graphs = Concept(name="Graph Theory", description="Graph traversals")
        session.add_all([concept_arrays, concept_graphs])
        await session.commit()
        await session.refresh(concept_arrays)
        await session.refresh(concept_graphs)

        lesson_arr = Lesson(title="Two Pointers Lesson", content="Two pointers", module_id=module.id, concept_id=concept_arrays.id)
        lesson_graph = Lesson(title="BFS Lesson", content="BFS queue", module_id=module.id, concept_id=concept_graphs.id)
        # Lesson without an assigned concept (tests outerjoin preservation)
        lesson_general = Lesson(title="General Practice Lesson", content="Ad-hoc practice", module_id=module.id, concept_id=None)
        session.add_all([lesson_arr, lesson_graph, lesson_general])
        await session.commit()
        await session.refresh(lesson_arr)
        await session.refresh(lesson_graph)
        await session.refresh(lesson_general)

        ex1 = Exercise(
            title="A_Easy_Array_Problem",
            instructions="Solve array problem",
            difficulty="easy",
            company_tags="Google · Meta",
            lesson_id=lesson_arr.id,
        )
        ex2 = Exercise(
            title="B_Hard_Array_Problem",
            instructions="Hard array challenge",
            difficulty="hard",
            company_tags="Amazon",
            lesson_id=lesson_arr.id,
        )
        ex3 = Exercise(
            title="C_Medium_Graph_Problem",
            instructions="Find shortest path in maze",
            difficulty="medium",
            company_tags="Meta · Microsoft",
            lesson_id=lesson_graph.id,
        )
        # Exercise attached to lesson without a concept
        ex4 = Exercise(
            title="D_General_Problem",
            instructions="Problem with no concept attached",
            difficulty="easy",
            company_tags="Apple",
            lesson_id=lesson_general.id,
        )
        session.add_all([ex1, ex2, ex3, ex4])
        await session.commit()

    # 1. Test filtering by difficulty
    resp_diff = await auth_client.get("/api/v1/exercises?difficulty=easy")
    assert resp_diff.status_code == 200
    data_diff = resp_diff.json()
    assert all(e["difficulty"].lower() == "easy" for e in data_diff)
    assert any(e["title"] == "A_Easy_Array_Problem" for e in data_diff)
    assert not any(e["title"] == "B_Hard_Array_Problem" for e in data_diff)

    # 2. Test filtering by concept name (requires SQL JOIN to Lesson and Concept)
    resp_concept = await auth_client.get("/api/v1/exercises?concept_name=Graph%20Theory")
    assert resp_concept.status_code == 200
    data_concept = resp_concept.json()
    assert len(data_concept) == 1
    assert data_concept[0]["title"] == "C_Medium_Graph_Problem"
    assert data_concept[0]["concept_name"] == "Graph Theory"

    # 3. Test keyword search
    resp_search = await auth_client.get("/api/v1/exercises?search=maze")
    assert resp_search.status_code == 200
    data_search = resp_search.json()
    assert len(data_search) == 1
    assert data_search[0]["title"] == "C_Medium_Graph_Problem"

    # 4. Test ordering desc and outerjoin preservation
    resp_order = await auth_client.get("/api/v1/exercises?sort_by=title&order=desc")
    assert resp_order.status_code == 200
    titles = [e["title"] for e in resp_order.json()]
    assert titles == sorted(titles, reverse=True)
    assert "D_General_Problem" in titles


@pytest.mark.anyio
async def test_sql_grouping_by_concept(auth_client: AsyncClient) -> None:
    """Verify GET /api/v1/exercises/summary/by-concept demonstrates SQL GROUP BY and aggregates."""
    resp = await auth_client.get("/api/v1/exercises/summary/by-concept")
    assert resp.status_code == 200
    summary = resp.json()

    assert isinstance(summary, list)
    if summary:
        first = summary[0]
        assert "concept_name" in first
        assert "concept_id" in first
        assert "total_exercises" in first
        assert "easy_count" in first
        assert "medium_count" in first
        assert "hard_count" in first
        assert first["total_exercises"] >= (first["easy_count"] + first["medium_count"] + first["hard_count"])
