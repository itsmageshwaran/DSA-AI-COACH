"""Business services for Learning Domain operations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TypedDict

from fastapi import HTTPException, status
from sqlalchemy import select

from src.domain.learning.models import (
    Enrollment,
    Lesson,
    Progress,
    Submission,
)
from src.infrastructure.database.unit_of_work import UnitOfWork
from src.infrastructure.repositories.learning_repository import (
    ConceptRepository,
    EnrollmentRepository,
    ExerciseRepository,
    LearningPathRepository,
    LessonRepository,
    ProgressRepository,
    SubmissionRepository,
)
from src.modules.learning.achievement_service import UnlockedAchievement
from src.modules.learning.schemas import ConceptMasteryResponse, ProgressSummaryResponse


class ExerciseSubmissionOutcome(TypedDict):
    """Result returned when persisting a learning exercise submission."""

    submission: Submission
    new_achievements: list[UnlockedAchievement]


async def enroll_user_in_path(uow: UnitOfWork, user_id: str, learning_path_id: str) -> Enrollment:
    """Enroll a user into a learning path."""
    path_repo = LearningPathRepository(uow.session)
    path = await path_repo.get_by_id(learning_path_id)
    if not path or not path.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learning path not found or unavailable",
        )

    enrollment_repo = EnrollmentRepository(uow.session)
    existing = await enrollment_repo.get_by_user_and_path(user_id, learning_path_id)
    if existing:
        return existing

    enrollment = Enrollment(user_id=user_id, learning_path_id=learning_path_id, completed=False)
    created = await enrollment_repo.create(enrollment)
    await uow.commit()
    return created


async def complete_lesson(uow: UnitOfWork, user_id: str, lesson_id: str, score: float | None = None) -> Progress:
    """Mark a lesson as completed for a user."""
    return await update_progress(uow, user_id=user_id, lesson_id=lesson_id, completed=True, score=score)


async def update_progress(
    uow: UnitOfWork, 
    user_id: str, 
    lesson_id: str, 
    completed: bool, 
    score: float | None = None,
    verification_type: str = "INTERNAL_EXECUTION",
    source_platform: str | None = None
) -> Progress:
    """Create or update user progress for a lesson."""
    lesson_repo = LessonRepository(uow.session)
    lesson = await lesson_repo.get_by_id(lesson_id)
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    progress_repo = ProgressRepository(uow.session)
    record = await progress_repo.get_by_user_and_lesson(user_id, lesson_id)
    now = datetime.now(timezone.utc)

    VERIFICATION_PRIORITY = {
        "USER_CONFIRMED_COMPLETION": 1,
        "AUTHORIZED_EXTERNAL_VERIFICATION": 2,
        "INTERNAL_EXECUTION": 3
    }

    from sqlalchemy.exc import IntegrityError

    if record:
        record.completed = completed
        
        if completed and not record.completed_at:
            record.completed_at = now
            
        existing_priority = VERIFICATION_PRIORITY.get(record.verification_type, 0) if record.verification_type else 0
        new_priority = VERIFICATION_PRIORITY.get(verification_type, 0)

        if new_priority > existing_priority:
            record.verification_type = verification_type
            record.source_platform = source_platform
            if score is not None:
                record.score = score
        elif new_priority == existing_priority:
            if score is not None and (record.score is None or score > record.score):
                record.score = score
        else:
            if record.score is None and score is not None:
                record.score = score

        await uow.commit()
        return record

    # Attempt to insert, catching concurrent insertions
    new_record = Progress(
        user_id=user_id,
        lesson_id=lesson_id,
        completed=completed,
        score=score,
        completed_at=now if completed else None,
        verification_type=verification_type,
        source_platform=source_platform
    )
    
    try:
        created = await progress_repo.create(new_record)
        await uow.commit()
        return created
    except IntegrityError:
        # A concurrent request created the record first.
        # Rollback the failed transaction and recursively retry to update the existing record.
        await uow.rollback()
        return await update_progress(
            uow, user_id, lesson_id, completed, score, verification_type, source_platform
        )


async def _evaluate_submission(code: str, requested_verification_type: str) -> tuple[str, str, str | None]:
    """
    Mockable evaluation boundary.
    In production, this should invoke the secure Python sandbox.
    Returns: (status, feedback, actual_verification_type)
    """
    if not code.strip():
        return "failed", "Code submission cannot be empty.", None
    
    # FAIL CLOSED: No genuine sandbox implementation currently exists.
    # Return a clear evaluation-unavailable response and strip verification.
    return "failed", "Execution evaluation unavailable. Submission recorded but not verified.", None

async def submit_exercise(
    uow: UnitOfWork, 
    user_id: str, 
    exercise_id: str, 
    code: str, 
    verification_type: str = "INTERNAL_EXECUTION",
    source_platform: str | None = None
) -> ExerciseSubmissionOutcome:
    """Submit code for an exercise and evaluate simple correctness criteria."""
    exercise_repo = ExerciseRepository(uow.session)
    exercise = await exercise_repo.get_by_id(exercise_id)
    if not exercise:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found")

    # External completions do not require sandbox execution
    actual_verification_type: str | None = None
    if verification_type in ["USER_CONFIRMED_COMPLETION", "AUTHORIZED_EXTERNAL_VERIFICATION"]:
        sub_status = "passed"
        feedback = f"Externally verified via {source_platform or 'unknown source'}."
        actual_verification_type = verification_type
    else:
        # Pass the code to the evaluation boundary for INTERNAL_EXECUTION
        sub_status, feedback, actual_verification_type = await _evaluate_submission(code, verification_type)
    
    # If the internal submission did not genuinely pass, do not assign the requested verification type
    if sub_status != "passed":
        verification_type = "UNVERIFIED"

    submission = Submission(
        user_id=user_id,
        exercise_id=exercise_id,
        code=code,
        status=sub_status,
        feedback=feedback,
        verification_type=verification_type,
        source_platform=source_platform
    )
    submission_repo = SubmissionRepository(uow.session)
    created = await submission_repo.create(submission)
    
    new_achievements: list[UnlockedAchievement] = []
    if sub_status == "passed":
        # Automatically mark associated lesson completed
        # Score is 100 for INTERNAL_EXECUTION, 20 for USER_CONFIRMED_COMPLETION
        score = 100.0 if verification_type in ["INTERNAL_EXECUTION", "AUTHORIZED_EXTERNAL_VERIFICATION"] else 20.0
        
        await update_progress(
            uow, 
            user_id=user_id, 
            lesson_id=exercise.lesson_id, 
            completed=True, 
            score=score,
            verification_type=verification_type,
            source_platform=source_platform
        )
        
        # Evaluate achievements ONLY for highly verified executions
        if verification_type in ["INTERNAL_EXECUTION", "AUTHORIZED_EXTERNAL_VERIFICATION"]:
            from src.modules.learning.achievement_service import AchievementService
            new_achievements = await AchievementService.evaluate_achievements(uow, user_id)

    await uow.commit()
    return {
        "submission": created,
        "new_achievements": new_achievements
    }


async def submit_external_completion(
    uow: UnitOfWork, 
    user_id: str, 
    exercise_id: str, 
    source_platform: str
) -> ExerciseSubmissionOutcome:
    """Record an external user-confirmed completion without running sandboxed tests."""
    exercise_repo = ExerciseRepository(uow.session)
    exercise = await exercise_repo.get_by_id(exercise_id)
    if not exercise:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found")

    # Prevent duplicate confirmations if they already have one for this exercise
    # We can check existing submissions
    result = await uow.session.execute(
        select(Submission).where(
            Submission.user_id == user_id, 
            Submission.exercise_id == exercise_id,
            Submission.verification_type == "USER_CONFIRMED_COMPLETION",
            Submission.source_platform == source_platform
        )
    )
    existing = result.scalars().first()
    if existing:
        return {
            "submission": existing,
            "new_achievements": []
        }
        
    return await submit_exercise(
        uow, 
        user_id=user_id, 
        exercise_id=exercise_id, 
        code=f"// Externally completed on {source_platform}", 
        verification_type="USER_CONFIRMED_COMPLETION",
        source_platform=source_platform
    )


async def get_learner_progress(uow: UnitOfWork, user_id: str) -> ProgressSummaryResponse:
    """Calculate overall progress statistics for a user."""
    progress_repo = ProgressRepository(uow.session)
    user_records = await progress_repo.get_user_progress(user_id)

    lesson_repo = LessonRepository(uow.session)
    all_lessons = await lesson_repo.get_all()
    total_lessons = len(all_lessons)

    # Deduplicate by lesson_id to prevent inflated metrics from legacy duplicate records
    unique_completed_records: dict[str, Progress] = {}
    for r in user_records:
        if r.completed:
            existing = unique_completed_records.get(r.lesson_id)
            # If multiple records exist, prefer the one with the highest score
            if not existing or (r.score is not None and (existing.score is None or r.score > existing.score)):
                unique_completed_records[r.lesson_id] = r

    completed_records = list(unique_completed_records.values())
    completed_count = len(completed_records)

    completion_percentage = (completed_count / total_lessons * 100.0) if total_lessons > 0 else 0.0

    scores = [r.score for r in completed_records if r.score is not None]
    avg_score = sum(scores) / len(scores) if scores else None

    return ProgressSummaryResponse(
        user_id=user_id,
        total_lessons_completed=completed_count,
        completion_percentage=round(completion_percentage, 2),
        average_score=round(avg_score, 2) if avg_score is not None else None,
    )


async def get_concept_mastery(uow: UnitOfWork, user_id: str) -> list[ConceptMasteryResponse]:
    """Calculate concept mastery metrics for a user across all concepts based on evidence."""
    concept_repo = ConceptRepository(uow.session)
    concepts = await concept_repo.get_all()

    progress_repo = ProgressRepository(uow.session)
    user_progress = await progress_repo.get_user_progress(user_id)
    
    # ONLY highly verified completions count towards true mastery percentage
    verified_lesson_ids = {
        p.lesson_id for p in user_progress 
        if p.completed and (p.verification_type in ["INTERNAL_EXECUTION", "AUTHORIZED_EXTERNAL_VERIFICATION"] or p.verification_type is None)
    }

    mastery_list: list[ConceptMasteryResponse] = []
    for concept in concepts:
        result = await uow.session.execute(select(Lesson).where(Lesson.concept_id == concept.id))
        concept_lessons = list(result.scalars().all())
        total_c_lessons = len(concept_lessons)

        if total_c_lessons == 0:
            continue

        c_completed = sum(1 for lesn in concept_lessons if lesn.id in verified_lesson_ids)
        percentage = (c_completed / total_c_lessons) * 100.0

        mastery_list.append(
            ConceptMasteryResponse(
                concept_id=concept.id,
                concept_name=concept.name,
                mastery_percentage=round(percentage, 2),
                completed_lessons=c_completed,
                total_lessons=total_c_lessons,
            )
        )

    return mastery_list
