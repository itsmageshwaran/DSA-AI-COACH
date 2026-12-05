"""Database models entrypoint re-exporting all domain models for Alembic and metadata creation."""

from __future__ import annotations

from src.domain.auth.models import OAuthAccount, RefreshToken, Role, User, UserAICredential, UserProfile
from src.domain.billing.models import (
    AuditLog,
    BillingWebhookEvent,
    Organization,
    OrganizationMember,
    Subscription,
    SubscriptionPlan,
    UsageRecord,
)
from src.domain.learning.models import (
    Achievement,
    Concept,
    Course,
    Enrollment,
    Exercise,
    LearningPath,
    Lesson,
    Module,
    Progress,
    Skill,
    StudyImport,
    Submission,
    TutorSession,
    UserAchievement,
)
from src.domain.learning_intelligence.models import (
    ConceptReviewState,
    LearningSummary,
    ReviewLog,
    ScheduledJobRun,
    SkillMastery,
)
from src.infrastructure.database.base import Base, BaseModel

__all__ = [
    "Achievement",
    "AuditLog",
    "Base",
    "BaseModel",
    "BillingWebhookEvent",
    "Concept",
    "ConceptReviewState",
    "Course",
    "Enrollment",
    "Exercise",
    "LearningPath",
    "LearningSummary",
    "Lesson",
    "Module",
    "OAuthAccount",
    "Organization",
    "OrganizationMember",
    "Progress",
    "RefreshToken",
    "ReviewLog",
    "Role",
    "ScheduledJobRun",
    "Skill",
    "SkillMastery",
    "StudyImport",
    "Submission",
    "Subscription",
    "SubscriptionPlan",
    "TutorSession",
    "UsageRecord",
    "User",
    "UserAICredential",
    "UserAchievement",
    "UserProfile",
]
