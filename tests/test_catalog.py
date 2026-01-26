"""
Tests for the catalog module.
"""

import pytest
from pathlib import Path

from doomsday.config.catalog import (
    Catalog,
    ZimEntry,
    ModelEntry,
    ComponentEntry,
    load_catalog,
    get_default_catalog,
)


class TestZimEntry:
    """Tests for ZimEntry model."""
    
    def test_create_zim_entry(self):
        """Test creating a ZIM entry."""
        entry = ZimEntry(
            id="test_zim",
            name="Test ZIM",
            description="A test ZIM file",
            url="https://example.com/test.zim",
            size_gb=1.5,
        )
        
        assert entry.id == "test_zim"
        assert entry.name == "Test ZIM"
        assert entry.size_gb == 1.5
        assert entry.language == "en"  # default
        assert entry.recommended_for == []  # default
        assert entry.checksum == ""  # default
    
    def test_zim_entry_with_all_fields(self):
        """Test ZIM entry with all optional fields."""
        entry = ZimEntry(
            id="wiki_medicine",
            name="Wikipedia Medicine",
            description="Medical articles",
            url="https://kiwix.org/wiki_med.zim",
            size_gb=2.1,
            checksum="blake3:abc123",
            recommended_for=["medical"],
            language="en",
        )
        
        assert entry.checksum == "blake3:abc123"
        assert "medical" in entry.recommended_for
        

class TestModelEntry:
    """Tests for ModelEntry model."""
    
    def test_create_model_entry(self):
        """Test creating a model entry."""
        entry = ModelEntry(
            id="qwen2.5:7b",
            name="Qwen 2.5 7B",
            description="A capable model",
            size_gb=4.3,
            min_ram_gb=16,
        )
        
        assert entry.id == "qwen2.5:7b"
        assert entry.min_ram_gb == 16
        assert entry.supports_tools is True  # default
    
    def test_model_entry_without_tools(self):
        """Test model that doesn't support tools."""
        entry = ModelEntry(
            id="old_model:1b",
            name="Old Model",
            size_gb=0.5,
            min_ram_gb=4,
            supports_tools=False,
        )
        
        assert entry.supports_tools is False


class TestComponentEntry:
    """Tests for ComponentEntry model."""
    
    def test_create_component_entry(self):
        """Test creating a component entry."""
        entry = ComponentEntry(
            id="python",
            name="Python Standalone",
            description="Portable Python interpreter",
            version="3.13.11",
            url="https://example.com/python.tar.gz",
            filename="python.tar.gz",
            size_mb=65,
        )
        
        assert entry.id == "python"
        assert entry.name == "Python Standalone"
        assert entry.version == "3.13.11"
        assert entry.platform == "linux-x86_64"  # default
        assert entry.extract_type == "none"  # default
        assert entry.binaries == []  # default
        assert entry.blake3 == ""  # default
    
    def test_component_entry_with_all_fields(self):
        """Test component entry with all fields specified."""
        entry = ComponentEntry(
            id="kiwix",
            name="Kiwix Tools",
            description="ZIM file server",
            version="3.8.1",
            platform="linux-aarch64",
            url="https://download.kiwix.org/kiwix-tools.tar.gz",
            filename="kiwix-tools_linux-aarch64-3.8.1.tar.gz",
            size_mb=19,
            blake3="abc123def456",
            extract_type="tar.gz",
            binaries=["kiwix-serve", "kiwix-manage"],
        )
        
        assert entry.id == "kiwix"
        assert entry.platform == "linux-aarch64"
        assert entry.extract_type == "tar.gz"
        assert len(entry.binaries) == 2
        assert "kiwix-serve" in entry.binaries
        assert entry.blake3 == "abc123def456"
    
    def test_component_entry_ollama(self):
        """Test creating an Ollama component entry."""
        entry = ComponentEntry(
            id="ollama",
            name="Ollama",
            description="LLM server",
            version="0.15.1",
            url="https://github.com/ollama/ollama/releases/download/v0.15.1/ollama-linux-amd64.tar.zst",
            filename="ollama-linux-amd64.tar.zst",
            size_mb=1700,
            extract_type="tar.zst",
            binaries=["bin/ollama"],
        )
        
        assert entry.id == "ollama"
        assert entry.extract_type == "tar.zst"
        assert entry.size_mb == 1700


