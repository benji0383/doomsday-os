"""
Tests for the Doomsday data pack module.

Tests the data pack building functionality including:
- DataPackManifest schema and serialization
- DataPackBuilder archive creation
- Data pack extraction and verification
"""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from doomsday.bundle.datapack import (
    DataPackBuilder,
    DataPackManifest,
    DataPackModel,
    DataPackZim,
    compute_blake3,
    extract_datapack,
)


# =============================================================================
# DataPackManifest Tests
# =============================================================================

class TestDataPackModel:
    """Tests for DataPackModel."""
    
    def test_create_model(self):
        """Test creating a DataPackModel."""
        model = DataPackModel(
            id="qwen3-1.7b",
            file="models/qwen3-1.7b.gguf",
            size_bytes=1_800_000_000,
            blake3="abc123def456",
            default=True,
        )
        
        assert model.id == "qwen3-1.7b"
        assert model.file == "models/qwen3-1.7b.gguf"
        assert model.size_bytes == 1_800_000_000
        assert model.blake3 == "abc123def456"
        assert model.default is True
    
    def test_model_default_false(self):
        """Test that default is False by default."""
        model = DataPackModel(
            id="test-model",
            file="models/test.gguf",
            size_bytes=1000,
            blake3="hash",
        )
        
        assert model.default is False


class TestDataPackZim:
    """Tests for DataPackZim."""
    
    def test_create_zim(self):
        """Test creating a DataPackZim."""
        zim = DataPackZim(
            id="wikipedia_en_medicine",
            name="Wikipedia Medicine",
            file="zim/wikipedia_en_medicine.zim",
            size_bytes=500_000_000,
            blake3="zim_hash_123",
        )
        
        assert zim.id == "wikipedia_en_medicine"
        assert zim.name == "Wikipedia Medicine"
        assert zim.file == "zim/wikipedia_en_medicine.zim"
        assert zim.size_bytes == 500_000_000
        assert zim.blake3 == "zim_hash_123"


class TestDataPackManifest:
    """Tests for DataPackManifest."""
    
    def test_create_empty_manifest(self):
        """Test creating an empty manifest."""
        manifest = DataPackManifest()
        
        assert manifest.version == "1.0.0"
        assert manifest.created_by == "doomsday-builder"
        assert manifest.models == []
        assert manifest.zim_files == []
        assert manifest.total_size_bytes == 0
        assert manifest.checksum == ""
    
    def test_create_manifest_with_content(self):
        """Test creating a manifest with models and ZIM files."""
        model = DataPackModel(
            id="test-model",
            file="models/test.gguf",
            size_bytes=1000,
            blake3="model_hash",
            default=True,
        )
        zim = DataPackZim(
            id="test-zim",
            name="Test ZIM",
            file="zim/test.zim",
            size_bytes=2000,
            blake3="zim_hash",
        )
        
        manifest = DataPackManifest(
            version="2.0.0",
            models=[model],
            zim_files=[zim],
            total_size_bytes=3000,
        )
        
        assert manifest.version == "2.0.0"
        assert len(manifest.models) == 1
        assert len(manifest.zim_files) == 1
        assert manifest.total_size_bytes == 3000
    
    def test_manifest_get_default_model(self):
        """Test getting the default model."""
        model1 = DataPackModel(
            id="model1",
            file="models/model1.gguf",
            size_bytes=1000,
            blake3="hash1",
            default=False,
        )
        model2 = DataPackModel(
            id="model2",
            file="models/model2.gguf",
            size_bytes=2000,
            blake3="hash2",
            default=True,
        )
        
        manifest = DataPackManifest(models=[model1, model2])
        
        default = manifest.get_default_model()
        assert default is not None
        assert default.id == "model2"
    
    def test_manifest_get_default_model_no_default_set(self):
        """Test that first model is returned if no default is set."""
        model1 = DataPackModel(
            id="model1",
            file="models/model1.gguf",
            size_bytes=1000,
            blake3="hash1",
        )
        model2 = DataPackModel(
            id="model2",
            file="models/model2.gguf",
            size_bytes=2000,
            blake3="hash2",
        )
        
        manifest = DataPackManifest(models=[model1, model2])
        
        default = manifest.get_default_model()
        assert default is not None
        assert default.id == "model1"
    
    def test_manifest_get_default_model_empty(self):
        """Test getting default model from empty manifest."""
        manifest = DataPackManifest()
        assert manifest.get_default_model() is None
    
    def test_manifest_json_serialization(self):
        """Test JSON serialization round-trip."""
        model = DataPackModel(
            id="test-model",
            file="models/test.gguf",
            size_bytes=1000,
            blake3="hash",
            default=True,
        )
        
        manifest = DataPackManifest(
            version="1.0.0",
            models=[model],
            total_size_bytes=1000,
        )
        
        # Serialize and deserialize
        json_str = manifest.to_json()
        restored = DataPackManifest.from_json(json_str)
        
        assert restored.version == manifest.version
        assert len(restored.models) == 1
        assert restored.models[0].id == "test-model"
        assert restored.models[0].default is True
    
    def test_manifest_save_and_load(self, tmp_path):
        """Test saving and loading manifest to/from file."""
        manifest = DataPackManifest(
            version="1.0.0",
            total_size_bytes=5000,
        )
        
        manifest_path = tmp_path / "manifest.json"
        manifest.save(manifest_path)
        
        assert manifest_path.exists()
        
        loaded = DataPackManifest.load(manifest_path)
        assert loaded.version == "1.0.0"
        assert loaded.total_size_bytes == 5000


