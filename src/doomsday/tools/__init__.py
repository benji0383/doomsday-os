"""
Tool framework for Doomsday OS agents.

Tools are the primary way agents interact with knowledge bases
and perform actions.
"""

from doomsday.tools.base import Tool, ToolContext, ToolResult
from doomsday.tools.registry import ToolRegistry

__all__ = [
    "Tool",
    "ToolContext", 
    "ToolResult",
    "ToolRegistry",
]
