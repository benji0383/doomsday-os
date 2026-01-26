"""
Doomsday Fat Binary Bundle Module.

This module provides tools for creating the self-contained fat binary
that includes Python runtime, native binaries, and all application code.

Components:
- BundleBuilder: Creates the fat binary
- BundleManifest: Schema for bundle metadata
- ComponentManager: Downloads and verifies binary components
"""

from doomsday.bundle.manifest import (
    BundleManifest,
    ComponentInfo,
    PythonComponent,
    BinaryComponent,
    WebUIComponent,
    AgentComponent,
)
from doomsday.bundle.builder import BundleBuilder
from doomsday.bundle.components import (
    ComponentManager,
    ComponentSpec,
    PYTHON_STANDALONE,
    OLLAMA,
    KIWIX_TOOLS,
)

__all__ = [
    "BundleBuilder",
    "BundleManifest",
    "ComponentInfo",
    "PythonComponent",
    "BinaryComponent",
    "WebUIComponent",
    "AgentComponent",
    "ComponentManager",
    "ComponentSpec",
    "PYTHON_STANDALONE",
    "OLLAMA",
    "KIWIX_TOOLS",
]
