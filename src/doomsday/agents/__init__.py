"""
Agent framework for Doomsday OS.

Agents are the primary interface for users, combining LLM reasoning
with tool-based retrieval.
"""

from doomsday.agents.base import Agent, BaseAgent, AgentConfig
from doomsday.agents.registry import AgentRegistry

__all__ = [
    "Agent",
    "BaseAgent",
    "AgentConfig",
    "AgentRegistry",
]
