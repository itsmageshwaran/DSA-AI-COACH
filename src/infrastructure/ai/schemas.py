"""AI Foundation data models and schemas."""

from __future__ import annotations

from enum import StrEnum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class TaskType(StrEnum):
    """AI Task classification enum."""

    SOCRATIC_TUTOR = "SOCRATIC_TUTOR"
    CODE_REVIEW = "CODE_REVIEW"
    COMPLEXITY_ANALYSIS = "COMPLEXITY_ANALYSIS"
    HINT_GENERATION = "HINT_GENERATION"
    GENERAL_QA = "GENERAL_QA"


class ToolCall(BaseModel):
    """Validated model-requested tool call."""

    id: str = Field(..., description="Unique tool call identifier")
    name: str = Field(..., description="Registered tool name")
    arguments: dict[str, Any] = Field(default_factory=dict, description="Parsed tool arguments")


class LLMMessage(BaseModel):
    """Single turn message in LLM conversation context."""

    role: str = Field(..., description="Role of message sender ('system', 'user', 'assistant', 'tool')")
    content: str = Field(default="", description="Message body content")
    tool_calls: list[dict[str, Any]] | None = Field(default=None, description="Assistant tool call payloads")
    tool_call_id: str | None = Field(default=None, description="Matching tool call ID for role='tool'")
    name: str | None = Field(default=None, description="Optional tool or participant name")


class LLMResponse(BaseModel):
    """Response returned from LLM provider."""

    model_config = ConfigDict(protected_namespaces=())

    content: str = Field(default="", description="Generated message response text")
    model_name: str = Field(..., description="Model identifier used for generation")
    provider_name: str = Field(..., description="Provider identifier ('nim', 'openai', 'mock')")
    prompt_tokens: int = Field(default=0, description="Tokens used in prompt")
    completion_tokens: int = Field(default=0, description="Tokens used in completion")
    total_tokens: int = Field(default=0, description="Total tokens consumed")
    latency_ms: float = Field(default=0.0, description="Round-trip generation latency in milliseconds")
    finish_reason: str = Field(default="stop", description="Generation termination reason")
    tool_calls: list[ToolCall] = Field(default_factory=list, description="Model-requested tool calls")
    supports_tool_calling: bool = Field(default=False, description="Whether provider/model supported tool calling")


class GuardrailValidationResult(BaseModel):
    """Result of prompt injection defense or PII sanitization."""

    is_safe: bool = Field(..., description="Whether prompt passed all safety guardrails")
    flagged_reasons: list[str] = Field(default_factory=list, description="List of detected safety violations")
    sanitized_prompt: str = Field(..., description="Sanitized prompt content with redacted PII")
    risk_score: float = Field(default=0.0, description="Risk level metric between 0.0 (safe) and 1.0 (malicious)")
