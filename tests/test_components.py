"""
Tests for the component downloader.

Tests ComponentDownloader and related functionality for downloading
binary components (Python, Ollama, kiwix-tools) for the fat binary build.
"""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import tempfile
import tarfile
import os

import pytest

from doomsday.download.components import (
    ComponentDownloader,
    ComponentDownloadResult,
    download_components,
    get_current_platform,
)
from doomsday.config.catalog import ComponentEntry, Catalog


# ============================================================================
# Platform Detection Tests
# ============================================================================


class TestGetCurrentPlatform:
    """Tests for platform detection."""
    
    def test_returns_string(self):
        """Test that get_current_platform returns a string."""
        platform = get_current_platform()
        assert isinstance(platform, str)
    
    def test_valid_platform_format(self):
        """Test that platform string has valid format."""
        platform = get_current_platform()
        assert platform in ("linux-x86_64", "linux-aarch64")
    
    @patch("platform.system")
    @patch("platform.machine")
    def test_linux_x86_64(self, mock_machine, mock_system):
        """Test detection of linux-x86_64."""
        mock_system.return_value = "Linux"
        mock_machine.return_value = "x86_64"
        
        platform = get_current_platform()
        assert platform == "linux-x86_64"
    
    @patch("platform.system")
    @patch("platform.machine")
    def test_linux_aarch64(self, mock_machine, mock_system):
        """Test detection of linux-aarch64."""
        mock_system.return_value = "Linux"
        mock_machine.return_value = "aarch64"
        
        platform = get_current_platform()
        assert platform == "linux-aarch64"
    
    @patch("platform.system")
    @patch("platform.machine")
    def test_linux_amd64_alias(self, mock_machine, mock_system):
        """Test that amd64 is mapped to x86_64."""
        mock_system.return_value = "Linux"
        mock_machine.return_value = "amd64"
        
        platform = get_current_platform()
        assert platform == "linux-x86_64"
    
    @patch("platform.system")
    @patch("platform.machine")
    def test_linux_arm64_alias(self, mock_machine, mock_system):
        """Test that arm64 is mapped to aarch64."""
        mock_system.return_value = "Linux"
        mock_machine.return_value = "arm64"
        
        platform = get_current_platform()
        assert platform == "linux-aarch64"
    
    @patch("platform.system")
    def test_unsupported_system(self, mock_system):
        """Test that unsupported systems raise an error."""
        mock_system.return_value = "Windows"
        
        with pytest.raises(RuntimeError, match="Unsupported system"):
            get_current_platform()
    
    @patch("platform.system")
    @patch("platform.machine")
    def test_unsupported_architecture(self, mock_machine, mock_system):
        """Test that unsupported architectures raise an error."""
        mock_system.return_value = "Linux"
        mock_machine.return_value = "sparc64"
        
        with pytest.raises(RuntimeError, match="Unsupported architecture"):
            get_current_platform()


# ============================================================================
# ComponentDownloadResult Tests
# ============================================================================


class TestComponentDownloadResult:
    """Tests for ComponentDownloadResult dataclass."""
    
    def test_success_result(self):
        """Test successful result creation."""
        result = ComponentDownloadResult(
            component_id="python",
            success=True,
            download_path=Path("/tmp/python.tar.gz"),
            extract_path=Path("/tmp/python"),
            binaries=[Path("/tmp/python/bin/python3.13")],
        )
        
        assert result.success is True
        assert result.component_id == "python"
        assert result.error is None
    
    def test_failure_result(self):
        """Test failure result creation."""
        result = ComponentDownloadResult(
            component_id="python",
            success=False,
            error="Connection timeout",
        )
        
        assert result.success is False
        assert result.error == "Connection timeout"
        assert result.download_path is None


# ============================================================================
# ComponentDownloader Tests  
# ============================================================================


@pytest.fixture
def sample_catalog():
    """Create a sample catalog with test components."""
    return Catalog(
        zim=[],
        model=[],
        component=[
            ComponentEntry(
                id="test-component",
                name="Test Component",
                description="A test component",
                version="1.0.0",
                platform="linux-x86_64",
                url="https://example.com/test.tar.gz",
                filename="test-component-1.0.0.tar.gz",
                size_mb=10,
                blake3="",
                extract_type="tar.gz",
                binaries=["bin/test-binary"],
            ),
            ComponentEntry(
                id="test-component",
                name="Test Component",
                description="A test component",
                version="1.0.0",
                platform="linux-aarch64",
                url="https://example.com/test-arm.tar.gz",
                filename="test-component-1.0.0-arm.tar.gz",
                size_mb=10,
                blake3="",
                extract_type="tar.gz",
                binaries=["bin/test-binary"],
            ),
        ],
    )


