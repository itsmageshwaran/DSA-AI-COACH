"""Schemas for Structured AI Outputs."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class SocraticCoachingOutput(BaseModel):
    """Validated structured output for Socratic DSA coaching.

    Guarantees strict non-empty strings with reasonable length limits,
    rejecting nulls, unexpected types, whitespace-only content, and extra fields.
    """

    model_config = {
        "extra": "forbid",
        "str_strip_whitespace": True,
    }

    observation: str = Field(
        ...,
        min_length=5,
        max_length=600,
        description="Focused, punchy observation of student's current code state or progress.",
    )
    key_question: str = Field(
        ...,
        min_length=5,
        max_length=600,
        description="Single diagnostic counter-question designed to trigger cognitive breakthrough.",
    )
    hint: str = Field(
        ...,
        min_length=5,
        max_length=600,
        description="Targeted algorithmic or structural hint (e.g. data structure or edge case).",
    )

    @field_validator("observation", "key_question", "hint", mode="before")
    @classmethod
    def validate_non_whitespace(cls, value: object) -> str:
        """Reject non-strings, nulls, or whitespace-only values."""
        if not isinstance(value, str):
            msg = "Field must be a valid string."
            raise ValueError(msg)  # noqa: TRY004 - Pydantic validators use ValueError for input rejection.
        cleaned = value.strip()
        if not cleaned:
            msg = "Field cannot be empty or whitespace-only."
            raise ValueError(msg)
        return cleaned


class StructuredOutputValidationError(Exception):
    """Raised when model generation cannot be parsed or validated against the target schema."""

    def __init__(self, message: str, raw_output: str | None = None) -> None:
        super().__init__(message)
        self.raw_output = raw_output
