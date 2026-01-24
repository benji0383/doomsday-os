"""
Agent registry for discovering and loading agents.

Handles dynamic agent discovery from YAML manifests and
Python implementations.
"""

from pathlib import Path
from typing import Any

import yaml

from doomsday.agents.base import Agent, AgentConfig, BaseAgent


class AgentRegistry:
    """
    Registry for discovering, loading, and managing agents.
    
    Agents can be:
    - Simple: Defined entirely in YAML with a system prompt
    - Complex: Python implementations with custom logic
    """
    
    def __init__(self) -> None:
        self._agents: dict[str, Agent] = {}
        self._configs: dict[str, AgentConfig] = {}
    
    def register(self, agent: Agent) -> None:
        """
        Register an agent instance.
        
        Args:
            agent: Agent instance to register
        """
        self._agents[agent.config.id] = agent
        self._configs[agent.config.id] = agent.config
    
    def register_config(self, config: AgentConfig) -> None:
        """
        Register an agent configuration without an instance.
        
        Used for lazy loading of agents.
        
        Args:
            config: Agent configuration
        """
        self._configs[config.id] = config
    
    def get(self, agent_id: str) -> Agent | None:
        """
        Get an agent by ID.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            Agent instance or None if not found
        """
        return self._agents.get(agent_id)
    
    def get_config(self, agent_id: str) -> AgentConfig | None:
        """
        Get an agent's configuration by ID.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            AgentConfig or None if not found
        """
        return self._configs.get(agent_id)
    
    def list_agents(self) -> list[str]:
        """Get list of registered agent IDs."""
        return list(self._configs.keys())
    
    def get_all_configs(self) -> list[AgentConfig]:
        """Get configurations for all registered agents."""
        return list(self._configs.values())
    
    def discover_from_directory(self, directory: Path) -> int:
        """
        Discover and load agents from a directory.
        
        Each agent should be in a subdirectory with:
        - manifest.yaml: Agent definition
        - agent.py (optional): Python implementation
        - prompts/ (optional): External prompt files
        
        Args:
            directory: Path to directory containing agent subdirectories
            
        Returns:
            Number of agents loaded
        """
        loaded = 0
        
        if not directory.exists():
            return 0
        
        for agent_dir in directory.iterdir():
            if not agent_dir.is_dir():
                continue
            
            manifest_path = agent_dir / "manifest.yaml"
            
            if not manifest_path.exists():
                continue
            
            try:
                config = self._load_agent_config(manifest_path)
                self.register_config(config)
                loaded += 1
            except Exception as e:
                print(f"Warning: Failed to load agent from {agent_dir}: {e}")
        
        return loaded
    
    def _load_agent_config(self, manifest_path: Path) -> AgentConfig:
        """Load agent configuration from a manifest file."""
        with manifest_path.open() as f:
            data = yaml.safe_load(f)
        
        # Load prompt from file if specified
        system_prompt = data.get("prompt", "")
        if "prompt_file" in data:
            prompt_path = manifest_path.parent / data["prompt_file"]
            if prompt_path.exists():
                system_prompt = prompt_path.read_text()
        
        return AgentConfig(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            version=data.get("version", "1.0.0"),
            tools=data.get("tools", []),
            system_prompt=system_prompt,
            max_tool_iterations=data.get("settings", {}).get("max_tool_iterations", 5),
            temperature=data.get("settings", {}).get("temperature", 0.7),
        )


# Defer yaml import to avoid issues if pyyaml isn't installed
try:
    import yaml
except ImportError:
    yaml = None  # type: ignore
