from typing import ClassVar
from src.infrastructure.execution.parser.adapter import LanguageAdapter
from src.infrastructure.execution.parser.python_adapter import TreeSitterPythonAdapter
from src.infrastructure.execution.parser.schemas import NormalizedCodeRepresentation, ParseStatus

class ParserRegistry:
    """Registry for routing code to the correct LanguageAdapter."""
    
    _adapters: ClassVar[dict[str, LanguageAdapter]] = {
        "python": TreeSitterPythonAdapter()
    }
    
    @classmethod
    def register_adapter(cls, adapter: LanguageAdapter) -> None:
        """Register a new language adapter."""
        cls._adapters[adapter.language.lower()] = adapter
        
    @classmethod
    def parse(cls, code: str, language: str) -> NormalizedCodeRepresentation:
        """Parse code using the appropriate language adapter."""
        lang_key = language.lower().strip()
        adapter = cls._adapters.get(lang_key)
        
        if not adapter:
            return NormalizedCodeRepresentation(
                language=lang_key,
                status=ParseStatus.UNSUPPORTED
            )
            
        return adapter.parse(code)
