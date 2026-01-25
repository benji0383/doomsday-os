"""
Event types for agent streaming.

This module defines event types that agents yield during processing,
allowing real-time visibility into the agent's reasoning and tool usage.
"""

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass
class AgentEvent:
    """Base class for all agent events."""
    
    event_type: str
    """Type of the event."""


@dataclass
class ThinkingEvent(AgentEvent):
    """Agent is thinking/reasoning."""
    
    event_type: str = field(default="thinking", init=False)
    content: str = ""
    """Optional thinking content (for chain-of-thought)."""


@dataclass
class ToolCallEvent(AgentEvent):
    """Agent is calling a tool."""
    
    event_type: str = field(default="tool_call", init=False)
    tool_name: str = ""
    """Name of the tool being called."""
    
    arguments: dict[str, Any] = field(default_factory=dict)
    """Arguments passed to the tool."""


@dataclass
class ToolResultEvent(AgentEvent):
    """Tool execution completed."""
    
    event_type: str = field(default="tool_result", init=False)
    tool_name: str = ""
    """Name of the tool that was called."""
    
    success: bool = True
    """Whether the tool executed successfully."""
    
    result: str = ""
    """Tool result summary."""
    
    error: str | None = None
    """Error message if the tool failed."""


@dataclass
class MessageChunkEvent(AgentEvent):
    """A chunk of the agent's response message."""
    
    event_type: str = field(default="message", init=False)
    content: str = ""
    """Text content of this chunk."""


@dataclass
class DoneEvent(AgentEvent):
    """Agent has finished processing."""
    
    event_type: str = field(default="done", init=False)
    conversation_id: str = ""
    """ID of the conversation."""
    
    full_response: str = ""
    """Complete response text."""


@dataclass
class ErrorEvent(AgentEvent):
    """An error occurred during processing."""
    
    event_type: str = field(default="error", init=False)
    message: str = ""
    """Error message."""
    
    details: str | None = None
    """Optional error details."""


# Type alias for all event types
AgentEventType = (
    ThinkingEvent 
    | ToolCallEvent 
    | ToolResultEvent 
    | MessageChunkEvent 
    | DoneEvent 
    | ErrorEvent
)
