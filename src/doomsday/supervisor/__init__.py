"""
Doomsday Supervisor Module.

This module manages all Doomsday processes (Ollama, Kiwix, API server)
and provides unified lifecycle management for the fat binary runtime.
"""

from doomsday.supervisor.process import ProcessManager, ProcessInfo
from doomsday.supervisor.ollama import OllamaManager
from doomsday.supervisor.kiwix import KiwixServerManager
from doomsday.supervisor.launcher import Supervisor

__all__ = [
    "ProcessManager",
    "ProcessInfo",
    "OllamaManager",
    "KiwixServerManager",
    "Supervisor",
]
