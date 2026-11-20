"""Structural Extractor for Tree-sitter syntax trees."""

from __future__ import annotations

from typing import Any
from src.infrastructure.execution.parser.schemas import (
    EvidenceType,
    NormalizedCodeRepresentation,
    ParseStatus,
    StructuralObservation,
)


class StructuralExtractor:
    """Extracts structural observations and algorithmic patterns from syntax tree nodes."""

    @staticmethod
    def extract_python(root_node: Any, language: str = "python") -> tuple[int, int, bool, bool, bool, list[StructuralObservation]]:
        """Traverse a Python syntax tree to extract node counts, loops, recursion, and observations.
        
        Returns:
            (ast_nodes_count, error_nodes_count, has_loops, has_nested_loops, has_recursion, observations)
        """
        ast_nodes_count = 0
        error_nodes_count = 0
        has_loops = False
        has_nested_loops = False
        has_recursion = False
        observations: list[StructuralObservation] = []

        # Track active functions for recursion detection
        current_functions: list[str] = []

        def traverse(node: Any, current_loop_depth: int) -> None:
            nonlocal ast_nodes_count, error_nodes_count, has_loops, has_nested_loops, has_recursion
            ast_nodes_count += 1

            if node.type == "ERROR" or node.is_missing:
                error_nodes_count += 1

            is_fn = node.type == "function_definition"
            fn_name: str | None = None
            if is_fn:
                name_node = node.child_by_field_name("name")
                if name_node and name_node.text:
                    fn_name = name_node.text.decode("utf-8", errors="replace")
                    current_functions.append(fn_name)

            # Check for recursion: call to current function
            if node.type == "call" and current_functions:
                func_node = node.child_by_field_name("function")
                if func_node and func_node.text:
                    call_name = func_node.text.decode("utf-8", errors="replace")
                    if call_name in current_functions:
                        has_recursion = True

            next_loop_depth = current_loop_depth
            if node.type in ("while_statement", "for_statement"):
                has_loops = True
                next_loop_depth += 1
                if next_loop_depth > 1:
                    has_nested_loops = True

            for child in node.children:
                traverse(child, next_loop_depth)

            if is_fn and fn_name:
                current_functions.pop()

        traverse(root_node, 0)

        if has_loops:
            observations.append(
                StructuralObservation(
                    finding_type="loop",
                    description="Observed at least one loop construct (for/while).",
                    evidence_type=EvidenceType.OBSERVED,
                )
            )
        if has_nested_loops:
            observations.append(
                StructuralObservation(
                    finding_type="nested_loop",
                    description="Observed nested loop constructs.",
                    evidence_type=EvidenceType.OBSERVED,
                )
            )
        if has_recursion:
            observations.append(
                StructuralObservation(
                    finding_type="recursion",
                    description="Observed direct recursive call within function body.",
                    evidence_type=EvidenceType.OBSERVED,
                )
            )

        return ast_nodes_count, error_nodes_count, has_loops, has_nested_loops, has_recursion, observations
