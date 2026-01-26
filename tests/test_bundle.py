"""
Tests for the Doomsday bundle module.

Tests the fat binary building functionality including:
- BundleManifest schema and serialization
- BundleBuilder staging and archive creation
- ComponentManager specifications
"""

import json
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from doomsday.bundle import (
    BundleManifest,
    ComponentInfo,
    PythonComponent,
    BinaryComponent,
    WebUIComponent,
    AgentComponent,
    BundleBuilder,
    ComponentManager,
    ComponentSpec,
    PYTHON_STANDALONE,
    OLLAMA,
    KIWIX_TOOLS,
)


# =============================================================================
# BundleManifest Tests
# =============================================================================

class TestComponentInfo:
    """Tests for ComponentInfo base class."""
    
    def test_create_component_info(self):
        """Test creating a basic ComponentInfo."""
        info = ComponentInfo(
            name="Test Component",
            version="1.0.0",
            path="test/path",
            size_bytes=1000,
            blake3="abc123",
        )
        
        assert info.name == "Test Component"
        assert info.version == "1.0.0"
        assert info.path == "test/path"
        assert info.size_bytes == 1000
        assert info.blake3 == "abc123"
    
    def test_component_info_immutable(self):
        """Test that ComponentInfo is immutable (frozen)."""
        info = ComponentInfo(
            name="Test",
            version="1.0",
            path="test",
            size_bytes=100,
            blake3="hash",
        )
        
        with pytest.raises(Exception):  # ValidationError for frozen model
            info.name = "Changed"


class TestPythonComponent:
    """Tests for PythonComponent."""
    
    def test_create_python_component(self):
        """Test creating a PythonComponent."""
        comp = PythonComponent(
            name="Python Standalone",
            version="3.12.8",
            python_version="3.12.8",
            path="python",
            size_bytes=50_000_000,
            blake3="hash123",
            platform="x86_64-unknown-linux-gnu",
            installed_packages=["fastapi", "uvicorn"],
        )
        
        assert comp.python_version == "3.12.8"
        assert comp.platform == "x86_64-unknown-linux-gnu"
        assert "fastapi" in comp.installed_packages
    
    def test_python_component_defaults(self):
        """Test default values for PythonComponent."""
        comp = PythonComponent(
            name="Python",
            version="3.12",
            python_version="3.12.0",
            path="python",
            size_bytes=1000,
            blake3="hash",
        )
        
        assert comp.build_type == "standalone"
        assert comp.platform == "x86_64-unknown-linux-gnu"
        assert comp.installed_packages == []


class TestBinaryComponent:
    """Tests for BinaryComponent."""
    
    def test_create_binary_component(self):
        """Test creating a BinaryComponent."""
        comp = BinaryComponent(
            name="ollama",
            version="0.5.0",
            path="bin/ollama",
            size_bytes=100_000_000,
            blake3="hash456",
            binary_name="ollama",
            binary_type="ollama",
        )
        
        assert comp.binary_name == "ollama"
        assert comp.binary_type == "ollama"
    
    def test_binary_component_types(self):
        """Test valid binary types."""
        for binary_type in ["ollama", "kiwix-serve", "kiwix-manage", "tui"]:
            comp = BinaryComponent(
                name=binary_type,
                version="1.0",
                path=f"bin/{binary_type}",
                size_bytes=100,
                blake3="hash",
                binary_name=binary_type,
                binary_type=binary_type,
            )
            assert comp.binary_type == binary_type


