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
    StreamChunk,
    ToolCall,
)
from doomsday.runtime.conversation_store import ConversationStore

# Note: api module is not imported at the package level to avoid circular imports.
# Import directly: from doomsday.runtime.api import app, run_server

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
    "StreamChunk",
    "ToolCall",
    # Conversation store
    "ConversationStore",
]
