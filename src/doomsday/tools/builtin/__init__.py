"""
Built-in tools for Doomsday OS agents.

This package contains the default tools that agents can use
to interact with knowledge bases and perform computations.
"""

from pathlib import Path

BUILTIN_TOOLS_DIR = Path(__file__).parent


def get_builtin_tools_path() -> Path:
    """Get the path to the built-in tools directory."""
    return BUILTIN_TOOLS_DIR