class TestBundleManifest:
    """Tests for BundleManifest."""
    
    def test_create_empty_manifest(self):
        """Test creating an empty manifest."""
        manifest = BundleManifest(version="4.0.0")
        
        assert manifest.version == "4.0.0"
        assert manifest.python is None
        assert manifest.binaries == []
        assert manifest.webui is None
        assert manifest.agents is None
    
    def test_manifest_with_components(self):
        """Test manifest with all components."""
        python = PythonComponent(
            name="Python",
            version="3.12.8",
            python_version="3.12.8",
            path="python",
            size_bytes=50_000_000,
            blake3="python_hash",
        )
        
        ollama = BinaryComponent(
            name="ollama",
            version="0.5.0",
            path="bin/ollama",
            size_bytes=100_000_000,
            blake3="ollama_hash",
            binary_name="ollama",
            binary_type="ollama",
        )
        
        manifest = BundleManifest(
            version="4.0.0",
            python=python,
            binaries=[ollama],
        )
        
        assert manifest.python.python_version == "3.12.8"
        assert len(manifest.binaries) == 1
        assert manifest.binaries[0].binary_type == "ollama"
    
    def test_get_component_versions(self):
        """Test getting component versions dictionary."""
        manifest = BundleManifest(
            version="4.0.0",
            python=PythonComponent(
                name="Python",
                version="3.12.8",
                python_version="3.12.8",
                path="python",
                size_bytes=1000,
                blake3="hash",
            ),
            binaries=[
                BinaryComponent(
                    name="ollama",
                    version="0.5.0",
                    path="bin/ollama",
                    size_bytes=1000,
                    blake3="hash",
                    binary_name="ollama",
                    binary_type="ollama",
                ),
            ],
        )
        
        versions = manifest.get_component_versions()
        
        assert versions["doomsday"] == "4.0.0"
        assert versions["python"] == "3.12.8"
        assert versions["ollama"] == "0.5.0"
    
    def test_get_binary(self):
        """Test getting a binary by type."""
        manifest = BundleManifest(
            version="4.0.0",
            binaries=[
                BinaryComponent(
                    name="ollama",
                    version="0.5.0",
                    path="bin/ollama",
                    size_bytes=1000,
                    blake3="hash",
                    binary_name="ollama",
                    binary_type="ollama",
                ),
                BinaryComponent(
                    name="kiwix-serve",
                    version="3.8.1",
                    path="bin/kiwix-serve",
                    size_bytes=1000,
                    blake3="hash",
                    binary_name="kiwix-serve",
                    binary_type="kiwix-serve",
                ),
            ],
        )
        
        ollama = manifest.get_binary("ollama")
        assert ollama is not None
        assert ollama.version == "0.5.0"
        
        kiwix = manifest.get_binary("kiwix-serve")
        assert kiwix is not None
        assert kiwix.version == "3.8.1"
        
        missing = manifest.get_binary("nonexistent")
        assert missing is None
    
    def test_manifest_json_serialization(self):
        """Test serializing manifest to JSON."""
        manifest = BundleManifest(
            version="4.0.0",
            python=PythonComponent(
                name="Python",
                version="3.12.8",
                python_version="3.12.8",
                path="python",
                size_bytes=50_000_000,
                blake3="hash",
            ),
        )
        
        json_str = manifest.to_json()
        
        # Verify it's valid JSON
        data = json.loads(json_str)
        assert data["version"] == "4.0.0"
        assert data["python"]["python_version"] == "3.12.8"
    
    def test_manifest_json_deserialization(self):
        """Test deserializing manifest from JSON."""
        original = BundleManifest(
            version="4.0.0",
            python=PythonComponent(
                name="Python",
                version="3.12.8",
                python_version="3.12.8",
                path="python",
                size_bytes=50_000_000,
                blake3="hash",
            ),
        )
        
        json_str = original.to_json()
        restored = BundleManifest.from_json(json_str)
        
        assert restored.version == original.version
        assert restored.python.python_version == original.python.python_version
    
    def test_manifest_save_and_load(self, tmp_path: Path):
        """Test saving and loading manifest from file."""
        manifest = BundleManifest(
            version="4.0.0",
            total_size_bytes=150_000_000,
        )
        
        path = tmp_path / "manifest.json"
        manifest.save(path)
        
        assert path.exists()
        
        loaded = BundleManifest.load(path)
        assert loaded.version == "4.0.0"
        assert loaded.total_size_bytes == 150_000_000


# =============================================================================
# ComponentSpec Tests
# =============================================================================

