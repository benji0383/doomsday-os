"""
Python bundler for embedding python-build-standalone in Doomsday OS images.

This module handles downloading and extracting standalone Python builds from
the astral-sh/python-build-standalone project, providing a portable Python
environment that doesn't depend on the host system's Python installation.

The bundled Python is installed to /opt/python and used by the agent runtime.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable


# Latest stable release tag
DEFAULT_RELEASE = "20260114"

# Base URL for python-build-standalone releases
GITHUB_RELEASE_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download"
)


class PythonVersion(str, Enum):
    """Supported Python versions."""
    
    PYTHON_3_12 = "3.12"
    PYTHON_3_13 = "3.13"
    
    # Default version for Doomsday OS
    DEFAULT = "3.13"


class Architecture(str, Enum):
    """Supported CPU architectures."""
    
    X86_64 = "x86_64"
    AARCH64 = "aarch64"


class Platform(str, Enum):
    """Supported platforms."""
    
    LINUX_GNU = "unknown-linux-gnu"
    LINUX_MUSL = "unknown-linux-musl"


@dataclass
class PythonBundleConfig:
    """Configuration for Python bundle download and extraction."""
    
    # Python version to bundle
    version: str = PythonVersion.DEFAULT.value
    
    # Release tag from python-build-standalone
    release: str = DEFAULT_RELEASE
    
    # Target architecture
    architecture: Architecture = Architecture.X86_64
    
    # Target platform (gnu or musl)
    platform: Platform = Platform.LINUX_GNU
    
    # Use stripped version (smaller, no debug symbols)
    stripped: bool = True
    
    # Installation path inside the image
    install_path: Path = Path("/opt/python")
    
    @property
    def cpython_version(self) -> str:
        """Get the CPython version string for the release."""
        # Map Python version to specific CPython release version
        version_map = {
            "3.12": "3.12.9",
            "3.13": "3.13.11",
        }
        return version_map.get(self.version, f"{self.version}.0")
    
    @property
    def archive_name(self) -> str:
        """Get the archive filename for this configuration."""
        suffix = "_stripped" if self.stripped else ""
        arch = self.architecture.value
        plat = self.platform.value
        version = self.cpython_version
        release = self.release
        
        return f"cpython-{version}+{release}-{arch}-{plat}-install_only{suffix}.tar.gz"
    
    @property
    def download_url(self) -> str:
        """Get the full download URL for this configuration."""
        return f"{GITHUB_RELEASE_URL}/{self.release}/{self.archive_name}"
    
    @property
    def expected_size_mb(self) -> float:
        """Get the expected download size in MB (approximate)."""
        # Approximate sizes based on architecture and stripped status
        if self.stripped:
            if self.architecture == Architecture.X86_64:
                return 30.0  # ~30MB for x86_64 stripped
            return 28.0  # ~28MB for aarch64 stripped
        else:
            if self.architecture == Architecture.X86_64:
                return 45.0  # ~45MB for x86_64 full
            return 42.0  # ~42MB for aarch64 full


@dataclass
class PythonBundleResult:
    """Result of a Python bundle operation."""
    
    success: bool
    install_path: Path | None = None
    python_executable: Path | None = None
    error: str | None = None
    download_size_bytes: int = 0
    extracted_size_bytes: int = 0


def get_python_bundle_url(config: PythonBundleConfig | None = None) -> str:
    """
    Get the download URL for a Python standalone build.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        
    Returns:
        Full URL to download the Python bundle
    """
    if config is None:
        config = PythonBundleConfig()
    
    return config.download_url


def get_python_bundle_filename(config: PythonBundleConfig | None = None) -> str:
    """
    Get the filename for a Python standalone build archive.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        
    Returns:
        Archive filename
    """
    if config is None:
        config = PythonBundleConfig()
    
    return config.archive_name


def generate_python_env_script(config: PythonBundleConfig | None = None) -> str:
    """
    Generate a shell script to set up Python environment variables.
    
    This script is sourced to add the bundled Python to PATH and set
    proper environment variables for the agent runtime.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        
    Returns:
        Shell script content
    """
    if config is None:
        config = PythonBundleConfig()
    
    install_path = config.install_path
    
    return f"""#!/bin/bash
