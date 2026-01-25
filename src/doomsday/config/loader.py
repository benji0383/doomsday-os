"""
Configuration file loader for Doomsday OS.

Handles loading and saving doomsday.toml configuration files.
"""

from pathlib import Path
from typing import Any

import tomli
import tomli_w

from doomsday.config.schema import DoomsdayConfig, ModelConfig


def load_config(path: str | Path) -> DoomsdayConfig:
    """
    Load a Doomsday configuration from a TOML file.
    
    Supports both old single-model format ([model]) and new multi-model
    format ([[models]]) for backwards compatibility.
    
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
    
    # Handle backwards compatibility: convert old [model] to [[models]]
    if "model" in data and "models" not in data:
        model_data = data.pop("model")
        data["models"] = [model_data]
        data["active_model_id"] = model_data.get("id")
    
    return DoomsdayConfig.model_validate(data)


def save_config(config: DoomsdayConfig, path: str | Path) -> None:
    """
    Save a Doomsday configuration to a TOML file.
    
    Uses the new multi-model format ([[models]]).
    
    Args:
        config: DoomsdayConfig object to save
        path: Path to write the doomsday.toml file
    """
    path = Path(path)
    
    # Convert to dict, excluding None values and deprecated 'model' field
    data = config.model_dump(exclude_none=True, exclude={"model"})
    
    with path.open("wb") as f:
        tomli_w.dump(data, f)


def create_default_config() -> DoomsdayConfig:
    """
    Create a default configuration.
    
    Returns:
        A DoomsdayConfig with sensible defaults
    """
    return DoomsdayConfig(
        models=[
            ModelConfig(
                id="qwen3:1.7b",
                name="Qwen 3 1.7B",
                min_ram_gb=2,
                size_gb=1.4,
            )
        ],
        active_model_id="qwen3:1.7b",
    )
