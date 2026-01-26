"""
Bundle manifest schema for Doomsday fat binary.

Defines the metadata structure for tracking components,
versions, and checksums in the fat binary bundle.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


def _utc_now() -> datetime:
    """Return current UTC time with timezone info."""
    return datetime.now(timezone.utc)


class ComponentInfo(BaseModel):
    """Base information about a bundled component."""
    
    model_config = ConfigDict(frozen=True)
    
    name: str = Field(description="Human-readable component name")
    version: str = Field(description="Component version string")
    path: str = Field(description="Path within the bundle archive")
    size_bytes: int = Field(ge=0, description="Size in bytes")
    blake3: str = Field(description="BLAKE3 checksum of the component")


class PythonComponent(ComponentInfo):
    """Information about the bundled Python runtime."""
    
    python_version: str = Field(description="Python version (e.g., '3.12.8')")
    build_type: str = Field(
        default="standalone",
        description="Build type (standalone, shared, etc.)"
    )
    platform: str = Field(
        default="x86_64-unknown-linux-gnu",
        description="Target platform"
    )
    installed_packages: list[str] = Field(
        default_factory=list,
        description="List of pip packages installed in site-packages"
    )


class BinaryComponent(ComponentInfo):
    """Information about a bundled native binary."""
    
    binary_name: str = Field(description="Name of the executable")
    binary_type: Literal["ollama", "kiwix-serve", "kiwix-manage", "tui"] = Field(
        description="Type of binary"
    )


class WebUIComponent(ComponentInfo):
    """Information about the bundled Web UI static files."""
    
    framework: str = Field(default="sveltekit", description="UI framework")
    build_mode: str = Field(default="production", description="Build mode")


class AgentComponent(ComponentInfo):
    """Information about bundled agent configurations."""
    
    agent_ids: list[str] = Field(
        default_factory=list,
        description="List of agent IDs included"
    )


class BundleManifest(BaseModel):
    """
    Manifest for the Doomsday fat binary bundle.
    
    This tracks all components bundled in the fat binary,
    their versions, and checksums for verification.
    """
    
    # Metadata
    version: str = Field(description="Bundle version (matches Doomsday version)")
    created: datetime = Field(default_factory=_utc_now)
    created_by: str = Field(default="doomsday-builder")
    
    # Components
    python: PythonComponent | None = Field(
        default=None,
        description="Bundled Python runtime"
    )
    binaries: list[BinaryComponent] = Field(
        default_factory=list,
        description="Bundled native binaries"
    )
    webui: WebUIComponent | None = Field(
        default=None,
        description="Bundled Web UI"
    )
    agents: AgentComponent | None = Field(
        default=None,
        description="Bundled agent configurations"
    )
    
    # App source
    app_path: str = Field(
        default="app/doomsday",
        description="Path to Python application source"
    )
    app_size_bytes: int = Field(
        default=0,
        ge=0,
        description="Size of application source"
    )
    app_blake3: str = Field(
        default="",
        description="BLAKE3 checksum of application source"
    )
    
    # Overall bundle info
    total_size_bytes: int = Field(
        default=0,
        ge=0,
        description="Total uncompressed size"
    )
    compressed_size_bytes: int = Field(
        default=0,
        ge=0,
        description="Compressed archive size"
    )
    archive_blake3: str = Field(
        default="",
        description="BLAKE3 checksum of compressed archive"
    )
    
    def get_component_versions(self) -> dict[str, str]:
        """Get a dictionary of component names to versions."""
        versions = {"doomsday": self.version}
        
        if self.python:
            versions["python"] = self.python.python_version
        
        for binary in self.binaries:
            versions[binary.binary_type] = binary.version
        
        if self.webui:
            versions["webui"] = self.webui.version
        
        return versions
    
    def get_binary(self, binary_type: str) -> BinaryComponent | None:
        """Get a binary component by type."""
        for binary in self.binaries:
            if binary.binary_type == binary_type:
                return binary
        return None
    
    def to_json(self, indent: int = 2) -> str:
        """Serialize to JSON string."""
        return self.model_dump_json(indent=indent)
    
    @classmethod
    def from_json(cls, json_str: str) -> "BundleManifest":
        """Deserialize from JSON string."""
        return cls.model_validate_json(json_str)
    
    def save(self, path: Path) -> None:
        """Save manifest to a JSON file."""
        path.write_text(self.to_json())
    
    @classmethod
    def load(cls, path: Path) -> "BundleManifest":
        """Load manifest from a JSON file."""
        return cls.from_json(path.read_text())
