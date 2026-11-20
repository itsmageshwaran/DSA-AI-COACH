"""Tree-sitter Python adapter for syntax parsing and structural fact extraction."""

from __future__ import annotations

import tree_sitter
import tree_sitter_python
from tree_sitter import Language, Parser

from src.infrastructure.execution.parser.extractor import StructuralExtractor
from src.infrastructure.execution.parser.schemas import (
    NormalizedCodeRepresentation,
    ParseStatus,
)

# Strict 10 KB (10,000 bytes) pre-parse limit
MAX_INPUT_BYTES = 10000


class TreeSitterPythonAdapter:
    """Python language adapter using tree-sitter."""

    def __init__(self) -> None:
        self._lang = Language(tree_sitter_python.language())
        self._parser = Parser(self._lang)

    @property
    def language(self) -> str:
        """Language identifier."""
        return "python"

    def parse(self, code: str) -> NormalizedCodeRepresentation:
        """Parse Python source code and return normalized representation.
        
        Enforces a strict 10 KB (10,000 bytes) limit before parser invocation.
        """
        # 1. Enforce byte limit BEFORE parser invocation
        code_bytes = code.encode("utf-8")
        if len(code_bytes) > MAX_INPUT_BYTES:
            return NormalizedCodeRepresentation(
                language=self.language,
                status=ParseStatus.REJECTED,
            )

        # 2. Check for empty or whitespace-only code
        if not code.strip():
            return NormalizedCodeRepresentation(
                language=self.language,
                status=ParseStatus.EMPTY,
            )

        # 3. Safe Tree-sitter invocation
        try:
            tree = self._parser.parse(code_bytes)
        except Exception:
            return NormalizedCodeRepresentation(
                language=self.language,
                status=ParseStatus.FAILED,
            )

        root = tree.root_node
        if root is None:
            return NormalizedCodeRepresentation(
                language=self.language,
                status=ParseStatus.FAILED,
            )

        # Determine parse status
        status = ParseStatus.SUCCESS
        if root.has_error:
            # If root is directly ERROR with no valid children, mark FAILED; else PARTIAL
            if root.type == "ERROR" and not root.children:
                status = ParseStatus.FAILED
            else:
                status = ParseStatus.PARTIAL

        # Extract structural facts using StructuralExtractor
        (
            nodes_count,
            error_count,
            has_loops,
            has_nested_loops,
            has_recursion,
            observations,
        ) = StructuralExtractor.extract_python(root, self.language)

        return NormalizedCodeRepresentation(
            language=self.language,
            status=status,
            ast_nodes_count=nodes_count,
            error_nodes_count=error_count,
            has_loops=has_loops,
            has_nested_loops=has_nested_loops,
            has_recursion=has_recursion,
            observations=observations,
        )
