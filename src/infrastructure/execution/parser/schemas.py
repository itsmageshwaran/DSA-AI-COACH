from enum import Enum
from typing import Any
from pydantic import BaseModel, Field

class ParseStatus(str, Enum):
    """Status of the syntax parsing operation."""
    SUCCESS = "SUCCESS"          # Parsed completely
    PARTIAL = "PARTIAL"          # Parsed with some error nodes
    FAILED = "FAILED"            # Could not parse at all (or timeout)
    EMPTY = "EMPTY"              # Empty source string
    REJECTED = "REJECTED"        # Too large, rejected before parsing
    UNSUPPORTED = "UNSUPPORTED"  # Language not supported by registry

class EvidenceType(str, Enum):
    """Type of structural evidence."""
    OBSERVED = "OBSERVED"   # Directly observed syntax (e.g. while loop)
    INFERRED = "INFERRED"   # Heuristic match (e.g. recursive call implies log n)
    UNKNOWN = "UNKNOWN"     # Cannot be determined statically

class StructuralObservation(BaseModel):
    """A single structural finding from the syntax tree."""
    finding_type: str = Field(..., description="E.g., 'loop', 'recursion', 'function'")
    description: str = Field(..., description="Human readable description")
    evidence_type: EvidenceType

class NormalizedCodeRepresentation(BaseModel):
    """Unified structural representation of source code."""
    language: str
    status: ParseStatus
    ast_nodes_count: int = 0
    observations: list[StructuralObservation] = Field(default_factory=list)
    
    # Common features for hints
    has_loops: bool = False
    has_nested_loops: bool = False
    has_recursion: bool = False
    error_nodes_count: int = 0
