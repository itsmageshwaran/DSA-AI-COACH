import pytest
from sqlalchemy import select
from datetime import datetime, timezone

from src.infrastructure.database.unit_of_work import UnitOfWork
from src.infrastructure.database.models import Base
from src.infrastructure.database.engine import engine
from src.domain.learning.models import Progress, Lesson, Concept, Exercise, Submission, LearningPath, Course, Module
from src.modules.learning.service import update_progress
from src.domain.auth.models import User

@pytest.fixture(autouse=True)
async def prepare_database() -> None:
    """Drop and recreate tables before each API test."""
    async with engine.begin() as conn:
        try:
            await conn.run_sync(Base.metadata.drop_all)
        except Exception:
            pass
        await conn.run_sync(Base.metadata.create_all)

async def create_test_data(suffix=""):
    async with UnitOfWork() as uow:
        user = User(
            id=f"test_user_verif_{suffix}",
            email=f"verif{suffix}@test.com",
            hashed_password="hash",
            is_active=True
        )
        uow.session.add(user)
        
        concept = Concept(
            id=f"test_concept_{suffix}",
            name=f"Test Concept {suffix}",
            description="Concept"
        )
        uow.session.add(concept)
        
        lp = LearningPath(id=f"lp_{suffix}", title="Algo Path")
        uow.session.add(lp)
        course = Course(id=f"course_{suffix}", title="Sorting", learning_path_id=lp.id)
        uow.session.add(course)
        module = Module(id=f"module_{suffix}", title="Quick Sort", course_id=course.id)
        uow.session.add(module)
        
        lesson = Lesson(
            id=f"test_lesson_verif_{suffix}",
            concept_id=concept.id,
            module_id=module.id,
            title="Test Lesson",
            content="Test Content",
            order=1
        )
        uow.session.add(lesson)
        await uow.commit()
        return user, lesson

@pytest.mark.anyio
async def test_internal_score_100_then_external_confirmation():
    """Scenario 1: Internal score 100 followed by external confirmation (should preserve 100)."""
    user, lesson = await create_test_data("1")
    async with UnitOfWork() as uow:
        # Step 1: Internal
        await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=100.0, verification_type="INTERNAL_EXECUTION"
        )
        
        # Step 2: External confirmation
        p2 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=20.0, verification_type="USER_CONFIRMED_COMPLETION", source_platform="leetcode"
        )
        
        assert p2.verification_type == "INTERNAL_EXECUTION"
        assert p2.score == 100.0

@pytest.mark.anyio
async def test_internal_score_80_then_external_confirmation():
    """Scenario 2: Internal score 80 followed by external confirmation (should preserve 80)."""
    user, lesson = await create_test_data("2")
    
    async with UnitOfWork() as uow:
        # Step 1: Internal 80
        await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=80.0, verification_type="INTERNAL_EXECUTION"
        )
        
        # Step 2: External confirmation
        p2 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=20.0, verification_type="USER_CONFIRMED_COMPLETION", source_platform="leetcode"
        )
        
        assert p2.verification_type == "INTERNAL_EXECUTION"
        assert p2.score == 80.0

@pytest.mark.anyio
async def test_external_confirmation_then_internal_score_100():
    """Scenario 3: External confirmation followed by internal score 100 (should upgrade to 100)."""
    user, lesson = await create_test_data("3")
    
    async with UnitOfWork() as uow:
        # Step 1: External
        await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=20.0, verification_type="USER_CONFIRMED_COMPLETION", source_platform="leetcode"
        )
        
        # Step 2: Internal 100
        p2 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=100.0, verification_type="INTERNAL_EXECUTION"
        )
        
        assert p2.verification_type == "INTERNAL_EXECUTION"
        assert p2.score == 100.0

@pytest.mark.anyio
async def test_repeated_external_confirmation():
    """Scenario 4: Repeated external confirmation."""
    user, lesson = await create_test_data("4")
    
    async with UnitOfWork() as uow:
        p1 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=20.0, verification_type="USER_CONFIRMED_COMPLETION"
        )
        p2 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=20.0, verification_type="USER_CONFIRMED_COMPLETION"
        )
        assert p2.score == 20.0
        assert p2.verification_type == "USER_CONFIRMED_COMPLETION"

@pytest.mark.anyio
async def test_repeated_internal_submission():
    """Scenario 5: Repeated internal submission."""
    user, lesson = await create_test_data("5")
    
    async with UnitOfWork() as uow:
        p1 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=80.0, verification_type="INTERNAL_EXECUTION"
        )
        p2 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=100.0, verification_type="INTERNAL_EXECUTION"
        )
        assert p2.score == 100.0
        assert p2.verification_type == "INTERNAL_EXECUTION"

@pytest.mark.anyio
async def test_lower_quality_evidence_arriving_after_stronger_evidence():
    """Scenario 6: Lower-quality evidence arriving after stronger evidence."""
    user, lesson = await create_test_data("6")
    
    async with UnitOfWork() as uow:
        await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=100.0, verification_type="AUTHORIZED_EXTERNAL_VERIFICATION", source_platform="oauth_provider"
        )
        p2 = await update_progress(
            uow, user_id=user.id, lesson_id=lesson.id,
            completed=True, score=20.0, verification_type="USER_CONFIRMED_COMPLETION"
        )
        assert p2.score == 100.0
        assert p2.verification_type == "AUTHORIZED_EXTERNAL_VERIFICATION"
        assert p2.source_platform == "oauth_provider"

