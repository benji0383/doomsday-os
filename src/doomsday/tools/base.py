"""
Base classes for the Doomsday OS tool system.

Tools are functions that agents can invoke to gather information
or perform actions. Each tool has a manifest defining its parameters
and a Python implementation.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class ToolContext:
    """
    Context provided to tools when executed.
    
    Contains clients and configuration needed by tools.
    """
    
    kiwix_base_url: str = "http://localhost:8080"
    """Base URL for Kiwix server."""
    
    # Will be populated with actual clients when runtime is implemented
    # kiwix: KiwixClient
    # config: ToolConfig


@dataclass
class ToolResult:
    """
    Result returned by a tool execution.
    
    Attributes:
        success: Whether the tool executed successfully
        data: The actual result data (type depends on tool)
        summary: Human-readable summary for the LLM
        error: Error message if success is False
    """
    
    success: bool
    data: Any
    summary: str
    error: str | None = None
    
    def to_llm_string(self) -> str:
        """Format result for inclusion in LLM context."""
        if not self.success:
            return f"Error: {self.error}"
        return self.summary


@dataclass
class ToolParameter:
    """Definition of a tool parameter."""
    
    name: str
    type: str  # "string", "integer", "boolean", "array", "object"
    description: str
    required: bool = True
    default: Any = None


@dataclass
class ToolManifest:
    """
    Manifest describing a tool's interface.
    
    This is loaded from manifest.json files in tool directories.
    """
    
    name: str
    description: str
    version: str
    parameters: list[ToolParameter] = field(default_factory=list)
    
    def to_openai_function(self) -> dict[str, Any]:
        """Convert to OpenAI function calling format."""
        properties = {}
        required = []
        
        for param in self.parameters:
            properties[param.name] = {
                "type": param.type,
                "description": param.description,
            }
            if param.default is not None:
                properties[param.name]["default"] = param.default
            if param.required:
                required.append(param.name)
        
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }


@runtime_checkable
class Tool(Protocol):
    """
    Protocol for tool implementations.
    
    Tools must have a manifest and an execute method.
    """
    
    manifest: ToolManifest
    
    async def execute(self, ctx: ToolContext, **kwargs: Any) -> ToolResult:
        """
        Execute the tool with given parameters.
        
        Args:
            ctx: Tool context with clients and config
            **kwargs: Tool-specific parameters
            
        Returns:
            ToolResult with success status and data
        """
        ...


class BaseTool(ABC):
    """
    Abstract base class for tool implementations.
    
    Provides common functionality for tools.
    """
    
    manifest: ToolManifest
    
    @abstractmethod
    async def execute(self, ctx: ToolContext, **kwargs: Any) -> ToolResult:
        """Execute the tool."""
        ...
    
    def validate_params(self, **kwargs: Any) -> list[str]:
        """
        Validate parameters against manifest.
        
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        for param in self.manifest.parameters:
            if param.required and param.name not in kwargs:
                errors.append(f"Missing required parameter: {param.name}")
        
        return errors
