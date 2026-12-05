"""Add the first Miss Minutes exercise without replacing existing curriculum or drafts.

Run after normal database initialization: python -m scripts.seed_miss_minutes
"""

from __future__ import annotations

import asyncio
import json

from sqlalchemy import select

from src.domain.learning.models import Concept, Course, Exercise, Lesson, Module
from src.infrastructure.database.session import AsyncSessionFactory

EXERCISE_ID = "ex_fruit_into_baskets"
CASES = [
    {"input": {"fruits": [1, 2, 1, 3, 2, 2]}, "expected": 3},
    {"input": {"fruits": [3, 3, 3, 1, 2, 1, 1, 2]}, "expected": 5},
    {"input": {"fruits": [2, 2, 2, 2]}, "expected": 4},
    {"input": {"fruits": [1]}, "expected": 1},
    {"input": {"fruits": []}, "expected": 0},
]


async def seed() -> str:
    """Insert once; never overwrite an existing exercise or remove data."""
    async with AsyncSessionFactory() as session:
        existing = await session.scalar(select(Exercise).where(Exercise.title == "Fruit Into Baskets"))
        if existing:
            print(f"Existing exercise preserved: /workspace/{existing.id}")
            return existing.id
        concept = await session.scalar(select(Concept).where(Concept.name == "Sliding Window"))
        if concept is None:
            concept = Concept(name="Sliding Window", description="Maintain a contiguous valid range with two pointers.")
            session.add(concept)
        # A small dedicated module avoids modifying the order of existing lessons.
        course = Course(title="Miss Minutes: Guided Practice", description="Interactive algorithm learning sessions.")
        session.add(course)
        await session.flush()
        module = Module(title="Sliding Windows", course_id=course.id)
        session.add(module)
        await session.flush()
        lesson = Lesson(
            title="Two baskets, one moving window",
            content="Predict, inspect and explain the at-most-two-types sliding-window invariant.",
            module_id=module.id,
            concept_id=concept.id,
        )
        session.add(lesson)
        await session.flush()
        session.add(Exercise(
            id=EXERCISE_ID,
            title="Fruit Into Baskets",
            lesson_id=lesson.id,
            difficulty="medium",
            difficulty_tier="Intermediate",
            required_concept="Sliding Window",
            instructions=(
                "Given fruits, where fruits[i] identifies the fruit type on tree i, return the longest "
                "continuous row containing at most two fruit types. Each basket holds one type with no "
                "quantity limit. Return 0 for an empty array.\n\n"
                "Example 1:\nInput: fruits = [1,2,1,3,2,2]\nOutput: 3\n\n"
                "Example 2:\nInput: fruits = [3,3,3,1,2,1,1,2]\nOutput: 5\n\n"
                "Use Guided walkthrough to explore the algorithm. Run and Submit test your editor code separately."
            ),
            starter_code=(
                "def totalFruit(fruits: list[int]) -> int:\n"
                "    # Find the longest valid continuous row.\n    pass\n"
            ),
            entrypoint="totalFruit",
            test_cases_json=CASES,
            hints_json=json.dumps([
                "What information determines whether a continuous row fits into two baskets?",
                "Track counts, not just a set: removing one fruit may leave that type in the window.",
                "Move left while more than two types remain, deleting counts when they reach zero.",
                "Measure right - left + 1 only after restoring the invariant.",
            ]),
        ))
        await session.commit()
        print(f"Added exercise: /workspace/{EXERCISE_ID}")
        return EXERCISE_ID


if __name__ == "__main__":
    asyncio.run(seed())