# Python environment setup for Doomsday OS
# This script sets up the bundled Python environment.
# Source this file: . /etc/profile.d/doomsday-python.sh

# Bundled Python installation path
export DOOMSDAY_PYTHON_HOME="{install_path}"

# Add Python to PATH (prepend to override system Python)
export PATH="{install_path}/bin:$PATH"

# Set Python home for the bundled installation
export PYTHONHOME="{install_path}"

# Ensure pip uses the bundled Python's site-packages
export PYTHONUSERBASE="{install_path}"

# Disable user site-packages to ensure isolation
export PYTHONNOUSERSITE=1
"""


def generate_python_venv_setup_script(
    config: PythonBundleConfig | None = None,
    venv_path: Path = Path("/opt/doomsday/venv"),
    requirements: list[str] | None = None,
) -> str:
    """
    Generate a script to create a virtual environment and install dependencies.
    
    This script is run during first boot to set up the agent runtime environment.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        venv_path: Path where the virtual environment will be created
        requirements: List of pip requirements to install
        
    Returns:
        Shell script content
    """
    if config is None:
        config = PythonBundleConfig()
    
    if requirements is None:
        requirements = [
            "typer[all]>=0.9.0",
            "rich>=13.7.0",
            "httpx>=0.26.0",
            "pydantic>=2.5.0",
            "tomli>=2.0.0",
            "fastapi>=0.109.0",
            "uvicorn>=0.27.0",
            "ollama>=0.1.0",
            "aiosqlite>=0.19.0",
        ]
    
    install_path = config.install_path
    requirements_str = "\n".join(f'    "{req}"' for req in requirements)
    
    return f"""#!/bin/bash
# Virtual environment setup for Doomsday OS Agent Runtime
# This script creates a venv and installs dependencies.

set -e

PYTHON="{install_path}/bin/python3"
VENV_PATH="{venv_path}"

echo "Setting up Doomsday OS agent runtime environment..."

# Ensure bundled Python exists
if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Bundled Python not found at $PYTHON"
    exit 1
fi

# Create virtual environment
if [[ ! -d "$VENV_PATH" ]]; then
    echo "Creating virtual environment at $VENV_PATH..."
    "$PYTHON" -m venv "$VENV_PATH"
fi

# Activate venv and upgrade pip
source "$VENV_PATH/bin/activate"
pip install --upgrade pip

# Install dependencies
echo "Installing runtime dependencies..."
pip install \\
{requirements_str}

# Install doomsday package if available
if [[ -f "/opt/doomsday/requirements.txt" ]]; then
    echo "Installing from requirements.txt..."
    pip install -r /opt/doomsday/requirements.txt
fi

# Create marker file to indicate setup is complete
touch "$VENV_PATH/.setup-complete"

echo "Runtime environment setup complete."
"""


def generate_python_install_script(config: PythonBundleConfig | None = None) -> str:
    """
    Generate a post-installation script to extract Python bundle.
    
    This script is run during image build (mkosi post-install) to extract
    the Python bundle to its final location.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        
    Returns:
        Shell script content
    """
    if config is None:
        config = PythonBundleConfig()
    
    install_path = config.install_path
    archive_name = config.archive_name
    
    return f"""#!/bin/bash
# Python bundle extraction script for Doomsday OS
# This script extracts the bundled Python during image build.

set -e

ARCHIVE="/tmp/{archive_name}"
INSTALL_PATH="{install_path}"

echo "Extracting Python bundle..."

# Create installation directory
mkdir -p "$INSTALL_PATH"

# Extract the archive
# python-build-standalone archives contain a 'python' directory at root
if [[ -f "$ARCHIVE" ]]; then
    tar -xzf "$ARCHIVE" -C "$INSTALL_PATH" --strip-components=1
    echo "Python extracted to $INSTALL_PATH"
    
    # Verify installation
    if [[ -x "$INSTALL_PATH/bin/python3" ]]; then
        echo "Python version: $("$INSTALL_PATH/bin/python3" --version)"
    else
        echo "WARNING: Python executable not found after extraction"
        exit 1
    fi
    
    # Clean up archive
    rm -f "$ARCHIVE"