@pytest.mark.anyio
async def test_two_different_users_completing_same_problem():
    """Scenario 7: Two different users completing the same problem."""
    u1, lesson = await create_test_data("7")
    
    async with UnitOfWork() as uow:
        u2 = User(id="u2", email="u2@test.com", hashed_password="h", is_active=True)
        uow.session.add(u2)
        await uow.commit()

    async with UnitOfWork() as uow:
        p1 = await update_progress(uow, user_id=u1.id, lesson_id=lesson.id, completed=True, score=100.0, verification_type="INTERNAL_EXECUTION")
        p2 = await update_progress(uow, user_id=u2.id, lesson_id=lesson.id, completed=True, score=20.0, verification_type="USER_CONFIRMED_COMPLETION")
        
        assert p1.score == 100.0
        assert p1.verification_type == "INTERNAL_EXECUTION"
        assert p2.score == 20.0
        assert p2.verification_type == "USER_CONFIRMED_COMPLETION"

@pytest.mark.anyio
async def test_duplicate_xp_and_achievement_prevention():
    """Scenario 8: Duplicate XP and achievement prevention."""
    from src.modules.learning.service import submit_external_completion, submit_exercise
    
    user, lesson = await create_test_data("8")
    
    async with UnitOfWork() as uow:
        exercise = Exercise(
            id="test_ex_dup",
            lesson_id=lesson.id,
            title="Duplicate Test",
            instructions="do it",
            starter_code="pass",
            difficulty="easy"
        )
        uow.session.add(exercise)
        await uow.commit()
    
    async with UnitOfWork() as uow:
        r1 = await submit_external_completion(uow, user.id, "test_ex_dup", "leetcode")
        assert r1["submission"].verification_type == "USER_CONFIRMED_COMPLETION"
        
        # Second call should just return existing submission
        r2 = await submit_external_completion(uow, user.id, "test_ex_dup", "leetcode")
        assert r2["submission"].id == r1["submission"].id
        assert len(r2["new_achievements"]) == 0
        
        from unittest.mock import patch
        
        # Now submit internally, which gives new submission and higher score
        with patch('src.modules.learning.service._evaluate_submission', return_value=("passed", "OK", "INTERNAL_EXECUTION")):
            r3 = await submit_exercise(uow, user.id, "test_ex_dup", "code", "INTERNAL_EXECUTION")
        assert r3["submission"].id != r1["submission"].id
        assert r3["submission"].verification_type == "INTERNAL_EXECUTION"
        
        # Check that progress is strictly 100
        result = await uow.session.execute(select(Progress).where(Progress.user_id == user.id, Progress.lesson_id == lesson.id))
        prog = result.scalars().first()
        assert prog.score == 100.0
        assert prog.verification_type == "INTERNAL_EXECUTION"

@pytest.mark.anyio
async def test_empty_code_cannot_pass():
    """Prove that empty code fails and doesn't award XP."""
    from src.modules.learning.service import submit_exercise
    user, lesson = await create_test_data("empty_test")
    
    async with UnitOfWork() as uow:
        exercise = Exercise(
            id="test_empty",
            lesson_id=lesson.id,
            title="Empty Test",
            instructions="do it",
            starter_code="",
            difficulty="easy"
        )
        uow.session.add(exercise)
        await uow.commit()

    async with UnitOfWork() as uow:
        result = await submit_exercise(uow, user.id, "test_empty", "   ", "INTERNAL_EXECUTION")
        assert result["submission"].status == "failed"
        assert result["submission"].verification_type == "UNVERIFIED"
        assert "Code submission cannot be empty." in result["submission"].feedback
        assert len(result["new_achievements"]) == 0
        
        # Verify progress wasn't created/updated
        p_result = await uow.session.execute(select(Progress).where(Progress.user_id == user.id))
        assert p_result.scalars().first() is None


@pytest.mark.anyio
async def test_non_empty_code_cannot_pass_without_execution():
    """Prove that non-empty code fails closed when no sandbox exists."""
    from src.modules.learning.service import submit_exercise
    user, lesson = await create_test_data("sandbox_test")
    
    async with UnitOfWork() as uow:
        exercise = Exercise(
            id="test_sandbox",
            lesson_id=lesson.id,
            title="Sandbox Test",
            instructions="do it",
            starter_code="pass",
            difficulty="easy"
        )
        uow.session.add(exercise)
        await uow.commit()

    async with UnitOfWork() as uow:
        result = await submit_exercise(uow, user.id, "test_sandbox", "print('hello')", "INTERNAL_EXECUTION")
        assert result["submission"].status == "failed"
        assert result["submission"].verification_type == "UNVERIFIED"
        assert "Execution evaluation unavailable" in result["submission"].feedback
        
        # Verify progress wasn't created
        p_result = await uow.session.execute(select(Progress).where(Progress.user_id == user.id))
        assert p_result.scalars().first() is None


@pytest.mark.anyio
async def test_achievement_unique_counting():
    """Prove achievements count unique exercises, not raw submissions."""
    from src.modules.learning.achievement_service import AchievementService
    from src.domain.learning.models import Achievement, Submission
    user, lesson = await create_test_data("ach_test")
    
    async with UnitOfWork() as uow:
        # Create an achievement for 5 problems
        ach = Achievement(id="ach_5", type="PROBLEM_SOLVER_5", title="5 Problems", description="Solved 5", icon="")
        uow.session.add(ach)
        
        # Add 5 passing submissions but for the same exercise!
        for i in range(5):
            sub = Submission(
                user_id=user.id,
                exercise_id="ex1",
                code="pass",
                status="passed",
                verification_type="INTERNAL_EXECUTION"
            )
            uow.session.add(sub)
        
        await uow.commit()
    
    async with UnitOfWork() as uow:
        new_achs = await AchievementService.evaluate_achievements(uow, user.id)
        # Should not unlock since it's only 1 unique exercise
        assert len(new_achs) == 0
