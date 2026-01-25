"""
Agent framework for Doomsday OS.

Agents are the primary interface for users, combining LLM reasoning
with tool-based retrieval.
"""

from doomsday.agents.base import (
    Agent,
    BaseAgent,
    AgentConfig,
    Conversation,
    Message,
    Citation,
)
from doomsday.agents.events import (
    AgentEvent,
    AgentEventType,
    ThinkingEvent,
    ToolCallEvent,
    ToolResultEvent,
    MessageChunkEvent,
    DoneEvent,
    ErrorEvent,
)
from doomsday.agents.registry import AgentRegistry
from doomsday.agents.simple import SimpleAgent, create_simple_agent
from doomsday.agents.builtin import get_builtin_agents_path

__all__ = [
    # Base classes
    "Agent",
    "BaseAgent",
    "AgentConfig",
    "Conversation",
    "Message",
    "Citation",
    # Events
    "AgentEvent",
    "AgentEventType",
    "ThinkingEvent",
    "ToolCallEvent",
    "ToolResultEvent",
    "MessageChunkEvent",
    "DoneEvent",
    "ErrorEvent",
    # Registry
    "AgentRegistry",
    # Simple agent
    "SimpleAgent",
    "create_simple_agent",
    # Helpers
    "get_builtin_agents_path",
]
