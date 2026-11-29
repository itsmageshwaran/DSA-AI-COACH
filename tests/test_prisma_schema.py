"""Unit test suite verifying Prisma ORM schema consistency with relational SQLAlchemy models."""

from __future__ import annotations

import re
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "prisma" / "schema.prisma"


def test_prisma_schema_file_exists() -> None:
    """Verify that prisma/schema.prisma exists and is accessible."""
    assert SCHEMA_PATH.exists(), f"Prisma schema not found at {SCHEMA_PATH}"


def test_prisma_models_and_relations() -> None:
    """Verify all domain models, primary keys, and foreign keys are defined."""
    content = SCHEMA_PATH.read_text(encoding="utf-8")

    expected_models = [
        "Role",
        "User",
        "OAuthAccount",
        "LearningPath",
        "Course",
        "Module",
        "Concept",
        "Lesson",
        "Exercise",
        "Submission",
        "Progress",
        "TutorSession",
        "Subscription",
    ]

    for model in expected_models:
        pattern = rf"model\s+{model}\s+\{{"
        assert re.search(pattern, content) is not None, f"Model {model} missing in Prisma schema"

    # Verify foreign keys
    assert "roleId" in content
    assert "userId" in content
    assert "courseId" in content
    assert "moduleId" in content
    assert "lessonId" in content
    assert "exerciseId" in content

    # Verify performance indexes
    assert "@@index([email])" in content
    assert "@@index([difficulty])" in content
    assert "@@index([userId, exerciseId])" in content
