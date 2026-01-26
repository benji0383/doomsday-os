"""Tests for the Python bundling module."""

import pytest

from doomsday.image.python_bundle import (
    Architecture,
    Platform,
    PythonBundleConfig,
    PythonVersion,
    calculate_bundle_size,
    generate_python_download_script,
    generate_python_env_script,
    generate_python_install_script,
    generate_python_venv_setup_script,
    get_all_python_bundle_files,
    get_python_bundle_filename,
    get_python_bundle_url,
    DEFAULT_RELEASE,
    GITHUB_RELEASE_URL,
)


# --- PythonBundleConfig tests ---

class TestPythonBundleConfig:
    """Tests for PythonBundleConfig dataclass."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = PythonBundleConfig()
        
        assert config.version == "3.13"
        assert config.release == DEFAULT_RELEASE
        assert config.architecture == Architecture.X86_64
        assert config.platform == Platform.LINUX_GNU
        assert config.stripped is True
        assert str(config.install_path) == "/opt/python"
    
    def test_custom_config(self):
        """Test custom configuration."""
        config = PythonBundleConfig(
            version="3.12",
            architecture=Architecture.AARCH64,
            platform=Platform.LINUX_MUSL,
            stripped=False,
        )
        
        assert config.version == "3.12"
        assert config.architecture == Architecture.AARCH64
        assert config.platform == Platform.LINUX_MUSL
        assert config.stripped is False
    
    def test_cpython_version_mapping(self):
        """Test CPython version string generation."""
        config_3_12 = PythonBundleConfig(version="3.12")
        config_3_13 = PythonBundleConfig(version="3.13")
        
        assert config_3_12.cpython_version == "3.12.9"
        assert config_3_13.cpython_version == "3.13.11"
    
    def test_archive_name_stripped(self):
        """Test archive filename generation for stripped build."""
        config = PythonBundleConfig(
            version="3.13",
            release="20260114",
            stripped=True,
        )
        
        expected = "cpython-3.13.11+20260114-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
        assert config.archive_name == expected
    
    def test_archive_name_full(self):
        """Test archive filename generation for full build."""
        config = PythonBundleConfig(
            version="3.13",
            release="20260114",
            stripped=False,
        )
        
        expected = "cpython-3.13.11+20260114-x86_64-unknown-linux-gnu-install_only.tar.gz"
        assert config.archive_name == expected
    
    def test_archive_name_aarch64(self):
        """Test archive filename for aarch64 architecture."""
        config = PythonBundleConfig(
            architecture=Architecture.AARCH64,
        )
        
        assert "aarch64" in config.archive_name
        assert "x86_64" not in config.archive_name
    
    def test_archive_name_musl(self):
        """Test archive filename for musl platform."""
        config = PythonBundleConfig(
            platform=Platform.LINUX_MUSL,
        )
        
        assert "unknown-linux-musl" in config.archive_name
        assert "unknown-linux-gnu" not in config.archive_name
    
    def test_download_url(self):
        """Test download URL generation."""
        config = PythonBundleConfig()
        
        url = config.download_url
        
        assert url.startswith(GITHUB_RELEASE_URL)
        assert config.release in url
        assert config.archive_name in url
    
    def test_expected_size_stripped_x86(self):
        """Test expected size for stripped x86_64 build."""
        config = PythonBundleConfig(
            architecture=Architecture.X86_64,
            stripped=True,
        )
        
        assert config.expected_size_mb == 30.0
    
    def test_expected_size_full_aarch64(self):
        """Test expected size for full aarch64 build."""
        config = PythonBundleConfig(
            architecture=Architecture.AARCH64,
            stripped=False,
        )
        
        assert config.expected_size_mb == 42.0


# --- URL and filename functions tests ---

class TestURLAndFilenameHelpers:
    """Tests for URL and filename helper functions."""
    
    def test_get_python_bundle_url_default(self):
        """Test getting URL with default config."""
        url = get_python_bundle_url()
        
        assert url.startswith("https://github.com/astral-sh/python-build-standalone")
        assert "install_only" in url
        assert ".tar.gz" in url
    
    def test_get_python_bundle_url_custom(self):
        """Test getting URL with custom config."""
        config = PythonBundleConfig(
            version="3.12",
            architecture=Architecture.AARCH64,
        )
        url = get_python_bundle_url(config)
        
        assert "aarch64" in url
        assert "3.12" in url
    
    def test_get_python_bundle_filename_default(self):
        """Test getting filename with default config."""
        filename = get_python_bundle_filename()
        
        assert filename.startswith("cpython-")
        assert filename.endswith(".tar.gz")
        assert "x86_64" in filename
    
    def test_get_python_bundle_filename_custom(self):
        """Test getting filename with custom config."""
        config = PythonBundleConfig(
            platform=Platform.LINUX_MUSL,
        )
        filename = get_python_bundle_filename(config)
        
        assert "linux-musl" in filename


# --- Script generation tests ---

class TestPythonEnvScript:
    """Tests for Python environment setup script generation."""
    
    def test_generate_python_env_script_default(self):
        """Test environment script with default config."""
        script = generate_python_env_script()
        
        assert "#!/bin/bash" in script
        assert "DOOMSDAY_PYTHON_HOME" in script
        assert "/opt/python" in script
        assert "export PATH=" in script
        assert "export PYTHONHOME=" in script
        assert "PYTHONNOUSERSITE=1" in script
    
    def test_generate_python_env_script_custom_path(self):
        """Test environment script with custom install path."""
        from pathlib import Path
        
        config = PythonBundleConfig(install_path=Path("/custom/python"))
        script = generate_python_env_script(config)
        
        assert "/custom/python" in script
        assert "/opt/python" not in script


class TestPythonVenvSetupScript:
    """Tests for Python venv setup script generation."""
    
    def test_generate_venv_setup_script_default(self):
        """Test venv setup script with default config."""
        script = generate_python_venv_setup_script()
        
        assert "#!/bin/bash" in script
        assert "set -e" in script
        assert "-m venv" in script
        assert "pip install" in script
        assert "fastapi" in script
        assert "uvicorn" in script
        assert ".setup-complete" in script
    
    def test_generate_venv_setup_script_custom_requirements(self):
        """Test venv setup script with custom requirements."""
        from pathlib import Path
        
        requirements = ["requests>=2.0.0", "flask>=2.0.0"]
        script = generate_python_venv_setup_script(
            venv_path=Path("/custom/venv"),
            requirements=requirements,
        )
        
        assert "/custom/venv" in script
        assert "requests" in script
        assert "flask" in script
        assert "fastapi" not in script


class TestPythonInstallScript:
    """Tests for Python installation script generation."""
    
    def test_generate_install_script_default(self):
        """Test install script with default config."""
        script = generate_python_install_script()
        
        assert "#!/bin/bash" in script
        assert "set -e" in script
        assert "tar -xzf" in script
        assert "--strip-components=1" in script
        assert "/opt/python" in script
        assert "python3" in script  # Checks for python3 binary
    
    def test_generate_install_script_custom_path(self):
        """Test install script with custom install path."""
        from pathlib import Path
        
        config = PythonBundleConfig(install_path=Path("/custom/python"))
        script = generate_python_install_script(config)
        
        assert "/custom/python" in script


class TestPythonDownloadScript:
    """Tests for Python download script generation."""
    
    def test_generate_download_script_default(self):
        """Test download script with default config."""
        script = generate_python_download_script()
        
        assert "#!/bin/bash" in script
        assert "set -e" in script
        assert "curl" in script
        assert "wget" in script
        assert "github.com/astral-sh/python-build-standalone" in script
        assert "tar -xzf" in script
    
    def test_generate_download_script_has_url(self):
        """Test download script contains correct URL."""
        config = PythonBundleConfig()
        script = generate_python_download_script(config)
        
        assert config.download_url in script


# --- Bundle files tests ---

class TestGetAllPythonBundleFiles:
    """Tests for getting all Python bundle files."""
    
    def test_get_all_files_returns_dict(self):
        """Test that get_all_python_bundle_files returns a dict."""
        files = get_all_python_bundle_files()
        
        assert isinstance(files, dict)
        assert len(files) > 0
    
    def test_get_all_files_expected_paths(self):
        """Test that expected file paths are returned."""
        files = get_all_python_bundle_files()
        
        expected_paths = [
            "etc/profile.d/doomsday-python.sh",
            "usr/local/bin/doomsday-extract-python",
            "usr/local/bin/doomsday-download-python",
            "usr/local/bin/doomsday-setup-venv",
        ]
        
        for path in expected_paths:
            assert path in files, f"Expected {path} in files"
    
    def test_get_all_files_content_is_string(self):
        """Test that all file contents are strings."""
        files = get_all_python_bundle_files()
        
        for path, content in files.items():
            assert isinstance(content, str), f"Content for {path} should be string"
            assert len(content) > 0, f"Content for {path} should not be empty"
    
    def test_get_all_files_scripts_have_shebang(self):
        """Test that script files have proper shebang."""
        files = get_all_python_bundle_files()
        
        script_paths = [
            "usr/local/bin/doomsday-extract-python",
            "usr/local/bin/doomsday-download-python",
            "usr/local/bin/doomsday-setup-venv",
        ]
        
        for path in script_paths:
            content = files[path]
            assert content.startswith("#!/bin/bash"), f"{path} should start with shebang"


# --- Size calculation tests ---

class TestCalculateBundleSize:
    """Tests for bundle size calculation."""
    
    def test_calculate_size_default(self):
        """Test size calculation with default config."""
        sizes = calculate_bundle_size()
        
        assert "download" in sizes
        assert "installed" in sizes
        assert "venv" in sizes
        assert "total" in sizes
        
        assert sizes["download"] > 0
        assert sizes["installed"] > sizes["download"]
        assert sizes["total"] == sizes["installed"] + sizes["venv"]
    
    def test_calculate_size_stripped_smaller(self):
        """Test that stripped build has smaller installed size."""
        config_stripped = PythonBundleConfig(stripped=True)
        config_full = PythonBundleConfig(stripped=False)
        
        sizes_stripped = calculate_bundle_size(config_stripped)
        sizes_full = calculate_bundle_size(config_full)
        
        assert sizes_stripped["installed"] < sizes_full["installed"]
    
    def test_calculate_size_reasonable_values(self):
        """Test that calculated sizes are reasonable."""
        sizes = calculate_bundle_size()
        
        # Download should be 20-50 MB
        assert 20 <= sizes["download"] <= 50
        
        # Installed should be 40-150 MB
        assert 40 <= sizes["installed"] <= 150
        
        # Venv should be ~100 MB
        assert 50 <= sizes["venv"] <= 200
        
        # Total should be 100-300 MB
        assert 100 <= sizes["total"] <= 300


# --- Enum tests ---

class TestEnums:
    """Tests for enumerations."""
    
    def test_python_version_enum(self):
        """Test PythonVersion enum values."""
        assert PythonVersion.PYTHON_3_12.value == "3.12"
        assert PythonVersion.PYTHON_3_13.value == "3.13"
        assert PythonVersion.DEFAULT.value == "3.13"
    
    def test_architecture_enum(self):
        """Test Architecture enum values."""
        assert Architecture.X86_64.value == "x86_64"
        assert Architecture.AARCH64.value == "aarch64"
    
    def test_platform_enum(self):
        """Test Platform enum values."""
        assert Platform.LINUX_GNU.value == "unknown-linux-gnu"
        assert Platform.LINUX_MUSL.value == "unknown-linux-musl"
