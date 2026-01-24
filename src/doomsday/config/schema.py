"""
Configuration schema for Doomsday OS.

Defines Pydantic models for the doomsday.toml configuration file.
"""

from pydantic import BaseModel, Field


class HardwareConfig(BaseModel):
    """Target hardware specifications."""
    
    ram_gb: int = Field(
        default=8,
        ge=4,
        description="Target system RAM in GB (minimum 4GB)",
    )
    storage_gb: int = Field(
        default=32,
        ge=8,
        description="Target storage size in GB (minimum 8GB)",
    )
    has_gpu: bool = Field(
        default=False,
        description="Whether target has NVIDIA GPU for acceleration",
    )


class ModelConfig(BaseModel):
    """LLM model configuration."""
    
    id: str = Field(
        default="qwen2.5:1.5b",
        description="Ollama model identifier",
    )
    name: str = Field(
        default="Qwen 2.5 1.5B",
        description="Human-readable model name",
    )
    min_ram_gb: int = Field(
        default=8,
        description="Minimum RAM required for this model",
    )


class ZimConfig(BaseModel):
    """ZIM file configuration."""
    
    id: str = Field(
        description="Unique identifier for the ZIM file",
    )
    name: str = Field(
        description="Human-readable name",
    )
    url: str = Field(
        description="Download URL",
    )
    size_gb: float = Field(
        description="File size in GB",
    )
    checksum: str | None = Field(
        default=None,
        description="BLAKE3 checksum for verification",
    )
    downloaded: bool = Field(
        default=False,
        description="Whether the file has been downloaded",
    )
    local_path: str | None = Field(
        default=None,
        description="Local path after download",
    )


class DoomsdayConfig(BaseModel):
    """
    Root configuration for a Doomsday OS build.
    
    This is the schema for doomsday.toml files.
    """
    
    version: str = Field(
        default="1.0.0",
        description="Configuration schema version",
    )
    name: str = Field(
        default="My Doomsday OS",
        description="Name for this build configuration",
    )
    hardware: HardwareConfig = Field(
        default_factory=HardwareConfig,
        description="Target hardware specifications",
    )
    model: ModelConfig = Field(
        default_factory=ModelConfig,
        description="LLM model to use",
    )
    zim_files: list[ZimConfig] = Field(
        default_factory=list,
        description="ZIM files to include",
    )
    
    # Build options
    include_webui: bool = Field(
        default=True,
        description="Include web interface in the build",
    )
    include_tui: bool = Field(
        default=True,
        description="Include TUI interface in the build",
    )