# =============================================================================
# compute_blake3 Tests
# =============================================================================

class TestComputeBlake3:
    """Tests for compute_blake3 function."""
    
    def test_compute_hash_small_file(self, tmp_path):
        """Test computing hash of a small file."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("Hello, World!")
        
        hash_value = compute_blake3(test_file)
        
        assert isinstance(hash_value, str)
        assert len(hash_value) > 0
        # Hash should be deterministic
        assert compute_blake3(test_file) == hash_value
    
    def test_compute_hash_different_content(self, tmp_path):
        """Test that different content produces different hashes."""
        file1 = tmp_path / "file1.txt"
        file2 = tmp_path / "file2.txt"
        
        file1.write_text("Content A")
        file2.write_text("Content B")
        
        hash1 = compute_blake3(file1)
        hash2 = compute_blake3(file2)
        
        assert hash1 != hash2
    
    def test_compute_hash_binary_file(self, tmp_path):
        """Test computing hash of a binary file."""
        binary_file = tmp_path / "test.bin"
        binary_file.write_bytes(bytes(range(256)))
        
        hash_value = compute_blake3(binary_file)
        
        assert isinstance(hash_value, str)
        assert len(hash_value) > 0


# =============================================================================
# DataPackBuilder Tests
# =============================================================================

class TestDataPackBuilder:
    """Tests for DataPackBuilder."""
    
    def test_builder_init(self, tmp_path):
        """Test initializing the builder."""
        builder = DataPackBuilder(
            output_dir=tmp_path,
            version="1.0.0",
        )
        
        assert builder.output_dir == tmp_path
        assert builder.version == "1.0.0"
    
    def test_builder_progress_callback(self, tmp_path):
        """Test setting progress callback."""
        builder = DataPackBuilder(output_dir=tmp_path)
        
        progress_calls = []
        def callback(stage: str, progress: float):
            progress_calls.append((stage, progress))
        
        builder.set_progress_callback(callback)
        builder._report_progress("Test stage", 0.5)
        
        assert len(progress_calls) == 1
        assert progress_calls[0] == ("Test stage", 0.5)
    
    @pytest.mark.asyncio
    async def test_builder_build_simple(self, tmp_path):
        """Test building a simple data pack with test files."""
        # Create test model file
        models_dir = tmp_path / "source" / "models"
        models_dir.mkdir(parents=True)
        model_file = models_dir / "test-model.gguf"
        model_file.write_bytes(b"FAKE GGUF MODEL DATA " * 100)
        
        # Create test ZIM file
        zim_dir = tmp_path / "source" / "zim"
        zim_dir.mkdir(parents=True)
        zim_file = zim_dir / "test.zim"
        zim_file.write_bytes(b"FAKE ZIM DATA " * 100)
        
        # Build data pack
        output_dir = tmp_path / "output"
        builder = DataPackBuilder(output_dir=output_dir, version="1.0.0")
        
        result_path = await builder.build(
            models=[("test-model", model_file, True)],
            zim_files=[("test-zim", "Test ZIM", zim_file)],
            output_name="test-data.tar",  # No .zst to avoid needing zstd
        )
        
        # Verify output exists
        assert result_path.exists()
        assert result_path.suffix == ".tar"
        
        # Verify manifest
        manifest = builder.get_manifest()
        assert manifest is not None
        assert len(manifest.models) == 1
        assert len(manifest.zim_files) == 1
        assert manifest.models[0].id == "test-model"
        assert manifest.models[0].default is True
        assert manifest.zim_files[0].id == "test-zim"
        assert manifest.total_size_bytes > 0
    
    @pytest.mark.asyncio
    async def test_builder_missing_model_file(self, tmp_path):
        """Test that builder raises error for missing model file."""
        builder = DataPackBuilder(output_dir=tmp_path)
        
        with pytest.raises(FileNotFoundError):
            await builder.build(
                models=[("missing", tmp_path / "nonexistent.gguf", True)],
                zim_files=[],
            )
    
    @pytest.mark.asyncio
    async def test_builder_missing_zim_file(self, tmp_path):
        """Test that builder raises error for missing ZIM file."""
        builder = DataPackBuilder(output_dir=tmp_path)
        
        with pytest.raises(FileNotFoundError):
            await builder.build(
                models=[],
                zim_files=[("missing", "Missing ZIM", tmp_path / "nonexistent.zim")],
            )
    
    @pytest.mark.asyncio
    async def test_builder_with_config_file(self, tmp_path):
        """Test building with an optional config file."""
        # Create test files
        model_file = tmp_path / "model.gguf"
        model_file.write_bytes(b"MODEL DATA")
        
        config_file = tmp_path / "config.toml"
        config_file.write_text('[llm]\nmodel = "test-model"\n')
        
        output_dir = tmp_path / "output"
        builder = DataPackBuilder(output_dir=output_dir)
        
        result_path = await builder.build(
            models=[("test", model_file, True)],
            zim_files=[],
            config_file=config_file,
            output_name="with-config.tar",
        )
        
        assert result_path.exists()
        
        # Extract and verify config is included
        import tarfile
        with tarfile.open(result_path, "r") as tar:
            names = tar.getnames()
            assert "config.toml" in names
    
    @pytest.mark.asyncio
    async def test_builder_multiple_models(self, tmp_path):
        """Test building with multiple models."""
        # Create test model files
        model1 = tmp_path / "model1.gguf"
        model2 = tmp_path / "model2.gguf"
        model1.write_bytes(b"MODEL 1 DATA")
        model2.write_bytes(b"MODEL 2 DATA")
        
        output_dir = tmp_path / "output"
        builder = DataPackBuilder(output_dir=output_dir)
        
        await builder.build(
            models=[
                ("model1", model1, True),
                ("model2", model2, False),
            ],
            zim_files=[],
            output_name="multi-model.tar",
        )
        
        manifest = builder.get_manifest()
        assert manifest is not None
        assert len(manifest.models) == 2
        
        # Verify default is correct
        default = manifest.get_default_model()
        assert default is not None
        assert default.id == "model1"
    
    @pytest.mark.asyncio
    async def test_builder_multiple_zim_files(self, tmp_path):
        """Test building with multiple ZIM files."""
        # Create test ZIM files
        zim1 = tmp_path / "wiki.zim"
        zim2 = tmp_path / "stack.zim"
        zim1.write_bytes(b"WIKI ZIM DATA")
        zim2.write_bytes(b"STACK ZIM DATA")
        
        output_dir = tmp_path / "output"
        builder = DataPackBuilder(output_dir=output_dir)
        
        await builder.build(
            models=[],
            zim_files=[
                ("wikipedia", "Wikipedia", zim1),
                ("stackexchange", "Stack Exchange", zim2),
            ],
            output_name="multi-zim.tar",
        )
        
        manifest = builder.get_manifest()
        assert manifest is not None
        assert len(manifest.zim_files) == 2


# =============================================================================
# Integration Tests
# =============================================================================

class TestDataPackIntegration:
    """Integration tests for data pack build and extract."""
    
    @pytest.mark.asyncio
    async def test_build_and_extract_roundtrip(self, tmp_path):
        """Test building a data pack and extracting it."""
        # Create source files
        model_file = tmp_path / "source" / "model.gguf"
        model_file.parent.mkdir(parents=True)
        model_file.write_bytes(b"GGUF MODEL CONTENT " * 50)
        
        zim_file = tmp_path / "source" / "wiki.zim"
        zim_file.write_bytes(b"ZIM FILE CONTENT " * 50)
        
        # Build data pack
        output_dir = tmp_path / "output"
        builder = DataPackBuilder(output_dir=output_dir, version="1.0.0")
        
        archive_path = await builder.build(
            models=[("test-model", model_file, True)],
            zim_files=[("test-zim", "Test ZIM", zim_file)],
            output_name="data.tar",  # No compression for test
        )
        
        # Extract data pack
        extract_dir = tmp_path / "extracted"
        
        # For this test, we'll manually extract since extract_datapack expects .zst
        import tarfile
        with tarfile.open(archive_path, "r") as tar:
            tar.extractall(extract_dir)
        
        # Verify extracted content
        assert (extract_dir / "manifest.json").exists()
        assert (extract_dir / "models" / "model.gguf").exists()
        assert (extract_dir / "zim" / "wiki.zim").exists()
        
        # Load and verify manifest
        manifest = DataPackManifest.load(extract_dir / "manifest.json")
        assert manifest.version == "1.0.0"
        assert len(manifest.models) == 1
        assert len(manifest.zim_files) == 1
        
        # Verify checksums match
        extracted_model = extract_dir / "models" / "model.gguf"
        expected_hash = manifest.models[0].blake3
        actual_hash = compute_blake3(extracted_model)
        assert actual_hash == expected_hash