class TestCatalog:
    """Tests for Catalog model."""
    
    def test_empty_catalog(self):
        """Test creating an empty catalog."""
        cat = Catalog()
        
        assert len(cat.zim) == 0
        assert len(cat.model) == 0
    
    def test_catalog_with_entries(self):
        """Test catalog with ZIM and model entries."""
        zim = ZimEntry(
            id="test_zim",
            name="Test",
            url="https://example.com/test.zim",
            size_gb=1.0,
        )
        model = ModelEntry(
            id="test:1b",
            name="Test Model",
            size_gb=0.5,
            min_ram_gb=4,
        )
        
        cat = Catalog(zim=[zim], model=[model])
        
        assert len(cat.zim) == 1
        assert len(cat.model) == 1
    
    def test_get_zim(self):
        """Test getting a ZIM entry by ID."""
        zim1 = ZimEntry(id="zim1", name="ZIM 1", url="http://x", size_gb=1.0)
        zim2 = ZimEntry(id="zim2", name="ZIM 2", url="http://y", size_gb=2.0)
        
        cat = Catalog(zim=[zim1, zim2])
        
        assert cat.get_zim("zim1") == zim1
        assert cat.get_zim("zim2") == zim2
        assert cat.get_zim("nonexistent") is None
    
    def test_get_model(self):
        """Test getting a model entry by ID."""
        m1 = ModelEntry(id="m1:1b", name="M1", size_gb=0.5, min_ram_gb=4)
        m2 = ModelEntry(id="m2:3b", name="M2", size_gb=1.5, min_ram_gb=8)
        
        cat = Catalog(model=[m1, m2])
        
        assert cat.get_model("m1:1b") == m1
        assert cat.get_model("m2:3b") == m2
        assert cat.get_model("nonexistent") is None
    
    def test_get_models_for_ram(self):
        """Test filtering models by RAM."""
        m_small = ModelEntry(id="small:1b", name="Small", size_gb=0.5, min_ram_gb=4)
        m_medium = ModelEntry(id="medium:3b", name="Medium", size_gb=1.5, min_ram_gb=8)
        m_large = ModelEntry(id="large:7b", name="Large", size_gb=4.0, min_ram_gb=16)
        
        cat = Catalog(model=[m_small, m_medium, m_large])
        
        models_4gb = cat.get_models_for_ram(4)
        assert len(models_4gb) == 1
        assert m_small in models_4gb
        
        models_8gb = cat.get_models_for_ram(8)
        assert len(models_8gb) == 2
        assert m_small in models_8gb
        assert m_medium in models_8gb
        
        models_32gb = cat.get_models_for_ram(32)
        assert len(models_32gb) == 3
    
    def test_get_recommended_zims(self):
        """Test filtering ZIMs by agent recommendation."""
        z_med = ZimEntry(
            id="med", name="Medical", url="http://x", size_gb=1.0,
            recommended_for=["medical"]
        )
        z_gen = ZimEntry(
            id="gen", name="General", url="http://y", size_gb=2.0,
            recommended_for=["general", "survival"]
        )
        z_all = ZimEntry(
            id="all", name="All", url="http://z", size_gb=3.0,
            recommended_for=["medical", "general", "survival"]
        )
        
        cat = Catalog(zim=[z_med, z_gen, z_all])
        
        medical = cat.get_recommended_zims("medical")
        assert len(medical) == 2
        assert z_med in medical
        assert z_all in medical
        
        survival = cat.get_recommended_zims("survival")
        assert len(survival) == 2
        assert z_gen in survival
        assert z_all in survival
    
    def test_catalog_with_components(self):
        """Test catalog with component entries."""
        comp = ComponentEntry(
            id="python",
            name="Python",
            version="3.13.11",
            url="http://example.com/python.tar.gz",
            filename="python.tar.gz",
            size_mb=65,
        )
        
        cat = Catalog(component=[comp])
        
        assert len(cat.component) == 1
        assert cat.component[0].id == "python"
    
    def test_get_component(self):
        """Test getting a component by ID and platform."""
        c_x86 = ComponentEntry(
            id="ollama",
            name="Ollama x86",
            version="0.15.1",
            platform="linux-x86_64",
            url="http://x",
            filename="ollama-x86.tar.zst",
            size_mb=1700,
        )
        c_arm = ComponentEntry(
            id="ollama",
            name="Ollama ARM",
            version="0.15.1",
            platform="linux-aarch64",
            url="http://y",
            filename="ollama-arm.tar.zst",
            size_mb=1240,
        )
        
        cat = Catalog(component=[c_x86, c_arm])
        
        # Default platform is linux-x86_64
        assert cat.get_component("ollama") == c_x86
        assert cat.get_component("ollama", "linux-x86_64") == c_x86
        assert cat.get_component("ollama", "linux-aarch64") == c_arm
        assert cat.get_component("nonexistent") is None
        assert cat.get_component("ollama", "windows") is None
    
    def test_get_components_for_platform(self):
        """Test getting all components for a platform."""
        c1 = ComponentEntry(
            id="python", name="Python", version="3.13",
            platform="linux-x86_64",
            url="http://a", filename="python.tar.gz", size_mb=65,
        )
        c2 = ComponentEntry(
            id="ollama", name="Ollama", version="0.15",
            platform="linux-x86_64",
            url="http://b", filename="ollama.tar.zst", size_mb=1700,
        )
        c3 = ComponentEntry(
            id="python", name="Python ARM", version="3.13",
            platform="linux-aarch64",
            url="http://c", filename="python-arm.tar.gz", size_mb=42,
        )
        
        cat = Catalog(component=[c1, c2, c3])
        
        x86_components = cat.get_components_for_platform("linux-x86_64")
        assert len(x86_components) == 2
        assert c1 in x86_components
        assert c2 in x86_components
        
        arm_components = cat.get_components_for_platform("linux-aarch64")
        assert len(arm_components) == 1
        assert c3 in arm_components


