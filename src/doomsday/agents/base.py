"""
Base classes for the Doomsday OS agent system.

Agents combine LLM reasoning with tool-based retrieval to answer
user questions. They can be simple (YAML-defined) or complex
(Python-implemented with custom logic).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, AsyncIterator, Literal, Protocol, runtime_checkable


@dataclass
class Citation:
    """A citation to a source in a knowledge base."""
    
    book: str
    """ZIM book identifier."""
    
    path: str
    """Article path within the book."""
    
    title: str
    """Article title."""
    
    section: str | None = None
    """Optional section within the article."""


@dataclass
class Message:
    """A message in a conversation."""
    
    role: Literal["user", "assistant", "tool", "system"]
    """Message role."""
    
    content: str
    """Message content."""
    
    id: str | None = None
    """Optional unique message identifier (populated when loading from storage)."""
    
    tool_name: str | None = None
    """Tool name if this is a tool result."""
    
    tool_result: str | None = None
    """Tool result data if this is a tool result."""
    
    citations: list[Citation] = field(default_factory=list)
    """Citations for information in this message."""
    
    timestamp: datetime = field(default_factory=datetime.now)
    """When the message was created."""


@dataclass
class Conversation:
    """A conversation with an agent."""
    
    id: str
    """Unique conversation identifier."""
    
    agent_id: str
    """ID of the agent this conversation is with."""
    
    title: str = "New Conversation"
    """Human-readable title."""
    
    messages: list[Message] = field(default_factory=list)
    """Messages in the conversation."""
    
    created_at: datetime = field(default_factory=datetime.now)
    """When the conversation was created."""
    
    updated_at: datetime = field(default_factory=datetime.now)
    """When the conversation was last updated."""
    
    def add_message(self, message: Message) -> None:
        """Add a message to the conversation."""
        self.messages.append(message)
        self.updated_at = datetime.now()
    
    def to_llm_messages(self) -> list[dict[str, str]]:
        """Convert to format suitable for LLM API."""
        result = []
        for msg in self.messages:
            if msg.role == "tool":
                # Format tool results for the LLM
                result.append({
                    "role": "assistant",
                    "content": f"Tool {msg.tool_name} returned: {msg.tool_result}",
                })
            else:
                result.append({
                    "role": msg.role,
                    "content": msg.content,
                })
        return result


@dataclass
class AgentConfig:
    """Configuration for an agent."""
    
    id: str
    """Unique agent identifier."""
    
    name: str
    """Human-readable name."""
    
    description: str
    """Description of the agent's purpose."""
    
    version: str = "1.0.0"
    """Agent version."""
    
    tools: list[str] = field(default_factory=list)
    """List of tool names this agent can use."""
    
    system_prompt: str = ""
    """System prompt for the agent."""
    
    max_tool_iterations: int = 5
    """Maximum tool calls per question."""
    
    temperature: float = 0.7
    """LLM temperature setting."""


@runtime_checkable
class Agent(Protocol):
    """
    Protocol for agent implementations.
    
    Agents process user questions and generate responses,
    optionally using tools to gather information.
    """
    
    config: AgentConfig
    
    async def process(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[str]:
        """
        Process a user question and stream the response.
        
        Args:
            question: User's question
            conversation: Current conversation context
            
        Yields:
            Response text chunks
        """
        ...


class BaseAgent(ABC):
    """
    Abstract base class for agent implementations.
    
    Provides common functionality for agents.
    """
    
    config: AgentConfig
    
    def __init__(self, config: AgentConfig):
        self.config = config
    
    @property
    def id(self) -> str:
        """Agent ID."""
        return self.config.id
    
    @property
    def name(self) -> str:
        """Agent name."""
        return self.config.name
    
    @property
    def description(self) -> str:
        """Agent description."""
        return self.config.description
    
    @abstractmethod
    async def process(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[str]:
        """Process a user question and stream the response."""
        ...
    
    def get_system_message(self) -> Message:
        """Get the system message for this agent."""
        return Message(
            role="system",
            content=self.config.system_prompt,
        )