else
    echo "WARNING: Python archive not found at $ARCHIVE"
    echo "Python will need to be downloaded during first boot."
fi
"""


def generate_python_download_script(config: PythonBundleConfig | None = None) -> str:
    """
    Generate a script to download Python bundle if not present.
    
    This script is used as a fallback if Python wasn't bundled during image build.
    It downloads the Python bundle during first boot.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        
    Returns:
        Shell script content
    """
    if config is None:
        config = PythonBundleConfig()
    
    install_path = config.install_path
    download_url = config.download_url
    archive_name = config.archive_name
    
    return f"""#!/bin/bash
# Python bundle download script for Doomsday OS
# This script downloads Python if it wasn't bundled during image build.

set -e

INSTALL_PATH="{install_path}"
DOWNLOAD_URL="{download_url}"
ARCHIVE="/tmp/{archive_name}"

# Check if Python is already installed
if [[ -x "$INSTALL_PATH/bin/python3" ]]; then
    echo "Python already installed at $INSTALL_PATH"
    exit 0
fi

echo "Downloading Python standalone build..."
echo "URL: $DOWNLOAD_URL"

# Download with curl (preferred) or wget (fallback)
if command -v curl &>/dev/null; then
    curl -L -o "$ARCHIVE" "$DOWNLOAD_URL"
elif command -v wget &>/dev/null; then
    wget -O "$ARCHIVE" "$DOWNLOAD_URL"
else
    echo "ERROR: Neither curl nor wget available"
    exit 1
fi

# Create installation directory
mkdir -p "$INSTALL_PATH"

# Extract the archive
echo "Extracting Python..."
tar -xzf "$ARCHIVE" -C "$INSTALL_PATH" --strip-components=1

# Verify installation
if [[ -x "$INSTALL_PATH/bin/python3" ]]; then
    echo "Python installed successfully."
    echo "Version: $("$INSTALL_PATH/bin/python3" --version)"
else
    echo "ERROR: Python installation failed"
    exit 1
fi

# Clean up
rm -f "$ARCHIVE"
"""


def get_all_python_bundle_files(
    config: PythonBundleConfig | None = None,
    venv_path: Path = Path("/opt/doomsday/venv"),
) -> dict[str, str]:
    """
    Get all files needed for Python bundling.
    
    Returns a dictionary mapping file paths (relative to mkosi.extra root)
    to their content.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        venv_path: Path for the virtual environment
        
    Returns:
        Dictionary of {path: content} for all Python bundle files
    """
    if config is None:
        config = PythonBundleConfig()
    
    files = {}
    
    # Environment setup script (sourced by shells)
    files["etc/profile.d/doomsday-python.sh"] = generate_python_env_script(config)
    
    # Post-install extraction script
    files["usr/local/bin/doomsday-extract-python"] = generate_python_install_script(config)
    
    # Download script (fallback)
    files["usr/local/bin/doomsday-download-python"] = generate_python_download_script(config)
    
    # Venv setup script
    files["usr/local/bin/doomsday-setup-venv"] = generate_python_venv_setup_script(
        config, venv_path
    )
    
    return files


def calculate_bundle_size(config: PythonBundleConfig | None = None) -> dict[str, float]:
    """
    Calculate estimated storage requirements for Python bundle.
    
    Args:
        config: Bundle configuration (uses defaults if not provided)
        
    Returns:
        Dictionary with size estimates in MB:
        - download: Archive download size
        - installed: Extracted Python size
        - venv: Virtual environment (estimated)
        - total: Total estimated size
    """
    if config is None:
        config = PythonBundleConfig()
    
    # Base sizes (approximate)
    download_size = config.expected_size_mb
    
    # Extracted size is ~2x compressed size for stripped, ~3x for full
    if config.stripped:
        installed_size = download_size * 2.0
    else:
        installed_size = download_size * 3.0
    
    # Virtual environment with dependencies (estimated)
    venv_size = 100.0  # ~100MB for typical deps
    
    return {
        "download": download_size,
        "installed": installed_size,
        "venv": venv_size,
        "total": installed_size + venv_size,
    }
