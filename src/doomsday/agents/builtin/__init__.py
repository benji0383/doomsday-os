"""Built-in agents package."""

from pathlib import Path


def get_builtin_agents_path() -> Path:
    """Get the path to the built-in agents directory."""
    return Path(__file__).parent
