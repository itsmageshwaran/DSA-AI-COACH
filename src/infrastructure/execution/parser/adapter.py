from typing import Protocol
from src.infrastructure.execution.parser.schemas import NormalizedCodeRepresentation, ParseStatus

class LanguageAdapter(Protocol):
    """Protocol for language-specific syntax parsers."""
    
    @property
    def language(self) -> str:
        """The language identifier, e.g. 'python'."""
        ...
        
    def parse(self, code: str) -> NormalizedCodeRepresentation:
        """Parse source code and return a normalized structural representation.
        Must enforce byte limits before parsing.
        """
        ...
