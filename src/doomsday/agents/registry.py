"""
Agent registry for discovering and loading agents.

Handles dynamic agent discovery from YAML manifests and
Python implementations.
"""

import importlib.util
import logging
import sys
from pathlib import Path
from typing import Any, Callable

import yaml

from doomsday.agents.base import Agent, AgentConfig, BaseAgent

logger = logging.getLogger(__name__)


class AgentRegistry:
    """
    Registry for discovering, loading, and managing agents.
    
    Agents can be:
    - Simple: Defined entirely in YAML with a system prompt (uses SimpleAgent)
    - Complex: Python implementations with custom logic (subclass BaseAgent)
    
    Python agents must define a class that inherits from BaseAgent
    in an agent.py file alongside the manifest.yaml.
    """
    
    def __init__(self) -> None:
        self._agents: dict[str, Agent] = {}
        self._configs: dict[str, AgentConfig] = {}
        self._agent_paths: dict[str, Path] = {}  # Track where agents are defined
        self._agent_classes: dict[str, type[BaseAgent]] = {}  # Loaded Python agent classes
    
    def register(self, agent: Agent) -> None:
        """
        Register an agent instance.
        
        Args:
            agent: Agent instance to register
        """
        self._agents[agent.config.id] = agent
        self._configs[agent.config.id] = agent.config
    
    def register_config(self, config: AgentConfig, agent_path: Path | None = None) -> None:
        """
        Register an agent configuration without an instance.
        
        Used for lazy loading of agents.
        
        Args:
            config: Agent configuration
            agent_path: Path to the agent directory (for Python module loading)
        """
        self._configs[config.id] = config
        if agent_path:
            self._agent_paths[config.id] = agent_path
    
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
    
    def get_agent_class(self, agent_id: str) -> type[BaseAgent] | None:
        """
        Get the Python agent class for an agent ID.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            Agent class or None if not a Python agent
        """
        return self._agent_classes.get(agent_id)
    
    def has_python_implementation(self, agent_id: str) -> bool:
        """Check if an agent has a Python implementation."""
        return agent_id in self._agent_classes
    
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
        - manifest.yaml: Agent definition (required)
        - agent.py (optional): Python implementation
        - prompts/ (optional): External prompt files
        
        If agent.py exists and contains a class that inherits from BaseAgent,
        that class will be loaded and used instead of SimpleAgent.
        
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
                self.register_config(config, agent_dir)
                
                # Try to load Python implementation
                agent_py_path = agent_dir / "agent.py"
                if agent_py_path.exists():
                    agent_class = self._load_agent_class(agent_py_path, config.id)
                    if agent_class:
                        self._agent_classes[config.id] = agent_class
                        logger.debug(f"Loaded Python agent class for '{config.id}'")
                
                loaded += 1
            except Exception as e:
                logger.warning(f"Failed to load agent from {agent_dir}: {e}")
        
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
    
    def _load_agent_class(self, agent_py_path: Path, agent_id: str) -> type[BaseAgent] | None:
        """
        Load a Python agent class from a file.
        
        The file must contain a class that:
        - Inherits from BaseAgent
        - Is not BaseAgent itself
        
        If multiple such classes exist, the first one found is used.
        If a class named '{AgentId}Agent' exists (e.g., 'MedicalAgent'), it is preferred.
        
        Args:
            agent_py_path: Path to the agent.py file
            agent_id: Agent ID (used for naming convention)
            
        Returns:
            Agent class or None if not found
        """
        try:
            # Create a unique module name based on the path
            module_name = f"doomsday.agents.loaded.{agent_id}"
            
            # Load the module from file
            spec = importlib.util.spec_from_file_location(module_name, agent_py_path)
            if spec is None or spec.loader is None:
                logger.warning(f"Could not load spec for {agent_py_path}")
                return None
            
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            
            # Find BaseAgent subclasses in the module
            candidates: list[type[BaseAgent]] = []
            preferred_name = f"{agent_id.title().replace('_', '').replace('-', '')}Agent"
            
            for name, obj in vars(module).items():
                if (
                    isinstance(obj, type)
                    and issubclass(obj, BaseAgent)
                    and obj is not BaseAgent
                ):
                    candidates.append(obj)
                    # Check for preferred naming convention
                    if name == preferred_name:
                        logger.debug(f"Found preferred agent class: {name}")
                        return obj
            
            if candidates:
                # Return first candidate if no preferred match
                logger.debug(f"Found agent class: {candidates[0].__name__}")
                return candidates[0]
            
            logger.debug(f"No BaseAgent subclass found in {agent_py_path}")
            return None
            
        except Exception as e:
            logger.warning(f"Failed to load agent class from {agent_py_path}: {e}")
            return None
    
    def create_agent_instance(
        self,
        agent_id: str,
        **kwargs: Any,
    ) -> Agent | None:
        """
        Create an agent instance from a registered config.
        
        If the agent has a Python implementation, that class is instantiated.
        Otherwise, a SimpleAgent is created from the config.
        
        Args:
            agent_id: Agent identifier
            **kwargs: Additional arguments passed to the agent constructor
            
        Returns:
            Agent instance or None if config not found
        """
        config = self._configs.get(agent_id)
        if config is None:
            return None
        
        # Check for Python implementation
        agent_class = self._agent_classes.get(agent_id)
        if agent_class:
            try:
                return agent_class(config, **kwargs)
            except Exception as e:
                logger.warning(f"Failed to instantiate Python agent '{agent_id}': {e}")
                # Fall through to SimpleAgent
        
        # Use SimpleAgent for YAML-only agents
        # Import here to avoid circular import
        from doomsday.agents.simple import SimpleAgent
        return SimpleAgent(config, **kwargs)


# Defer yaml import to avoid issues if pyyaml isn't installed
try:
    import yaml
except ImportError:
    yaml = None  # type: ignore