@pytest.fixture
def temp_cache_dir(tmp_path):
    """Create a temporary cache directory."""
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    return cache_dir


class TestComponentDownloader:
    """Tests for ComponentDownloader class."""
    
    @pytest.mark.asyncio
    async def test_context_manager(self, temp_cache_dir, sample_catalog):
        """Test async context manager."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            assert downloader._client is not None
        
        # After exit, client should be None
        assert downloader._client is None
    
    @pytest.mark.asyncio
    async def test_get_component(self, temp_cache_dir, sample_catalog):
        """Test getting a component from catalog."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            
            assert component is not None
            assert component.id == "test-component"
            assert component.platform == "linux-x86_64"
    
    @pytest.mark.asyncio
    async def test_get_component_different_platform(self, temp_cache_dir, sample_catalog):
        """Test getting component for different platform."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-aarch64",
        ) as downloader:
            component = downloader.get_component("test-component")
            
            assert component is not None
            assert component.platform == "linux-aarch64"
    
    @pytest.mark.asyncio
    async def test_get_component_not_found(self, temp_cache_dir, sample_catalog):
        """Test getting a non-existent component."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("nonexistent")
            
            assert component is None
    
    @pytest.mark.asyncio
    async def test_get_all_components(self, temp_cache_dir, sample_catalog):
        """Test getting all components for a platform."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            components = downloader.get_all_components()
            
            assert len(components) == 1
            assert components[0].platform == "linux-x86_64"
    
    @pytest.mark.asyncio
    async def test_get_download_path(self, temp_cache_dir, sample_catalog):
        """Test getting download path for a component."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            path = downloader.get_download_path(component)
            
            assert path == temp_cache_dir / "test-component-1.0.0.tar.gz"
    
    @pytest.mark.asyncio
    async def test_get_extract_path(self, temp_cache_dir, sample_catalog):
        """Test getting extraction path for a component."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            path = downloader.get_extract_path(component)
            
            assert path == temp_cache_dir / "extracted" / "test-component" / "1.0.0"
    
    @pytest.mark.asyncio
    async def test_is_downloaded_false(self, temp_cache_dir, sample_catalog):
        """Test is_downloaded returns False when file doesn't exist."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            is_downloaded = await downloader.is_downloaded(component)
            
            assert is_downloaded is False
    
    @pytest.mark.asyncio
    async def test_is_downloaded_true(self, temp_cache_dir, sample_catalog):
        """Test is_downloaded returns True when file exists."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            
            # Create the file
            download_path = downloader.get_download_path(component)
            download_path.write_bytes(b"test content")
            
            is_downloaded = await downloader.is_downloaded(component)
            assert is_downloaded is True
    
    @pytest.mark.asyncio
    async def test_is_extracted_false(self, temp_cache_dir, sample_catalog):
        """Test is_extracted returns False when not extracted."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            is_extracted = await downloader.is_extracted(component)
            
            assert is_extracted is False
    
    @pytest.mark.asyncio
    async def test_is_extracted_true(self, temp_cache_dir, sample_catalog):
        """Test is_extracted returns True when binaries exist."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            
            # Create the extraction directory with binary
            extract_path = downloader.get_extract_path(component)
            binary_path = extract_path / "bin" / "test-binary"
            binary_path.parent.mkdir(parents=True, exist_ok=True)
            binary_path.write_bytes(b"#!/bin/sh\necho test")
            
            is_extracted = await downloader.is_extracted(component)
            assert is_extracted is True
    
    @pytest.mark.asyncio
    async def test_download_component_not_found(self, temp_cache_dir, sample_catalog):
        """Test downloading a non-existent component."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            result = await downloader.download_component("nonexistent")
            
            assert result.success is False
            assert "not found" in result.error.lower()
    
    @pytest.mark.asyncio
    async def test_download_component_already_cached(self, temp_cache_dir, sample_catalog):
        """Test downloading a component that's already cached."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            
            # Create the cached file
            download_path = downloader.get_download_path(component)
            download_path.write_bytes(b"test content")
            
            result = await downloader.download_component("test-component")
            
            assert result.success is True
            assert result.download_path == download_path
    
    @pytest.mark.asyncio
    async def test_extract_component_not_found(self, temp_cache_dir, sample_catalog):
        """Test extracting a non-existent component."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            result = await downloader.extract_component("nonexistent")
            
            assert result.success is False
            assert "not found" in result.error.lower()
    
    @pytest.mark.asyncio
    async def test_extract_component_not_downloaded(self, temp_cache_dir, sample_catalog):
        """Test extracting a component that hasn't been downloaded."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            result = await downloader.extract_component("test-component")
            
            assert result.success is False
            assert "not downloaded" in result.error.lower()
    
    @pytest.mark.asyncio
    async def test_extract_component_tar_gz(self, temp_cache_dir, sample_catalog):
        """Test extracting a tar.gz component."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            download_path = downloader.get_download_path(component)
            extract_path = downloader.get_extract_path(component)
            
            # Create a test tar.gz archive
            download_path.parent.mkdir(parents=True, exist_ok=True)
            with tarfile.open(download_path, "w:gz") as tf:
                # Add a binary file
                import io
                binary_content = b"#!/bin/sh\necho test\n"
                tarinfo = tarfile.TarInfo(name="bin/test-binary")
                tarinfo.size = len(binary_content)
                tarinfo.mode = 0o755
                tf.addfile(tarinfo, io.BytesIO(binary_content))
            
            result = await downloader.extract_component("test-component")
            
            assert result.success is True
            assert result.extract_path == extract_path
            assert result.binaries is not None
            assert len(result.binaries) == 1
            
            # Check binary exists and is executable
            binary_path = result.binaries[0]
            assert binary_path.exists()
            assert os.access(binary_path, os.X_OK)
    
    @pytest.mark.asyncio
    async def test_extract_component_already_extracted(self, temp_cache_dir, sample_catalog):
        """Test extracting a component that's already extracted."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            catalog=sample_catalog,
            platform="linux-x86_64",
        ) as downloader:
            component = downloader.get_component("test-component")
            
            # Create the download file (even though we won't use it)
            download_path = downloader.get_download_path(component)
            download_path.parent.mkdir(parents=True, exist_ok=True)
            download_path.write_bytes(b"fake archive")
            
            # Create the extraction directory with binary
            extract_path = downloader.get_extract_path(component)
            binary_path = extract_path / "bin" / "test-binary"
            binary_path.parent.mkdir(parents=True, exist_ok=True)
            binary_path.write_bytes(b"#!/bin/sh\necho test")
            
            result = await downloader.extract_component("test-component")
            
            assert result.success is True
            assert result.extract_path == extract_path


# ============================================================================
# Catalog Integration Tests
# ============================================================================


class TestCatalogIntegration:
    """Tests for loading components from the real catalog."""
    
    @pytest.mark.asyncio
    async def test_load_real_catalog_components(self, temp_cache_dir):
        """Test that the real catalog has expected components."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            platform="linux-x86_64",
        ) as downloader:
            components = downloader.get_all_components()
            
            # Should have python, ollama, kiwix for x86_64
            component_ids = {c.id for c in components}
            assert "python" in component_ids
            assert "ollama" in component_ids
            assert "kiwix" in component_ids
    
    @pytest.mark.asyncio
    async def test_python_component_details(self, temp_cache_dir):
        """Test Python component has expected details."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            platform="linux-x86_64",
        ) as downloader:
            python = downloader.get_component("python")
            
            assert python is not None
            assert "3.13" in python.version
            assert python.extract_type == "tar.gz"
            assert any("python" in b for b in python.binaries)
    
    @pytest.mark.asyncio
    async def test_ollama_component_details(self, temp_cache_dir):
        """Test Ollama component has expected details."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            platform="linux-x86_64",
        ) as downloader:
            ollama = downloader.get_component("ollama")
            
            assert ollama is not None
            assert ollama.extract_type == "tar.zst"
            assert any("ollama" in b for b in ollama.binaries)
    
    @pytest.mark.asyncio
    async def test_kiwix_component_details(self, temp_cache_dir):
        """Test Kiwix component has expected details."""
        async with ComponentDownloader(
            cache_dir=temp_cache_dir,
            platform="linux-x86_64",
        ) as downloader:
            kiwix = downloader.get_component("kiwix")
            
            assert kiwix is not None
            assert kiwix.extract_type == "tar.gz"
            assert any("kiwix-serve" in b for b in kiwix.binaries)
            assert any("kiwix-manage" in b for b in kiwix.binaries)


# ============================================================================
# Convenience Function Tests
# ============================================================================


class TestDownloadComponentsFunction:
    """Tests for the download_components convenience function."""
    
    @pytest.mark.asyncio
    async def test_download_components_empty_list(self, temp_cache_dir):
        """Test download_components with empty list."""
        results = await download_components(
            component_ids=[],
            cache_dir=temp_cache_dir,
            platform="linux-x86_64",
        )
        
        assert results == {}
    
    @pytest.mark.asyncio
    async def test_download_components_not_found(self, temp_cache_dir):
        """Test download_components with non-existent component."""
        results = await download_components(
            component_ids=["nonexistent"],
            cache_dir=temp_cache_dir,
            platform="linux-x86_64",
        )
        
        assert "nonexistent" in results
        assert results["nonexistent"].success is False
