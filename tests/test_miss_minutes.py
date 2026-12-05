"""Miss Minutes must preserve tutor boundaries and real execution semantics."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from scripts.seed_miss_minutes import CASES, EXERCISE_ID, seed
from src.api.v1.tutor import TutorClientMessage, TutorConnectionManager
from src.core.security.jwt import create_access_token
from src.domain.auth.models import User
from src.domain.learning.models import Exercise
from src.domain.learning.models import TutorSession
from src.infrastructure.agents.tutor_service import TutorService
from src.infrastructure.ai.structured_output import SocraticCoachingOutput
from src.infrastructure.database.session import AsyncSessionFactory
from src.modules.learning.walkthrough_context import FruitLearningContext

CONTEXT = {
    "lesson": "fruit_into_baskets", "intent": "hint", "fruits": [1, 2, 1, 3, 2, 2],
    "left": 0, "right": 3, "action": "expand",
}


def test_learning_context_rejects_invalid_and_execution_shaped_data() -> None:
    """Unbounded or impossible UI input is not forwarded as coaching context."""
    changes = [
        {"right": 6}, {"left": 5}, {"fruits": [1] * 33}, {"left": True},
        {"fruits": ["1"]}, {"fruits": [1_000_001]}, {"reflection": "x" * 1201},
        {"intent": "run_arbitrary_code"}, {"execution_result": {"passed": True}},
    ]
    for change in changes:
        with pytest.raises(ValidationError):
            FruitLearningContext.model_validate({**CONTEXT, **change})


def test_empty_walkthrough_context_is_valid_and_labelled_as_student_reported() -> None:
    """An empty input is a lesson example rather than an executed test result."""
    context = FruitLearningContext.model_validate({**CONTEXT, "fruits": [], "right": -1, "action": "finish"})
    assert "not code execution" in context.student_query()
    assert json.loads(context.student_query().split("\n", 1)[1])["fruits"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["socratic_guide", "code_auditor"])
async def test_walkthrough_refuses_mock_coaching_without_generating_a_success(action: str) -> None:
    """The regular test mock provider must not masquerade as real lesson coaching."""
    ws = SimpleNamespace(send_json=AsyncMock())
    message = TutorClientMessage(action=action, structured=True, require_live=True, learning_context=CONTEXT)
    with patch("src.api.v1.tutor.tutor_service.socratic_guide_structured", new_callable=AsyncMock) as generate:
        await TutorConnectionManager().process_message(ws, message, "student")
        generate.assert_not_awaited()
    event = ws.send_json.await_args_list[0].args[0]
    assert event["code"] == "AI_COACH_UNAVAILABLE"
    assert "walkthrough remains usable" in event["error"].lower()


@pytest.mark.asyncio
async def test_learning_query_uses_existing_structured_service_without_fabricated_execution() -> None:
    """Contextual hints keep the editor code and the authenticated session owner."""
    ws = SimpleNamespace(send_json=AsyncMock())
    message = TutorClientMessage(
        action="socratic_guide", code="def totalFruit(fruits): pass", structured=True,
        session_id=str(uuid4()), learning_context=CONTEXT,
    )
    coaching = SocraticCoachingOutput(
        observation="Three fruit types are in your window.",
        key_question="Which edge must move to restore the invariant?",
        hint="Consider the frequency of the leftmost fruit.",
    )
    with (
        patch("src.api.v1.tutor.tutor_service.gateway.default_provider_name", "nim"),
        patch("src.api.v1.tutor.settings.nim_api_key", "configured-test-key"),
        patch("src.api.v1.tutor.tutor_service.socratic_guide_structured", new_callable=AsyncMock,
              return_value=(coaching, [])) as generate,
    ):
        await TutorConnectionManager().process_message(ws, message, "student")
        kwargs = generate.await_args.kwargs
        assert kwargs["user_id"] == "student"
        assert kwargs["code"] == message.code
        assert kwargs["execution_result"] is None
        assert "not code execution" in kwargs["learning_query"]
        assert ws.send_json.await_args_list[1].args[0]["event"] == "structured_coaching"


@pytest.mark.asyncio
async def test_additive_seed_and_owned_session_preserve_exercise_continuity() -> None:
    """Repeat seeding preserves curriculum, and saved sessions identify the exercise."""
    assert await seed() == EXERCISE_ID
    assert await seed() == EXERCISE_ID
    service = TutorService()
    async with AsyncSessionFactory() as db:
        assert await db.scalar(select(func.count()).select_from(Exercise)) == 1
        exercise = await db.get(Exercise, EXERCISE_ID)
        assert exercise.test_cases_json == CASES
        student = User(email="minutes@example.test", hashed_password="test-only")
        db.add(student)
        await db.commit()
        session = await service.get_or_create_session(db, str(uuid4()), student.id, exercise_id=EXERCISE_ID)
        assert session.exercise_id == EXERCISE_ID
        assert (await service.get_or_create_session(db, session.id, student.id)).id == session.id
        with pytest.raises(PermissionError):
            await service.get_or_create_session(db, session.id, "another-student")


@pytest.mark.asyncio
async def test_explanation_query_is_guarded_persisted_and_restored_by_exercise(client) -> None:
    """The actual service and authenticated history endpoint share the lesson context."""
    await seed()
    async with AsyncSessionFactory() as db:
        student = User(email="reflection@example.test", hashed_password="test-only")
        db.add(student)
        await db.commit()
        user_id = student.id
    session_id = str(uuid4())
    query = FruitLearningContext.model_validate({
        **CONTEXT, "intent": "explanation_check", "reflection": "Each pointer moves forward at most n times.",
    }).student_query()
    service = TutorService()
    response = SimpleNamespace(content=json.dumps({
        "observation": "Your pointer argument explains the linear bound.",
        "key_question": "Why might one removal fail to remove a fruit type?",
        "hint": "Think about repeated types near the left boundary.",
    }))
    with (
        patch("src.infrastructure.agents.tutor_service.rag_retriever.retrieve", new_callable=AsyncMock,
              return_value=[]),
        patch.object(service.gateway, "generate", new_callable=AsyncMock, return_value=response) as generate,
    ):
        await service.socratic_guide_structured(
            session_id, user_id, "def totalFruit(fruits): pass",
            context={"exercise_id": EXERCISE_ID}, learning_query=query,
        )
        messages = generate.await_args.kwargs["messages"]
        assert "Each pointer moves" not in messages[0].content
        assert "Each pointer moves" in messages[1].content
        assert "<student_question>" in messages[1].content
        assert "<execution_feedback>" not in messages[1].content
    async with AsyncSessionFactory() as db:
        session = await db.get(TutorSession, session_id)
        saved = json.loads(session.messages_json)
        assert saved[0]["content"] == query
        assert saved[1]["role"] == "assistant"
    result = await client.get(
        f"/api/v1/ai/tutor-sessions/latest?exercise_id={EXERCISE_ID}",
        headers={"Authorization": f"Bearer {create_access_token(user_id)}"},
    )
    assert result.status_code == 200
    assert result.json()["session_id"] == session_id
    assert result.json()["exercise_id"] == EXERCISE_ID
