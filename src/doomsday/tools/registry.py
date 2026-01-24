"""
Tool registry for discovering and loading tools.

Handles dynamic tool discovery from directories and registration
of built-in tools.
"""

import importlib
import json
from pathlib import Path
from typing import Any

from doomsday.tools.base import Tool, ToolManifest, ToolParameter


class ToolRegistry:
    """
    Registry for discovering, loading, and managing tools.
    
    Tools can be registered programmatically or discovered from
    directories containing manifest.json files.
    """
    
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}
    
    def register(self, tool: Tool) -> None:
        """
        Register a tool instance.
        
        Args:
            tool: Tool instance to register
        """
        self._tools[tool.manifest.name] = tool
    
    def get(self, name: str) -> Tool | None:
        """
        Get a tool by name.
        
        Args:
            name: Tool name
            
        Returns:
            Tool instance or None if not found
        """
        return self._tools.get(name)
    
    def list_tools(self) -> list[str]:
        """Get list of registered tool names."""
        return list(self._tools.keys())
    
    def get_all(self) -> dict[str, Tool]:
        """Get all registered tools."""
        return self._tools.copy()
    
    def get_manifests(self) -> list[ToolManifest]:
        """Get manifests for all registered tools."""
        return [tool.manifest for tool in self._tools.values()]
    
    def to_openai_tools(self, tool_names: list[str] | None = None) -> list[dict[str, Any]]:
        """
        Convert tools to OpenAI function calling format.
        
        Args:
            tool_names: Optional list of tool names to include.
                       If None, includes all tools.
                       
        Returns:
            List of tool definitions in OpenAI format
        """
        if tool_names is None:
            tools = self._tools.values()
        else:
            tools = [self._tools[name] for name in tool_names if name in self._tools]
        
        return [tool.manifest.to_openai_function() for tool in tools]
    
    def discover_from_directory(self, directory: Path) -> int:
        """
        Discover and load tools from a directory.
        
        Each tool should be in a subdirectory with:
        - manifest.json: Tool definition
        - tool.py: Implementation with execute function
        
        Args:
            directory: Path to directory containing tool subdirectories
            
        Returns:
            Number of tools loaded
        """
        loaded = 0
        
        if not directory.exists():
            return 0
        
        for tool_dir in directory.iterdir():
            if not tool_dir.is_dir():
                continue
            
            manifest_path = tool_dir / "manifest.json"
            tool_path = tool_dir / "tool.py"
            
            if not manifest_path.exists() or not tool_path.exists():
                continue
            
            try:
                tool = self._load_tool_from_directory(tool_dir)
                if tool:
                    self.register(tool)
                    loaded += 1
            except Exception as e:
                # Log error but continue loading other tools
                print(f"Warning: Failed to load tool from {tool_dir}: {e}")
        
        return loaded
    
    def _load_tool_from_directory(self, tool_dir: Path) -> Tool | None:
        """Load a single tool from a directory."""
        manifest_path = tool_dir / "manifest.json"
        
        # Load manifest
        with manifest_path.open() as f:
            manifest_data = json.load(f)
        
        manifest = self._parse_manifest(manifest_data)
        
        # Dynamically import the tool module
        # This is a simplified version - full implementation would use importlib.util
        tool_module_path = tool_dir / "tool.py"
        
        spec = importlib.util.spec_from_file_location(
            f"doomsday.tools.loaded.{manifest.name}",
            tool_module_path,
        )
        if spec is None or spec.loader is None:
            return None
        
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        # Get the tool class or create a wrapper
        if hasattr(module, "Tool"):
            tool_class = getattr(module, "Tool")
            tool = tool_class()
            tool.manifest = manifest
            return tool
        elif hasattr(module, "execute"):
            # Create a wrapper for function-based tools
            return self._create_function_tool(manifest, module.execute)
        
        return None
    
    def _parse_manifest(self, data: dict[str, Any]) -> ToolManifest:
        """Parse manifest data into ToolManifest."""
        parameters = []
        
        if "parameters" in data and "properties" in data["parameters"]:
            required = data["parameters"].get("required", [])
            
            for name, props in data["parameters"]["properties"].items():
                parameters.append(ToolParameter(
                    name=name,
                    type=props.get("type", "string"),
                    description=props.get("description", ""),
                    required=name in required,
                    default=props.get("default"),
                ))
        
        return ToolManifest(
            name=data["name"],
            description=data["description"],
            version=data.get("version", "1.0.0"),
            parameters=parameters,
        )
    
    def _create_function_tool(self, manifest: ToolManifest, execute_fn: Any) -> Tool:
        """Create a tool wrapper for a function-based tool."""
        from doomsday.tools.base import BaseTool, ToolContext, ToolResult
        
        class FunctionTool(BaseTool):
            def __init__(self, manifest: ToolManifest, fn: Any):
                self.manifest = manifest
                self._fn = fn
            
            async def execute(self, ctx: ToolContext, **kwargs: Any) -> ToolResult:
                return await self._fn(ctx, **kwargs)
        
        return FunctionTool(manifest, execute_fn)
