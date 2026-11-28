"""Robust server-side parser and validator for model structured outputs."""

from __future__ import annotations

import json
import re
from typing import TypeVar
from pydantic import BaseModel, ValidationError

from src.infrastructure.ai.structured_output import (
    SocraticCoachingOutput,
    StructuredOutputValidationError,
)

T = TypeVar("T", bound=BaseModel)

FENCE_PATTERN = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


def extract_json_payload(raw_text: str) -> str:
    """Extract raw JSON text from model output.

    Explicitly supports a precisely single enclosing markdown code fence (```json ... ```).
    Does not repair brackets, extract arbitrary fragments from conversational text, or transform invalid syntax.
    """
    if not raw_text or not raw_text.strip():
        msg = "Model returned empty output."
        raise StructuredOutputValidationError(msg, raw_output=raw_text)

    stripped = raw_text.strip()

    # If the response contains code fences, accept ONLY if there is exactly ONE code block
    fence_matches = list(FENCE_PATTERN.finditer(stripped))
    if len(fence_matches) == 1:
        extracted = fence_matches[0].group(1).strip()
        if not extracted:
            msg = "Code block in model output was empty."
            raise StructuredOutputValidationError(msg, raw_output=raw_text)
        return extracted
    if len(fence_matches) > 1:
        msg = f"Ambiguous model output containing multiple ({len(fence_matches)}) code fences."
        raise StructuredOutputValidationError(
            msg,
            raw_output=raw_text,
        )

    # Return stripped raw text directly for strict JSON parsing
    return stripped


def parse_and_validate_structured_output(
    raw_text: str,
    schema_cls: type[T] = SocraticCoachingOutput,  # type: ignore[assignment]
) -> T:
    """Parse raw model text into JSON and strictly validate against target Pydantic schema.

    Raises:
        StructuredOutputValidationError: if JSON is invalid, missing fields, or fails schema validation.

    """
    json_str = extract_json_payload(raw_text)

    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as err:
        msg = f"Failed to decode JSON from model output: {err.msg} at line {err.lineno} col {err.colno}"
        raise StructuredOutputValidationError(
            msg,
            raw_output=raw_text,
        ) from err

    if not isinstance(data, dict):
        msg = f"Expected JSON object (dict), received {type(data).__name__}."
        raise StructuredOutputValidationError(
            msg,
            raw_output=raw_text,
        )

    try:
        return schema_cls.model_validate(data)
    except ValidationError as err:
        errors = [f"{'.'.join(str(loc) for loc in e['loc'])}: {e['msg']}" for e in err.errors()]
        msg = f"Schema validation failed: {'; '.join(errors)}"
        raise StructuredOutputValidationError(
            msg,
            raw_output=raw_text,
        ) from err
