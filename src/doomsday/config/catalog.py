"""
Catalog schema and loader for Doomsday OS.

Defines Pydantic models for the catalog.toml file which contains
definitions for ZIM files and LLM models that can be downloaded.
"""

from pathlib import Path
from typing import Literal

import tomli
from pydantic import BaseModel, Field


class ZimEntry(BaseModel):
    """A ZIM file entry in the catalog."""
    
    id: str = Field(
        description="Unique identifier for the ZIM file",
    )
    name: str = Field(
        description="Human-readable name",
    )
    description: str = Field(
        default="",
        description="Brief description of contents",
    )
    url: str = Field(
        description="Download URL",
    )
    size_gb: float = Field(
        description="File size in GB",
    )
    checksum: str = Field(
        default="",
        description="BLAKE3 checksum (blake3:... format)",
    )
    recommended_for: list[str] = Field(
        default_factory=list,
        description="Agent IDs this ZIM is recommended for",
    )
    language: str = Field(
        default="en",
        description="Primary language code",
    )


class ModelEntry(BaseModel):
    """An LLM model entry in the catalog."""
    
    id: str = Field(
        description="Ollama model identifier (e.g., qwen2.5:7b)",
    )
    name: str = Field(
        description="Human-readable name",
    )
    description: str = Field(
        default="",
        description="Brief description of capabilities",
    )
    size_gb: float = Field(
        description="Model size in GB",
    )
    min_ram_gb: int = Field(
        description="Minimum RAM required in GB",
    )
    recommended_for: list[str] = Field(
        default_factory=list,
        description="RAM tier recommendations (low-ram, medium-ram, high-ram)",
    )
    supports_tools: bool = Field(
        default=True,
        description="Whether the model supports tool/function calling",
    )


class ComponentEntry(BaseModel):
    """
    A binary component entry for the fat binary build.
    
    Components are external dependencies like Python runtime,
    Ollama, and kiwix-tools that get bundled into the fat binary.
    """
    
    id: str = Field(
        description="Unique identifier for the component",
    )
    name: str = Field(
        description="Human-readable name",
    )
    description: str = Field(
        default="",
        description="Brief description of the component",
    )
    version: str = Field(
        description="Version string",
    )
    platform: str = Field(
        default="linux-x86_64",
        description="Target platform (linux-x86_64, linux-aarch64)",
    )
    url: str = Field(
        description="Download URL",
    )
    filename: str = Field(
        description="Expected filename after download",
    )
    size_mb: int = Field(
        description="Expected file size in MB",
    )
    blake3: str = Field(
        default="",
        description="BLAKE3 checksum for verification",
    )
    extract_type: str = Field(
        default="none",
        description="Extraction type: none (binary), tar.gz, tar.zst, zip",
    )
    binaries: list[str] = Field(
        default_factory=list,
        description="List of binary names to extract (relative paths within archive)",
    )


class Catalog(BaseModel):
    """
    The complete catalog of available ZIM files, models, and components.
    
    This is the schema for data/catalog.toml.
    """
    
    zim: list[ZimEntry] = Field(
        default_factory=list,
        description="Available ZIM files",
    )
    model: list[ModelEntry] = Field(
        default_factory=list,
        description="Available LLM models",
    )
    component: list[ComponentEntry] = Field(
        default_factory=list,
        description="Binary components for fat binary build",
    )
    
    def get_zim(self, zim_id: str) -> ZimEntry | None:
        """Get a ZIM entry by ID."""
        for entry in self.zim:
            if entry.id == zim_id:
                return entry
        return None
    
    def get_model(self, model_id: str) -> ModelEntry | None:
        """Get a model entry by ID."""
        for entry in self.model:
            if entry.id == model_id:
                return entry
        return None
    
    def get_component(self, component_id: str, platform: str = "linux-x86_64") -> ComponentEntry | None:
        """
        Get a component entry by ID and platform.
        
        Args:
            component_id: Component identifier (e.g., "python", "ollama", "kiwix")
            platform: Target platform (default: linux-x86_64)
            
        Returns:
            ComponentEntry or None if not found
        """
        for entry in self.component:
            if entry.id == component_id and entry.platform == platform:
                return entry
        return None
    
    def get_components_for_platform(self, platform: str = "linux-x86_64") -> list[ComponentEntry]:
        """Get all components for a specific platform."""
        return [c for c in self.component if c.platform == platform]
    
    def get_zims_for_ram(self, available_gb: float) -> list[ZimEntry]:
        """Get ZIM files that would fit in available storage."""
        return [z for z in self.zim if z.size_gb <= available_gb]
    
    def get_models_for_ram(self, ram_gb: int) -> list[ModelEntry]:
        """Get models that can run with the given RAM."""
        return [m for m in self.model if m.min_ram_gb <= ram_gb]
    
    def get_recommended_zims(self, agent_id: str) -> list[ZimEntry]:
        """Get ZIM files recommended for a specific agent."""
        return [z for z in self.zim if agent_id in z.recommended_for]


def load_catalog(path: str | Path | None = None) -> Catalog:
    """
    Load the catalog from a TOML file.
    
    Args:
        path: Path to catalog.toml. If None, uses the default
              bundled catalog in the package's data directory.
              
    Returns:
        Parsed Catalog object
        
    Raises:
        FileNotFoundError: If the catalog file doesn't exist
    """
    if path is None:
        # Use bundled catalog
        path = Path(__file__).parent.parent.parent.parent / "data" / "catalog.toml"
    else:
        path = Path(path)
    
    if not path.exists():
        raise FileNotFoundError(f"Catalog file not found: {path}")
    
    with path.open("rb") as f:
        data = tomli.load(f)
    
    return Catalog.model_validate(data)


def get_default_catalog() -> Catalog:
    """
    Get the default bundled catalog.
    
    Returns:
        The default Catalog from data/catalog.toml
    """
    return load_catalog()
