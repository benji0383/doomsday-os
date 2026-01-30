"""
Doomsday Fat Binary Bundle Module.

This module provides tools for creating the self-contained fat binary
that includes Python runtime, native binaries, and all application code.

Components:
- BundleBuilder: Creates the fat binary
- BundleManifest: Schema for bundle metadata
- ComponentManager: Downloads and verifies binary components
- DataPackBuilder: Creates the data pack archive (models + ZIM files)
"""

from doomsday.bundle.manifest import (
    BundleManifest,
    ComponentInfo,
    PythonComponent,
    BinaryComponent,
    WebUIComponent,
    AgentComponent,
)
from doomsday.bundle.builder import (
    BundleBuilder,
    BundleValidationError,
    BuildResult,
    ComponentStatus,
)
from doomsday.bundle.components import (
    ComponentManager,
    ComponentSpec,
    PYTHON_STANDALONE,
    OLLAMA,
    KIWIX_TOOLS,
)
from doomsday.bundle.datapack import (
    DataPackBuilder,
    DataPackManifest,
    DataPackModel,
    DataPackZim,
    extract_datapack,
)

__all__ = [
    "BundleBuilder",
    "BundleValidationError",
    "BuildResult",
    "ComponentStatus",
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
    "DataPackBuilder",
    "DataPackManifest",
    "DataPackModel",
    "DataPackZim",
    "extract_datapack",
]