class TestCatalogLoading:
    """Tests for catalog loading functions."""
    
    def test_load_default_catalog(self):
        """Test loading the default bundled catalog."""
        cat = get_default_catalog()
        
        # Should have some entries
        assert len(cat.zim) > 0
        assert len(cat.model) > 0
    
    def test_default_catalog_has_medical_zim(self):
        """Test that default catalog has medical ZIM files."""
        cat = get_default_catalog()
        
        medical_zims = cat.get_recommended_zims("medical")
        assert len(medical_zims) > 0
    
    def test_default_catalog_has_small_models(self):
        """Test that default catalog has models for low RAM."""
        cat = get_default_catalog()
        
        small_models = cat.get_models_for_ram(4)
        assert len(small_models) > 0
    
    def test_default_catalog_has_components(self):
        """Test that default catalog has binary components."""
        cat = get_default_catalog()
        
        # Should have components for fat binary build
        assert len(cat.component) > 0
        
        # Should have Python, Ollama, and Kiwix
        python = cat.get_component("python")
        assert python is not None
        assert "3.13" in python.version
        
        ollama = cat.get_component("ollama")
        assert ollama is not None
        assert "0.15" in ollama.version
        
        kiwix = cat.get_component("kiwix")
        assert kiwix is not None
        assert "3.8" in kiwix.version
    
    def test_default_catalog_has_multiplatform_components(self):
        """Test that default catalog has components for multiple platforms."""
        cat = get_default_catalog()
        
        # Should have both x86_64 and aarch64 versions
        python_x86 = cat.get_component("python", "linux-x86_64")
        python_arm = cat.get_component("python", "linux-aarch64")
        
        assert python_x86 is not None
        assert python_arm is not None
        assert python_x86.platform == "linux-x86_64"
        assert python_arm.platform == "linux-aarch64"
    
    def test_load_catalog_missing_file(self):
        """Test loading from a nonexistent file raises error."""
        with pytest.raises(FileNotFoundError):
            load_catalog("/nonexistent/path/catalog.toml")
    
    def test_load_catalog_from_path(self, tmp_path):
        """Test loading catalog from a custom path."""
        catalog_content = """
[[zim]]
id = "custom_zim"
name = "Custom ZIM"
url = "http://example.com/custom.zim"
size_gb = 0.5

[[model]]
id = "custom:1b"
name = "Custom Model"
size_gb = 0.5
min_ram_gb = 4
"""
        catalog_path = tmp_path / "catalog.toml"
        catalog_path.write_text(catalog_content)
        
        cat = load_catalog(catalog_path)
        
        assert len(cat.zim) == 1
        assert cat.zim[0].id == "custom_zim"
        assert len(cat.model) == 1
        assert cat.model[0].id == "custom:1b"
