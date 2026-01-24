"""Runtime services for Doomsday OS."""

from doomsday.runtime.kiwix_client import (
    KiwixClient,
    ArticleOutline,
    ArticleSection,
    Book,
    SearchResult,
    SectionContent,
    TextMatch,
)
from doomsday.runtime.ollama_client import (
    OllamaClient,
    LLMResponse,
    ToolCall,
)

__all__ = [
    # Kiwix client
    "KiwixClient",
    "ArticleOutline",
    "ArticleSection",
    "Book",
    "SearchResult",
    "SectionContent",
    "TextMatch",
    # Ollama client
    "OllamaClient",
    "LLMResponse",
    "ToolCall",
]
