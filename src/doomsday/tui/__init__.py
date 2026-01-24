"""
Textual TUI client for Doomsday OS.

Provides a terminal-based chat interface for interacting with agents.
"""

from doomsday.tui.app import DoomsdayApp, run_tui
from doomsday.tui.client import APIClient, AgentInfo, ChatEvent, HealthStatus

__all__ = [
    "DoomsdayApp",
    "run_tui",
    "APIClient",
    "AgentInfo",
    "ChatEvent",
    "HealthStatus",
]
