"""Phase 3B.1 Verification Suite: Tree-sitter Code Intelligence & Execution Integrity."""

from __future__ import annotations

import pytest
from unittest.mock import patch
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.learning.models import Course, Exercise, Lesson, Module
from src.infrastructure.database.session import AsyncSessionFactory
from src.infrastructure.execution.engine import execution_engine
from src.infrastructure.execution.parser import (
    EvidenceType,
    NormalizedCodeRepresentation,
    ParseStatus,
    ParserRegistry,
    StructuralExtractor,
    TreeSitterPythonAdapter,
)
from src.infrastructure.execution.runners.cpp_runner import CppRunner
from src.infrastructure.execution.runners.go_runner import GoRunner
from src.infrastructure.execution.runners.java_runner import JavaRunner
from src.infrastructure.execution.runners.js_runner import JavaScriptRunner
from src.infrastructure.execution.runners.python_runner import PythonRunner
from src.infrastructure.execution.schemas import ExecutionStatus, TestCaseInput
from src.modules.execution.schemas import ExecutionSubmitRequest
from src.modules.execution.service import ExecutionService


# ============================================================================
# 1. PARSER REGISTRY & ROUTING TESTS
# ============================================================================

def test_parser_registry_routing() -> None:
    """Verify ParserRegistry routes Python and returns UNSUPPORTED for unknown languages."""
    py_res = ParserRegistry.parse("x = 1", "python")
    assert py_res.language == "python"
    assert py_res.status == ParseStatus.SUCCESS

    unknown_res = ParserRegistry.parse("fn main() {}", "rust")
    assert unknown_res.language == "rust"
    assert unknown_res.status == ParseStatus.UNSUPPORTED
    assert unknown_res.ast_nodes_count == 0


def test_parser_registry_case_and_whitespace_insensitivity() -> None:
    """Verify ParserRegistry normalizes language casing and surrounding whitespace."""
    res1 = ParserRegistry.parse("x = 10", "  PYTHON  ")
    assert res1.status == ParseStatus.SUCCESS
    assert res1.language == "python"

    res2 = ParserRegistry.parse("x = 10", "Python")
    assert res2.status == ParseStatus.SUCCESS


# ============================================================================
# 2. PYTHON ADAPTER & STRUCTURAL EXTRACTOR TESTS
# ============================================================================

def test_parser_valid_python_structural_facts() -> None:
    """Verify adapter correctly extracts loops, nested loops, and recursion."""
    code = """
def factorial_with_loops(n):
    total = 0
    for i in range(n):
        for j in range(n):
            total += i + j
    if n <= 1:
        return total
    return factorial_with_loops(n - 1)
"""
    res = ParserRegistry.parse(code, "python")
    assert res.status == ParseStatus.SUCCESS
    assert res.ast_nodes_count > 0
    assert res.error_nodes_count == 0
    assert res.has_loops is True
    assert res.has_nested_loops is True
    assert res.has_recursion is True

    finding_types = [obs.finding_type for obs in res.observations]
    assert "loop" in finding_types
    assert "nested_loop" in finding_types
    assert "recursion" in finding_types

    for obs in res.observations:
        assert obs.evidence_type == EvidenceType.OBSERVED


def test_parser_empty_and_whitespace_input() -> None:
    """Verify empty string or whitespace-only code returns ParseStatus.EMPTY."""
    adapter = TreeSitterPythonAdapter()
    
    empty_res = adapter.parse("")
    assert empty_res.status == ParseStatus.EMPTY
    assert empty_res.ast_nodes_count == 0

    ws_res = adapter.parse("   \n\t  \r\n   ")
    assert ws_res.status == ParseStatus.EMPTY
    assert ws_res.ast_nodes_count == 0


def test_parser_malformed_syntax() -> None:
    """Verify malformed Python returns PARTIAL or FAILED with non-zero error_nodes_count."""
    adapter = TreeSitterPythonAdapter()

    # Syntax with error node
    malformed_code = "def broken(:\n    return 42"
    res = adapter.parse(malformed_code)
    assert res.status in (ParseStatus.PARTIAL, ParseStatus.FAILED)
    assert res.error_nodes_count > 0


