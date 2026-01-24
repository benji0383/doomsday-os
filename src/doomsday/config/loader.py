"""
Configuration file loader for Doomsday OS.

Handles loading and saving doomsday.toml configuration files.
"""

from pathlib import Path
from typing import Any

import tomli
import tomli_w

from doomsday.config.schema import DoomsdayConfig


def load_config(path: str | Path) -> DoomsdayConfig:
    """
    Load a Doomsday configuration from a TOML file.
    
    Args:
        path: Path to the doomsday.toml file
        
    Returns:
        Parsed DoomsdayConfig object
        
    Raises:
        FileNotFoundError: If the config file doesn't exist
        ValueError: If the config file is invalid
    """
    path = Path(path)
    
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    
    with path.open("rb") as f:
        data = tomli.load(f)
    
    return DoomsdayConfig.model_validate(data)


def save_config(config: DoomsdayConfig, path: str | Path) -> None:
    """
    Save a Doomsday configuration to a TOML file.
    
    Args:
        config: DoomsdayConfig object to save
        path: Path to write the doomsday.toml file
    """
    path = Path(path)
    
    # Convert to dict, excluding None values
    data = config.model_dump(exclude_none=True)
    
    with path.open("wb") as f:
        tomli_w.dump(data, f)


def create_default_config() -> DoomsdayConfig:
    """
    Create a default configuration.
    
    Returns:
        A DoomsdayConfig with sensible defaults
    """
    return DoomsdayConfig()
