"""Tests for Structured AI Output validation, schemas, and resilience."""

from __future__ import annotations

import json
import pytest
from pydantic import ValidationError

from src.infrastructure.ai.structured_output import (
    SocraticCoachingOutput,
    StructuredOutputValidationError,
)
from src.infrastructure.ai.structured_parser import (
    extract_json_payload,
    parse_and_validate_structured_output,
)


def test_socratic_coaching_output_valid() -> None:
    """Verify SocraticCoachingOutput accepts valid, non-empty coaching fields."""
    valid_data = {
        "observation": "Your loop computes running sums but doesn't store previous results.",
        "key_question": "How could a hash table help you check for complement targets in O(1)?",
        "hint": "Consider storing the difference between target and current number in a dictionary.",
    }
    model = SocraticCoachingOutput.model_validate(valid_data)
    assert model.observation == valid_data["observation"]
    assert model.key_question == valid_data["key_question"]
    assert model.hint == valid_data["hint"]


@pytest.mark.parametrize(
    "invalid_payload,expected_err",
    [
        (
            {"observation": "", "key_question": "What is O(N)?", "hint": "Use a map"},
            "Field cannot be empty or whitespace-only",
        ),
        (
            {"observation": "   \n\t  ", "key_question": "What is O(N)?", "hint": "Use a map"},
            "Field cannot be empty or whitespace-only",
        ),
        (
            {"observation": None, "key_question": "What is O(N)?", "hint": "Use a map"},
            "Field must be a valid string",
        ),
        (
            {"observation": "Valid observation here.", "hint": "Missing key question"},
            "Field required",
        ),
        (
            {"observation": "Valid", "key_question": 12345, "hint": "Use a map"},
            "Field must be a valid string",
        ),
    ],
)
def test_socratic_coaching_output_rejections(invalid_payload: dict, expected_err: str) -> None:
    """Verify schema rejects empty strings, nulls, missing fields, and non-string types."""
    with pytest.raises((ValidationError, ValueError)) as excinfo:
        SocraticCoachingOutput.model_validate(invalid_payload)
    assert expected_err in str(excinfo.value)


def test_extract_json_from_markdown_codeblock() -> None:
    """Verify extract_json_payload strips markdown json codeblocks."""
    raw = """Here is your coaching response:
```json
{
  "observation": "Code is clean but O(N^2).",
  "key_question": "Can you reduce the inner loop?",
  "hint": "Use a hash set."
}
```
Good luck!"""
    extracted = extract_json_payload(raw)
    parsed = json.loads(extracted)
    assert parsed["observation"] == "Code is clean but O(N^2)."


def test_parse_and_validate_structured_output_success() -> None:
    """Verify parse_and_validate_structured_output produces validated Pydantic model."""
    raw = json.dumps({
        "observation": "You are currently checking pairs linearly.",
        "key_question": "What invariant holds if the array were sorted?",
        "hint": "Two pointers can scan sorted arrays in O(N).",
    })
    res = parse_and_validate_structured_output(raw, SocraticCoachingOutput)
    assert isinstance(res, SocraticCoachingOutput)
    assert "Two pointers" in res.hint


def test_parse_and_validate_structured_output_malformed_json() -> None:
    """Verify malformed JSON raises StructuredOutputValidationError."""
    raw = "{ observation: broken json string without quotes"
    with pytest.raises(StructuredOutputValidationError) as excinfo:
        parse_and_validate_structured_output(raw, SocraticCoachingOutput)
    assert "Failed to decode JSON" in str(excinfo.value)


def test_socratic_coaching_output_extra_fields_forbidden() -> None:
    """Verify extra fields are strictly rejected (extra='forbid')."""
    payload = {
        "observation": "Loop logic is valid.",
        "key_question": "What is the termination condition?",
        "hint": "Check index boundaries.",
        "solution_code": "def solve(): pass",  # Extra forbidden field
    }
    with pytest.raises(ValidationError) as excinfo:
        SocraticCoachingOutput.model_validate(payload)
    assert "extra_forbidden" in str(excinfo.value) or "Extra inputs are not permitted" in str(excinfo.value)


def test_extract_json_multiple_fences_rejected() -> None:
    """Verify multiple ambiguous code fences are strictly rejected without guessing."""
    raw = "```json\n{\"observation\": \"one\"}\n```\nAnd then:\n```json\n{\"hint\": \"two\"}\n```"
    with pytest.raises(StructuredOutputValidationError) as excinfo:
        extract_json_payload(raw)
    assert "multiple" in str(excinfo.value)


def test_parse_and_validate_refusal_prose() -> None:
    """Verify non-JSON model refusal raises StructuredOutputValidationError."""
    raw = "I cannot provide advice for this problem because it looks like a test."
    with pytest.raises(StructuredOutputValidationError) as excinfo:
        parse_and_validate_structured_output(raw, SocraticCoachingOutput)
    assert "Failed to decode JSON" in str(excinfo.value)