# ============================================================================
# 3. UTF-8 BYTE LIMIT ENFORCEMENT (10,000 BYTES)
# ============================================================================

def test_parser_exact_10000_bytes_accepted() -> None:
    """Verify source code of exactly 10,000 UTF-8 bytes is accepted and parsed."""
    adapter = TreeSitterPythonAdapter()
    prefix = "# Comment line\n"
    padding_needed = 10000 - len(prefix.encode("utf-8"))
    code = prefix + ("#" * padding_needed)
    
    assert len(code.encode("utf-8")) == 10000
    res = adapter.parse(code)
    assert res.status == ParseStatus.SUCCESS


def test_parser_exceeding_10000_bytes_rejected() -> None:
    """Verify source code exceeding 10,000 bytes (e.g. 10,001 bytes) returns REJECTED."""
    adapter = TreeSitterPythonAdapter()
    code = "#" * 10001
    
    assert len(code.encode("utf-8")) == 10001
    res = adapter.parse(code)
    assert res.status == ParseStatus.REJECTED
    assert res.ast_nodes_count == 0


def test_parser_multibyte_utf8_byte_limit() -> None:
    """Verify byte-size (not character count) is enforced for multi-byte Unicode characters."""
    adapter = TreeSitterPythonAdapter()
    # '€' is 3 bytes in UTF-8
    char = "€"
    assert len(char.encode("utf-8")) == 3

    # 3334 '€' chars = 10,002 bytes (> 10,000 bytes limit)
    oversized_code = "# " + (char * 3334)
    assert len(oversized_code.encode("utf-8")) > 10000
    res = adapter.parse(oversized_code)
    assert res.status == ParseStatus.REJECTED


def test_parser_exception_handling_safety() -> None:
    """Verify unhandled parser exceptions are safely caught and return ParseStatus.FAILED."""
    adapter = TreeSitterPythonAdapter()
    from unittest.mock import MagicMock
    mock_parser = MagicMock()
    mock_parser.parse.side_effect = RuntimeError("Tree-sitter C runtime fault")
    with patch.object(adapter, "_parser", mock_parser):
        res = adapter.parse("x = 1 + 2")
        assert res.status == ParseStatus.FAILED
        assert res.language == "python"


# ============================================================================
# 4. EXECUTION INTEGRITY FOR UNSUPPORTED RUNNERS (CLOSED/FAIL-SAFE)
# ============================================================================

@pytest.mark.anyio
async def test_java_runner_returns_system_error() -> None:
    """Verify JavaRunner returns SYSTEM_ERROR with zero pass count and explicit notice."""
    runner = JavaRunner()
    test_cases = [TestCaseInput(input_data=[1], expected_output=1)]
    res = await runner.run("class Sol {}", test_cases)

    assert res.status == ExecutionStatus.SYSTEM_ERROR
    assert res.passed_count == 0
    assert res.pass_rate == 0.0
    assert "Execution for this language is disabled" in (res.compilation_output or "")


@pytest.mark.anyio
async def test_cpp_runner_returns_system_error() -> None:
    """Verify CppRunner returns SYSTEM_ERROR with zero pass count and explicit notice."""
    runner = CppRunner()
    test_cases = [TestCaseInput(input_data=[1], expected_output=1)]
    res = await runner.run("int main() {}", test_cases)

    assert res.status == ExecutionStatus.SYSTEM_ERROR
    assert res.passed_count == 0
    assert res.pass_rate == 0.0
    assert "Execution for this language is disabled" in (res.compilation_output or "")


@pytest.mark.anyio
async def test_javascript_runner_returns_system_error() -> None:
    """Verify JavaScriptRunner returns SYSTEM_ERROR with zero pass count and explicit notice."""
    runner = JavaScriptRunner()
    test_cases = [TestCaseInput(input_data=[1], expected_output=1)]
    res = await runner.run("function solve() {}", test_cases)

    assert res.status == ExecutionStatus.SYSTEM_ERROR
    assert res.passed_count == 0
    assert res.pass_rate == 0.0
    assert "Execution for this language is disabled" in (res.compilation_output or "")


