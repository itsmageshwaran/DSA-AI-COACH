"""AI Application request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from src.infrastructure.ai.schemas import (
    GuardrailValidationResult,
    LLMResponse,
    TaskType,
)


class AIGenerateRequest(BaseModel):
    """Request payload for general AI completion."""

    prompt: str = Field(..., description="User prompt text", min_length=1)
    task_type: TaskType | None = Field(default=None, description="Task classification type")
    provider: str | None = Field(default=None, description="Provider override ('openai', 'mock')")
    model: str | None = Field(default=None, description="Model override")
    system_prompt: str | None = Field(default=None, description="Optional system prompt")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Sampling temperature")
    max_tokens: int = Field(default=1000, ge=1, le=4096, description="Max tokens limit")


class AIGenerateResponse(BaseModel):
    """Response payload for general AI completion."""

    response: LLMResponse
    guardrail: GuardrailValidationResult


class SocraticHintRequest(BaseModel):
    """Request payload for generating Socratic hints."""

    exercise_title: str = Field(..., description="Title of exercise problem")
    concept_name: str = Field(..., description="Target DSA concept topic")
    code: str = Field(..., description="Learner current code submission")
    execution_output: str = Field(default="", description="Output stdout/stderr or test error message")
    user_query: str = Field(default="Where is the bug in my code?", description="Learner question")


class SocraticHintResponse(BaseModel):
    """Response payload for Socratic hint generation."""

    hint: str
    task_type: TaskType = TaskType.SOCRATIC_TUTOR
    llm_response: LLMResponse


class BYOKCredentialUpsertRequest(BaseModel):
    """Request to save or replace a user's encrypted BYOK AI provider key."""

    provider: Literal["nim", "openai"]
    api_key: str = Field(..., min_length=8, max_length=512)
    model: str | None = Field(default=None, max_length=128)
    activate: bool = Field(default=True)


class BYOKCredentialTestRequest(BaseModel):
    """Request to run a minimal real inference test for a provider key."""

    provider: Literal["nim", "openai"]
    model: str | None = Field(default=None, max_length=128)
    api_key: str | None = Field(default=None, max_length=512)


class BYOKCredentialView(BaseModel):
    """Masked representation of a stored user AI credential (never returns raw or encrypted key)."""

    id: str
    provider: str
    masked_key: str
    model: str
    is_active: bool
    updated_at: datetime


class BYOKProviderCatalog(BaseModel):
    """Supported BYOK provider metadata and available models."""

    provider: str
    label: str
    models: list[str]
    default_model: str


class BYOKSettingsResponse(BaseModel):
    """Full BYOK settings state for the authenticated user."""

    credentials: list[BYOKCredentialView]
    providers: list[BYOKProviderCatalog]
    active_provider: str | None = None
    active_model: str | None = None


class BYOKTestResponse(BaseModel):
    """Result of a minimal real provider connection test."""

    ok: bool
    provider: str
    model: str
    status_code: int | None = None
    message: str
    latency_ms: float