class TestComponentSpec:
    """Tests for ComponentSpec and default specifications."""
    
    def test_create_component_spec(self):
        """Test creating a ComponentSpec."""
        spec = ComponentSpec(
            name="Test",
            version="1.0.0",
            url="https://example.com/test.tar.gz",
            filename="test.tar.gz",
            size_bytes=1000,
            blake3="hash",
            component_type="python",
        )
        
        assert spec.name == "Test"
        assert spec.component_type == "python"
        assert not spec.extract
    
    def test_python_standalone_spec(self):
        """Test the default Python standalone spec."""
        assert PYTHON_STANDALONE.component_type == "python"
        assert PYTHON_STANDALONE.extract is True
        assert "python-build-standalone" in PYTHON_STANDALONE.url
    
    def test_ollama_spec(self):
        """Test the default Ollama spec."""
        assert OLLAMA.component_type == "ollama"
        assert OLLAMA.extract is False
        assert "ollama" in OLLAMA.url.lower()
    
    def test_kiwix_tools_spec(self):
        """Test the default Kiwix tools spec."""
        assert KIWIX_TOOLS.component_type == "kiwix"
        assert KIWIX_TOOLS.extract is True
        assert KIWIX_TOOLS.binaries is not None
        assert "kiwix-serve" in KIWIX_TOOLS.binaries
        assert "kiwix-manage" in KIWIX_TOOLS.binaries


# =============================================================================
# ComponentManager Tests
# =============================================================================

class TestComponentManager:
    """Tests for ComponentManager."""
    
    def test_create_manager(self, tmp_path: Path):
        """Test creating a ComponentManager."""
        manager = ComponentManager(cache_dir=tmp_path / "cache")
        
        assert manager.cache_dir == tmp_path / "cache"
        assert manager.cache_dir.exists()
    
    def test_default_cache_dir(self):
        """Test default cache directory."""
        manager = ComponentManager()
        
        expected = Path.home() / ".cache" / "doomsday" / "downloads"
        assert manager.cache_dir == expected


# =============================================================================
# BundleBuilder Tests
# =============================================================================

class TestBundleBuilder:
    """Tests for BundleBuilder."""
    
    def test_create_builder(self, tmp_path: Path):
        """Test creating a BundleBuilder."""
        builder = BundleBuilder(
            output_dir=tmp_path / "output",
            cache_dir=tmp_path / "cache",
            version="4.0.0",
        )
        
        assert builder.output_dir == tmp_path / "output"
        assert builder.cache_dir == tmp_path / "cache"
        assert builder.version == "4.0.0"
    
    def test_progress_callback(self, tmp_path: Path):
        """Test setting progress callback."""
        builder = BundleBuilder(output_dir=tmp_path)
        
        progress_calls = []
        
        def callback(stage: str, progress: float):
            progress_calls.append((stage, progress))
        
        builder.set_progress_callback(callback)
        builder._report_progress("Test stage", 0.5)
        
        assert len(progress_calls) == 1
        assert progress_calls[0] == ("Test stage", 0.5)
    
    @pytest.mark.asyncio
    async def test_stage_app(self, tmp_path: Path):
        """Test staging application source code."""
        builder = BundleBuilder(output_dir=tmp_path, version="4.0.0")
        builder._staging_dir = tmp_path / "staging"
        builder._staging_dir.mkdir()
        builder._manifest = BundleManifest(version="4.0.0")
        
        await builder._stage_app()
        
        app_dir = builder._staging_dir / "app" / "doomsday"
        assert app_dir.exists()
        
        # Check that __init__.py was copied
        assert (app_dir / "__init__.py").exists()
        
        # Check that manifest was updated
        assert builder._manifest.app_path == "app/doomsday"
        assert builder._manifest.app_size_bytes > 0
    
    @pytest.mark.asyncio
    async def test_stage_agents(self, tmp_path: Path):
        """Test staging agents directory."""
        builder = BundleBuilder(output_dir=tmp_path, version="4.0.0")
        builder._staging_dir = tmp_path / "staging"
        builder._staging_dir.mkdir()
        builder._manifest = BundleManifest(version="4.0.0")
        
        await builder._stage_agents(None)
        
        agents_dir = builder._staging_dir / "agents"
        assert agents_dir.exists()


class TestArchiveMarker:
    """Tests for archive marker constant."""
    
    def test_archive_marker_length(self):
        """Test that archive marker has expected length."""
        from doomsday.bundle.builder import ARCHIVE_MARKER
        
        # The marker is "__DOOMSDAY_ARCHIVE__" = 20 bytes
        assert len(ARCHIVE_MARKER) == 20
    
    def test_archive_marker_content(self):
        """Test archive marker content."""
        from doomsday.bundle.builder import ARCHIVE_MARKER
        
        assert ARCHIVE_MARKER == b"__DOOMSDAY_ARCHIVE__"