@pytest.mark.anyio
async def test_go_runner_returns_system_error() -> None:
    """Verify GoRunner returns SYSTEM_ERROR with zero pass count and explicit notice."""
    runner = GoRunner()
    test_cases = [TestCaseInput(input_data=[1], expected_output=1)]
    res = await runner.run("package main", test_cases)

    assert res.status == ExecutionStatus.SYSTEM_ERROR
    assert res.passed_count == 0
    assert res.pass_rate == 0.0
    assert "Execution for this language is disabled" in (res.compilation_output or "")


# ============================================================================
# 5. SUBMISSION INTEGRITY: NO XP, MASTERY, OR LESSON COMPLETION FOR NON-ACCEPTED
# ============================================================================

@pytest.mark.anyio
async def test_submission_unsupported_language_prevents_mastery_and_xp() -> None:
    """Verify ExecutionService prevents mastery updates, XP awards, and lesson completion on unsupported execution."""
    async with AsyncSessionFactory() as db_session:
        course = Course(title="Algo 102", description="Test Course")
        db_session.add(course)
        await db_session.commit()
        await db_session.refresh(course)

        module = Module(title="Basics", course_id=course.id)
        db_session.add(module)
        await db_session.commit()
        await db_session.refresh(module)

        lesson = Lesson(title="Loop Intro", content="Lesson content", module_id=module.id)
        db_session.add(lesson)
        await db_session.commit()
        await db_session.refresh(lesson)

        exercise = Exercise(
            title="Java Task",
            instructions="Implement in Java",
            starter_code="class Solution {}",
            lesson_id=lesson.id,
        )
        db_session.add(exercise)
        await db_session.commit()
        await db_session.refresh(exercise)
        exercise_id = exercise.id

        # Mock user
        user_id = "test_integrity_user_123"

        # Submit code in unsupported language (Java)
        service = ExecutionService()
        req = ExecutionSubmitRequest(
            exercise_id=exercise_id,
            code="class Solution { public int solve() { return 1; } }",
            language="java",
            custom_test_cases=[TestCaseInput(input_data=[1], expected_output=1)],
        )

        with patch("src.modules.billing.entitlement_service.EntitlementService.consume_quota", return_value=None):
            submit_resp = await service.submit_code(user_id=user_id, request=req, session=db_session)

        # Integrity checks
        assert submit_resp.status == "system_error"
        assert submit_resp.progress_updated is False
        assert submit_resp.new_achievements == []
        assert submit_resp.mastery_update is None
        assert submit_resp.execution.status == ExecutionStatus.SYSTEM_ERROR


# ============================================================================
# 6. SHADOW MODE & PYTHON SECURITY GATE UNWEAKENED REGRESSION
# ============================================================================

@pytest.mark.anyio
async def test_python_runner_shadow_mode_and_security_gate() -> None:
    """Verify Tree-sitter shadow parsing runs during PythonRunner and security gate remains unweakened."""
    runner = PythonRunner()

    # 1. Valid execution: shadow parsing runs, execution succeeds
    valid_code = "def add(a, b):\n    return a + b\n"
    tc = [TestCaseInput(input_data=[2, 3], expected_output=5)]
    res = await runner.run(code=valid_code, test_cases=tc)
    assert res.status == ExecutionStatus.ACCEPTED
    assert res.passed_count == 1

    # 2. Security violation: forbidden module must still be rejected immediately
    malicious_code = "import os\ndef run_cmd():\n    os.system('whoami')\n"
    res_malicious = await runner.run(code=malicious_code, test_cases=tc)
    assert res_malicious.status == ExecutionStatus.SECURITY_VIOLATION
    assert res_malicious.ast_analysis is not None
    assert any("os" in imp for imp in res_malicious.ast_analysis.forbidden_imports)
