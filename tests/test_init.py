"""
Tests for the init command module.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from doomsday.cli.init import (
    format_size,
    get_ram_tier,
    get_model_compatibility_status,
    prompt_hardware,
    prompt_models,
    prompt_zim_files,
)
from doomsday.config.catalog import Catalog, ZimEntry, ModelEntry
from doomsday.config.schema import (
    DoomsdayConfig,
    HardwareConfig,
    ModelConfig,
    ZimConfig,
)
from doomsday.config.loader import save_config, load_config


class TestFormatSize:
    """Tests for format_size function."""

    def test_format_megabytes_small(self):
        """Test formatting small MB sizes."""
        assert format_size(0.05) == "51 MB"

    def test_format_megabytes_medium(self):
        """Test formatting medium MB sizes."""
        assert format_size(0.5) == "512 MB"

    def test_format_gigabytes_small(self):
        """Test formatting small GB sizes."""
        assert format_size(2.5) == "2.5 GB"

    def test_format_gigabytes_large(self):
        """Test formatting large GB sizes."""
        assert format_size(48.0) == "48 GB"


class TestGetRamTier:
    """Tests for get_ram_tier function."""

    def test_low_ram(self):
        """Test low RAM tier."""
        assert get_ram_tier(4) == "Low"

    def test_medium_ram(self):
        """Test medium RAM tier."""
        assert get_ram_tier(8) == "Medium"

    def test_high_ram(self):
        """Test high RAM tier."""
        assert get_ram_tier(16) == "High"

    def test_very_high_ram(self):
        """Test very high RAM tier."""
        assert get_ram_tier(32) == "Very High"


class TestModelCompatibility:
    """Tests for model compatibility status function."""

    def test_model_fits_comfortably(self):
        """Model requires much less RAM than available - green."""
        model = ModelEntry(
            id="small",
            name="Small Model",
            size_gb=1.0,
            min_ram_gb=2,
        )
        status, style = get_model_compatibility_status(model, 8)
        assert status == "✓"
        assert style == "green"

    def test_model_fits_tight(self):
        """Model requires about the same RAM as available - yellow."""
        model = ModelEntry(
            id="medium",
            name="Medium Model",
            size_gb=2.5,
            min_ram_gb=4,
        )
        status, style = get_model_compatibility_status(model, 4)
        assert status == "~"
        assert style == "yellow"

    def test_model_wont_fit(self):
        """Model requires more RAM than available - red."""
        model = ModelEntry(
            id="large",
            name="Large Model",
            size_gb=8.0,
            min_ram_gb=16,
        )
        status, style = get_model_compatibility_status(model, 8)
        assert status == "✗"
        assert style == "red"


class TestConfigSaveLoad:
    """Tests for config save/load roundtrip."""

    def test_save_and_load_config(self, tmp_path: Path):
        """Test saving and loading a configuration with multi-model support."""
        config = DoomsdayConfig(
            name="Test Build",
            hardware=HardwareConfig(
                ram_gb=8,
                storage_gb=32,
                has_gpu=False,
            ),
            models=[
                ModelConfig(
                    id="qwen3:4b",
                    name="Qwen 3 4B",
                    min_ram_gb=4,
                    size_gb=2.5,
                ),
                ModelConfig(
                    id="qwen3:1.7b",
                    name="Qwen 3 1.7B",
                    min_ram_gb=2,
                    size_gb=1.4,
                ),
            ],
            active_model_id="qwen3:4b",
            zim_files=[
                ZimConfig(
                    id="wikipedia_en_medicine_mini",
                    name="Wikipedia Medicine (Mini)",
                    url="https://example.com/test.zim",
                    size_gb=0.16,
                ),
            ],
        )

        config_path = tmp_path / "test_config.toml"
        save_config(config, config_path)

        # Load it back
        loaded = load_config(config_path)

        assert loaded.name == "Test Build"
        assert loaded.hardware.ram_gb == 8
        assert loaded.hardware.storage_gb == 32
        assert len(loaded.models) == 2
        assert loaded.models[0].id == "qwen3:4b"
        assert loaded.active_model_id == "qwen3:4b"
        assert len(loaded.zim_files) == 1
        assert loaded.zim_files[0].id == "wikipedia_en_medicine_mini"

    def test_save_and_load_backwards_compat(self, tmp_path: Path):
        """Test that old single-model configs are loaded correctly."""
        # Create config file manually with old format
        config_content = """
version = "1.0.0"
name = "Old Format Build"

[hardware]
ram_gb = 8
storage_gb = 32
has_gpu = false

