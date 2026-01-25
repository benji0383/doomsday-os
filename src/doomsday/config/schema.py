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
        default="qwen3:1.7b",
        description="Ollama model identifier",
    )
    name: str = Field(
        default="Qwen 3 1.7B",
        description="Human-readable model name",
    )
    min_ram_gb: int = Field(
        default=2,
        description="Minimum RAM required for this model",
    )
    size_gb: float = Field(
        default=1.4,
        description="Model size in GB for storage calculation",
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
    
    Supports multiple models per image for runtime selection.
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
    # Multi-model support: list of models
    models: list[ModelConfig] = Field(
        default_factory=list,
        description="LLM models to include (supports multiple for runtime selection)",
    )
    # For backwards compatibility with old single-model config
    model: ModelConfig | None = Field(
        default=None,
        description="Deprecated: Single model config. Use 'models' list instead.",
    )
    # Active model selection
    active_model_id: str | None = Field(
        default=None,
        description="ID of the default active model",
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

    def model_post_init(self, __context) -> None:
        """Handle backwards compatibility for single model config."""
        # If old single 'model' field is set but 'models' is empty, migrate
        if self.model is not None and not self.models:
            self.models = [self.model]
            self.active_model_id = self.model.id
            self.model = None
        # Set default active model if not specified
        if self.models and not self.active_model_id:
            self.active_model_id = self.models[0].id

    def get_active_model(self) -> ModelConfig | None:
        """Get the currently active model configuration."""
        if not self.models:
            return None
        if self.active_model_id:
            for m in self.models:
                if m.id == self.active_model_id:
                    return m
        return self.models[0] if self.models else None

    def get_model_by_id(self, model_id: str) -> ModelConfig | None:
        """Get a model configuration by its ID."""
        for m in self.models:
            if m.id == model_id:
                return m
        return None

    def get_total_models_size_gb(self) -> float:
        """Calculate total storage needed for all models."""
        return sum(m.size_gb for m in self.models)
