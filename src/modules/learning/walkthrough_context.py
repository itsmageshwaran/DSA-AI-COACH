"""Bounded, explicitly untrusted learning context for existing tutor actions."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FruitLearningContext(BaseModel):
    """A student's walkthrough position, never evidence of code execution."""

    model_config = ConfigDict(extra="forbid", strict=True)

    lesson: Literal["fruit_into_baskets"]
    intent: Literal["hint", "explanation_check"] = "hint"
    fruits: list[int] = Field(max_length=32)
    left: int = Field(ge=0, le=32)
    right: int = Field(ge=-1, le=31)
    action: Literal["start", "expand", "shrink", "record", "finish"]
    reflection: str = Field(default="", max_length=1200)

    @model_validator(mode="after")
    def validate_window(self) -> FruitLearningContext:
        """Reject impossible pointers and oversized identifiers."""
        if self.right >= len(self.fruits) or self.left > self.right + 1:
            message = "Window pointers are outside the example"
            raise ValueError(message)
        if any(abs(fruit) > 1_000_000 for fruit in self.fruits):
            message = "Fruit identifier is out of bounds"
            raise ValueError(message)
        return self

    def student_query(self) -> str:
        """Return data for the guarded user-query channel, not the system prompt."""
        return (
            "Student-reported deterministic lesson context (not code execution):\n"
            + json.dumps(self.model_dump(), ensure_ascii=True)
        )