[model]
id = "qwen3:4b"
name = "Qwen 3 4B"
min_ram_gb = 4
size_gb = 2.5
"""
        config_path = tmp_path / "old_format.toml"
        config_path.write_text(config_content)

        # Load it - should migrate to multi-model format
        loaded = load_config(config_path)

        assert loaded.name == "Old Format Build"
        assert len(loaded.models) == 1
        assert loaded.models[0].id == "qwen3:4b"
        assert loaded.active_model_id == "qwen3:4b"

    def test_save_config_with_multiple_zims(self, tmp_path: Path):
        """Test saving config with multiple ZIM files."""
        config = DoomsdayConfig(
            name="Multi ZIM Build",
            zim_files=[
                ZimConfig(
                    id="zim1",
                    name="ZIM 1",
                    url="https://example.com/zim1.zim",
                    size_gb=1.0,
                ),
                ZimConfig(
                    id="zim2",
                    name="ZIM 2",
                    url="https://example.com/zim2.zim",
                    size_gb=2.0,
                ),
            ],
        )

        config_path = tmp_path / "multi_zim.toml"
        save_config(config, config_path)

        loaded = load_config(config_path)
        assert len(loaded.zim_files) == 2


class TestCatalogFiltering:
    """Tests for catalog filtering functions used by init."""

    @pytest.fixture
    def sample_catalog(self) -> Catalog:
        """Create a sample catalog for testing."""
        return Catalog(
            zim=[
                ZimEntry(
                    id="small_zim",
                    name="Small ZIM",
                    url="https://example.com/small.zim",
                    size_gb=0.5,
                    recommended_for=["medical"],
                ),
                ZimEntry(
                    id="medium_zim",
                    name="Medium ZIM",
                    url="https://example.com/medium.zim",
                    size_gb=5.0,
                    recommended_for=["general"],
                ),
                ZimEntry(
                    id="large_zim",
                    name="Large ZIM",
                    url="https://example.com/large.zim",
                    size_gb=50.0,
                    recommended_for=["general"],
                ),
            ],
            model=[
                ModelEntry(
                    id="tiny_model",
                    name="Tiny Model",
                    size_gb=1.0,
                    min_ram_gb=2,
                ),
                ModelEntry(
                    id="small_model",
                    name="Small Model",
                    size_gb=2.5,
                    min_ram_gb=4,
                ),
                ModelEntry(
                    id="large_model",
                    name="Large Model",
                    size_gb=8.0,
                    min_ram_gb=16,
                ),
            ],
        )

    def test_get_models_for_ram(self, sample_catalog: Catalog):
        """Test filtering models by RAM."""
        # 4GB RAM should get tiny and small models
        models_4gb = sample_catalog.get_models_for_ram(4)
        assert len(models_4gb) == 2
        model_ids = [m.id for m in models_4gb]
        assert "tiny_model" in model_ids
        assert "small_model" in model_ids

        # 2GB RAM should only get tiny
        models_2gb = sample_catalog.get_models_for_ram(2)
        assert len(models_2gb) == 1
        assert models_2gb[0].id == "tiny_model"

        # 16GB should get all
        models_16gb = sample_catalog.get_models_for_ram(16)
        assert len(models_16gb) == 3

    def test_get_recommended_zims(self, sample_catalog: Catalog):
        """Test getting recommended ZIMs for an agent."""
        medical_zims = sample_catalog.get_recommended_zims("medical")
        assert len(medical_zims) == 1
        assert medical_zims[0].id == "small_zim"

        general_zims = sample_catalog.get_recommended_zims("general")
        assert len(general_zims) == 2

    def test_get_zims_for_storage(self, sample_catalog: Catalog):
        """Test filtering ZIMs by available storage."""
        # 10GB storage should fit small and medium
        zims = sample_catalog.get_zims_for_ram(10.0)
        assert len(zims) == 2
        zim_ids = [z.id for z in zims]
        assert "small_zim" in zim_ids
        assert "medium_zim" in zim_ids


class TestHardwareConfig:
    """Tests for HardwareConfig validation."""

    def test_hardware_defaults(self):
        """Test default hardware config values."""
        hw = HardwareConfig()
        assert hw.ram_gb == 8
        assert hw.storage_gb == 32
        assert hw.has_gpu is False

    def test_hardware_minimum_ram(self):
        """Test that RAM has minimum of 4GB."""
        hw = HardwareConfig(ram_gb=4)
        assert hw.ram_gb == 4

    def test_hardware_minimum_storage(self):
        """Test that storage has minimum of 8GB."""
        hw = HardwareConfig(storage_gb=8)
        assert hw.storage_gb == 8


class TestModelConfig:
    """Tests for ModelConfig."""

    def test_model_config_creation(self):
        """Test creating a model config."""
        model = ModelConfig(
            id="qwen3:4b",
            name="Qwen 3 4B",
            min_ram_gb=4,
        )
        assert model.id == "qwen3:4b"
        assert model.name == "Qwen 3 4B"
        assert model.min_ram_gb == 4


class TestZimConfig:
    """Tests for ZimConfig."""

    def test_zim_config_creation(self):
        """Test creating a ZIM config."""
        zim = ZimConfig(
            id="test_zim",
            name="Test ZIM",
            url="https://example.com/test.zim",
            size_gb=1.5,
        )
        assert zim.id == "test_zim"
        assert zim.downloaded is False
        assert zim.local_path is None

    def test_zim_config_with_checksum(self):
        """Test ZIM config with checksum."""
        zim = ZimConfig(
            id="test_zim",
            name="Test ZIM",
            url="https://example.com/test.zim",
            size_gb=1.5,
            checksum="blake3:abc123",
        )
        assert zim.checksum == "blake3:abc123"
