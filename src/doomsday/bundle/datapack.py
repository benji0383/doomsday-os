"""
Data pack builder for Doomsday.

Creates the data pack archive (doomsday-data.tar.zst) containing:
- GGUF model files
- ZIM files (offline knowledge bases)
- Manifest with checksums
- Optional runtime configuration

The data pack is separate from the fat binary and can be customized
per deployment.
"""

import asyncio
import hashlib
import json
import logging
import shutil
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class DataPackModel(BaseModel):
    """Model entry in the data pack manifest."""

    id: str = Field(description="Model identifier (e.g., 'qwen3-1.7b')")
    file: str = Field(description="Relative path within archive (e.g., 'models/qwen3-1.7b.gguf')")
    size_bytes: int = Field(ge=0, description="File size in bytes")
    blake3: str = Field(description="BLAKE3 checksum")
    default: bool = Field(default=False, description="Whether this is the default model")


class DataPackZim(BaseModel):
    """ZIM file entry in the data pack manifest."""

    id: str = Field(description="ZIM file identifier")
    name: str = Field(description="Human-readable name")
    file: str = Field(description="Relative path within archive")
    size_bytes: int = Field(ge=0, description="File size in bytes")
    blake3: str = Field(description="BLAKE3 checksum")


class DataPackManifest(BaseModel):
    """
    Manifest for the Doomsday data pack.

    This tracks all data files in the pack, their checksums,
    and metadata for the runtime to use.
    """

    version: str = Field(default="1.0.0", description="Manifest schema version")
    created: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: str = Field(default="doomsday-builder")

    models: list[DataPackModel] = Field(
        default_factory=list, description="GGUF model files included"
    )
    zim_files: list[DataPackZim] = Field(default_factory=list, description="ZIM files included")

    total_size_bytes: int = Field(
        default=0, ge=0, description="Total uncompressed size of all data"
    )

    checksum: str = Field(default="", description="BLAKE3 checksum of the compressed archive")

    def to_json(self, indent: int = 2) -> str:
        """Serialize to JSON string."""
        return self.model_dump_json(indent=indent)

    @classmethod
    def from_json(cls, json_str: str) -> "DataPackManifest":
        """Deserialize from JSON string."""
        return cls.model_validate_json(json_str)

    def save(self, path: Path) -> None:
        """Save manifest to a JSON file."""
        path.write_text(self.to_json())

    @classmethod
    def load(cls, path: Path) -> "DataPackManifest":
        """Load manifest from a JSON file."""
        return cls.from_json(path.read_text())

    def get_default_model(self) -> DataPackModel | None:
        """Get the default model, or first model if no default set."""
        for model in self.models:
            if model.default:
                return model
        return self.models[0] if self.models else None


def compute_blake3(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """
    Compute BLAKE3 hash of a file.

    Uses hashlib's blake2b as a fallback since blake3 may not be available.
    For production, we should use the actual blake3 library.
    """
    # Try to use blake3 if available
    try:
        import blake3

        hasher = blake3.blake3()
        with open(path, "rb") as f:
            while chunk := f.read(chunk_size):
                hasher.update(chunk)
        return hasher.hexdigest()
    except ImportError:
        # Fallback to blake2b (similar security, available in stdlib)
        hasher = hashlib.blake2b()
        with open(path, "rb") as f:
            while chunk := f.read(chunk_size):
                hasher.update(chunk)
        return hasher.hexdigest()


class DataPackBuilder:
    """
    Builds the Doomsday data pack.

    The data pack structure:
    ┌─────────────────────────────────────────┐
    │  doomsday-data.tar or .tar.zst          │
    ├─────────────────────────────────────────┤
    │  manifest.json                          │
    │  models/                                │
    │  ├── qwen3-1.7b.gguf                   │
    │  └── (other models)                     │
    │  zim/                                   │
    │  ├── wikipedia_en_medicine.zim         │
    │  └── (other ZIM files)                  │
    │  config.toml (optional)                 │
    └─────────────────────────────────────────┘

    By default creates an uncompressed tar archive.
    Use compressed=True to create a zstd-compressed archive.
    """

    def __init__(
        self,
        output_dir: Path,
        version: str = "1.0.0",
    ) -> None:
        """
        Initialize the data pack builder.

        Args:
            output_dir: Directory for output files
            version: Version string for the manifest
        """
        self.output_dir = output_dir
        self.version = version

        # Paths set during build
        self._staging_dir: Path | None = None
        self._manifest: DataPackManifest | None = None

        # Progress callback
        self._progress_callback: Callable[[str, float], None] | None = None

    def set_progress_callback(self, callback: Callable[[str, float], None]) -> None:
        """
        Set a callback for progress updates.

        Args:
            callback: Function(stage: str, progress: float) where progress is 0.0-1.0
        """
        self._progress_callback = callback

    def _report_progress(self, stage: str, progress: float) -> None:
        """Report progress to callback if set."""
        if self._progress_callback:
            self._progress_callback(stage, progress)
        logger.info(f"[{progress * 100:.0f}%] {stage}")

    async def build(
        self,
        models: list[tuple[str, Path, bool]],
        zim_files: list[tuple[str, str, Path]],
        config_file: Path | None = None,
        output_name: str = "doomsday-data.tar",
        compressed: bool = False,
    ) -> Path:
        """
        Build the data pack.

        Args:
            models: List of (model_id, path, is_default) tuples for GGUF files
            zim_files: List of (zim_id, name, path) tuples for ZIM files
            config_file: Optional config.toml to include
            output_name: Output filename
            compressed: If True, compress with zstd. If False, create uncompressed tar.

        Returns:
            Path to the created data pack archive
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Create staging directory
        with tempfile.TemporaryDirectory(prefix="doomsday-data-") as tmp_dir:
            self._staging_dir = Path(tmp_dir)
            staging = self._staging_dir

            # Create directory structure
            models_dir = staging / "models"
            zim_dir = staging / "zim"
            models_dir.mkdir()
            zim_dir.mkdir()

            self._report_progress("Creating data pack structure", 0.0)

            # Initialize manifest
            self._manifest = DataPackManifest(
                version=self.version,
                created_by=f"doomsday-builder {self.version}",
            )

            total_size = 0

            # Copy models
            self._report_progress("Copying model files", 0.1)
            for i, (model_id, model_path, is_default) in enumerate(models):
                if not model_path.exists():
                    raise FileNotFoundError(f"Model file not found: {model_path}")

                dest_name = model_path.name
                dest_path = models_dir / dest_name

                logger.info(f"Copying model: {model_path.name}")
                shutil.copy2(model_path, dest_path)

                file_size = dest_path.stat().st_size
                total_size += file_size

                # Compute checksum
                checksum = compute_blake3(dest_path)

                self._manifest.models.append(
                    DataPackModel(
                        id=model_id,
                        file=f"models/{dest_name}",
                        size_bytes=file_size,
                        blake3=checksum,
                        default=is_default,
                    )
                )

                progress = 0.1 + 0.3 * (i + 1) / max(len(models), 1)
                self._report_progress(f"Copied model: {model_id}", progress)

            # Copy ZIM files
            self._report_progress("Copying ZIM files", 0.4)
            for i, (zim_id, zim_name, zim_path) in enumerate(zim_files):
                if not zim_path.exists():
                    raise FileNotFoundError(f"ZIM file not found: {zim_path}")

                dest_name = zim_path.name
                dest_path = zim_dir / dest_name

                logger.info(f"Copying ZIM file: {zim_path.name}")
                shutil.copy2(zim_path, dest_path)

                file_size = dest_path.stat().st_size
                total_size += file_size

                # Compute checksum
                checksum = compute_blake3(dest_path)

                self._manifest.zim_files.append(
                    DataPackZim(
                        id=zim_id,
                        name=zim_name,
                        file=f"zim/{dest_name}",
                        size_bytes=file_size,
                        blake3=checksum,
                    )
                )

                progress = 0.4 + 0.3 * (i + 1) / max(len(zim_files), 1)
                self._report_progress(f"Copied ZIM: {zim_id}", progress)

            # Copy optional config file
            if config_file and config_file.exists():
                shutil.copy2(config_file, staging / "config.toml")
                total_size += (staging / "config.toml").stat().st_size

            # Update manifest totals
            self._manifest.total_size_bytes = total_size

            # Write manifest
            self._report_progress("Writing manifest", 0.75)
            manifest_path = staging / "manifest.json"
            self._manifest.save(manifest_path)

            # Create archive
            self._report_progress("Creating archive", 0.8)
            archive_path = await self._create_archive(staging, output_name, compressed=compressed)

            # Compute archive checksum and update manifest in archive
            archive_checksum = compute_blake3(archive_path)
            self._manifest.checksum = archive_checksum

            self._report_progress("Data pack complete", 1.0)

            return archive_path

    async def _create_archive(
        self, staging: Path, output_name: str, compressed: bool = False
    ) -> Path:
        """
        Create the tar archive.

        Args:
            staging: Path to staging directory containing files to archive
            output_name: Output filename (should end with .tar or .tar.zst)
            compressed: If True, compress with zstd. If False, create uncompressed tar.

        Returns:
            Path to the created archive
        """
        # Determine final path based on compression flag
        if compressed:
            # Ensure output name ends with .tar.zst
            if not output_name.endswith(".tar.zst"):
                output_name = output_name.replace(".tar", "") + ".tar.zst"
            tar_path = self.output_dir / output_name.replace(".zst", "")
            final_path = self.output_dir / output_name
        else:
            # Ensure output name ends with .tar
            if output_name.endswith(".tar.zst"):
                output_name = output_name.replace(".tar.zst", ".tar")
            elif not output_name.endswith(".tar"):
                output_name = output_name + ".tar"
            tar_path = self.output_dir / output_name
            final_path = tar_path

        # Create tar archive
        logger.info(f"Creating tar archive: {tar_path}")
        with tarfile.open(tar_path, "w") as tar:
            for item in staging.iterdir():
                tar.add(item, arcname=item.name)

        if compressed:
            # Compress with zstd
            logger.info(f"Compressing with zstd: {final_path}")
            try:
                # Use system zstd if available (faster and better compression)
                result = subprocess.run(
                    ["zstd", "-19", "-T0", "-f", str(tar_path), "-o", str(final_path)],
                    capture_output=True,
                    check=True,
                )
                # Remove uncompressed tar
                tar_path.unlink()
            except (subprocess.CalledProcessError, FileNotFoundError):
                # Fallback: keep uncompressed tar
                logger.warning("zstd not found, archive will not be compressed")
                final_path = tar_path
        else:
            logger.info(f"Created uncompressed tar archive: {final_path}")

        return final_path

    async def _build_with_sources(
        self,
        models: list[tuple[str, Path | None, bool, str]],
        zim_files: list[tuple[str, str, Path]],
        config_file: Path | None = None,
        output_name: str = "doomsday-data.tar",
        compressed: bool = False,
    ) -> Path:
        """
        Build data pack with support for different model sources.

        Args:
            models: List of (model_id, path_or_none, is_default, source) tuples
                   source is 'gguf' for standalone files or 'ollama' for Ollama models
            zim_files: List of (zim_id, name, path) tuples for ZIM files
            config_file: Optional config.toml to include
            output_name: Output filename

        Returns:
            Path to the created data pack archive
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Create staging directory
        with tempfile.TemporaryDirectory(prefix="doomsday-data-") as tmp_dir:
            self._staging_dir = Path(tmp_dir)
            staging = self._staging_dir

            # Create directory structure
            # For Ollama models, we use the standard Ollama directory structure
            models_dir = staging / "models"
            zim_dir = staging / "zim"
            models_dir.mkdir()
            zim_dir.mkdir()

            self._report_progress("Creating data pack structure", 0.0)

            # Initialize manifest
            self._manifest = DataPackManifest(
                version=self.version,
                created_by=f"doomsday-builder {self.version}",
            )

            total_size = 0

            # Copy models based on their source
            self._report_progress("Copying model files", 0.1)
            for i, (model_id, model_path, is_default, source) in enumerate(models):
                if source == "ollama":
                    # Copy Ollama model with full structure (blobs + manifests)
                    logger.info(f"Copying Ollama model: {model_id}")
                    result = self._copy_ollama_model(model_id, models_dir)

                    if result:
                        file_size, checksums = result
                        total_size += file_size

                        # Use the first checksum (typically config) for manifest
                        checksum = checksums[0] if checksums else "unknown"

                        self._manifest.models.append(
                            DataPackModel(
                                id=model_id,
                                file=f"models/ollama:{model_id}",  # Special marker for Ollama format
                                size_bytes=file_size,
                                blake3=checksum,
                                default=is_default,
                            )
                        )
                    else:
                        logger.warning(f"Failed to copy Ollama model: {model_id}")

                elif source == "gguf" and model_path:
                    # Copy standalone GGUF file
                    if not model_path.exists():
                        raise FileNotFoundError(f"Model file not found: {model_path}")

                    dest_name = model_path.name
                    dest_path = models_dir / dest_name

                    logger.info(f"Copying GGUF model: {model_path.name}")
                    shutil.copy2(model_path, dest_path)

                    file_size = dest_path.stat().st_size
                    total_size += file_size

                    # Compute checksum
                    checksum = compute_blake3(dest_path)

                    self._manifest.models.append(
                        DataPackModel(
                            id=model_id,
                            file=f"models/{dest_name}",
                            size_bytes=file_size,
                            blake3=checksum,
                            default=is_default,
                        )
                    )

                progress = 0.1 + 0.3 * (i + 1) / max(len(models), 1)
                self._report_progress(f"Copied model: {model_id}", progress)

            # Copy ZIM files
            self._report_progress("Copying ZIM files", 0.4)
            for i, (zim_id, zim_name, zim_path) in enumerate(zim_files):
                if not zim_path.exists():
                    raise FileNotFoundError(f"ZIM file not found: {zim_path}")

                dest_name = zim_path.name
                dest_path = zim_dir / dest_name

                logger.info(f"Copying ZIM file: {zim_path.name}")
                shutil.copy2(zim_path, dest_path)

                file_size = dest_path.stat().st_size
                total_size += file_size

                # Compute checksum
                checksum = compute_blake3(dest_path)

                self._manifest.zim_files.append(
                    DataPackZim(
                        id=zim_id,
                        name=zim_name,
                        file=f"zim/{dest_name}",
                        size_bytes=file_size,
                        blake3=checksum,
                    )
                )

                progress = 0.4 + 0.3 * (i + 1) / max(len(zim_files), 1)
                self._report_progress(f"Copied ZIM: {zim_id}", progress)

            # Copy optional config file
            if config_file and config_file.exists():
                shutil.copy2(config_file, staging / "config.toml")
                total_size += (staging / "config.toml").stat().st_size

            # Update manifest totals
            self._manifest.total_size_bytes = total_size

            # Write manifest
            self._report_progress("Writing manifest", 0.75)
            manifest_path = staging / "manifest.json"
            self._manifest.save(manifest_path)

            # Create archive
            self._report_progress("Creating archive", 0.8)
            archive_path = await self._create_archive(staging, output_name, compressed=compressed)

            # Compute archive checksum and update manifest in archive
            archive_checksum = compute_blake3(archive_path)
            self._manifest.checksum = archive_checksum

            self._report_progress("Data pack complete", 1.0)

            return archive_path

    async def build_from_config(
        self,
        downloads_dir: Path,
        models_config: list,
        zim_config: list,
        config_file: Path | None = None,
        output_name: str = "doomsday-data.tar",
        compressed: bool = False,
    ) -> Path:
        """
        Build data pack from configuration objects.

        Args:
            downloads_dir: Directory containing downloaded files
            models_config: List of ModelConfig objects
            zim_config: List of ZimConfig objects
            config_file: Optional config.toml to include
            output_name: Output filename

        Returns:
            Path to the created data pack archive

        Raises:
            FileNotFoundError: If models are configured but not found
        """
        # Resolve model files - check both standalone GGUF and Ollama format
        # For Ollama models, we pass model_id with source='ollama'
        # For standalone GGUF, we pass the file path
        models: list[tuple[str, Path | None, bool, str]] = []  # (id, path, default, source)
        missing_models: list[str] = []

        for i, model in enumerate(models_config):
            is_default = i == 0  # First model is default

            # First, check if it's a standalone GGUF file
            gguf_path = self._find_model_file(downloads_dir, model.id)
            if gguf_path:
                models.append((model.id, gguf_path, is_default, "gguf"))
                continue

            # Check if it's available in Ollama
            ollama_result = self._find_ollama_model(model.id)
            if ollama_result:
                models.append((model.id, None, is_default, "ollama"))
                continue

            missing_models.append(model.id)
            logger.warning(f"Model file not found for: {model.id}")

        # If models were configured but none were found, raise an error
        if models_config and not models:
            raise FileNotFoundError(
                f"No models found. Configured models: {', '.join(m.id for m in models_config)}. "
                f"Missing: {', '.join(missing_models)}. "
                f"Please run 'doomsday download' first to download models, "
                f"or ensure model files are in the downloads directory."
            )

        # Resolve ZIM files
        zim_files: list[tuple[str, str, Path]] = []
        for zim in zim_config:
            zim_path = downloads_dir / f"{zim.id}.zim"
            if not zim_path.exists():
                # Try just the filename
                for f in downloads_dir.glob("*.zim"):
                    if zim.id in f.name:
                        zim_path = f
                        break

            if zim_path.exists():
                zim_files.append((zim.id, zim.name, zim_path))
            else:
                logger.warning(f"ZIM file not found for: {zim.id}")

        return await self._build_with_sources(
            models=models,
            zim_files=zim_files,
            config_file=config_file,
            output_name=output_name,
            compressed=compressed,
        )

    def _find_ollama_model(self, model_id: str) -> tuple[Path, dict] | None:
        """
        Find an Ollama model by ID and return its manifest info.

        Args:
            model_id: Model ID like "qwen3:1.7b"

        Returns:
            Tuple of (manifest_path, manifest_dict) or None if not found
        """
        import json

        ollama_models = Path.home() / ".ollama" / "models"
        if not ollama_models.exists():
            logger.debug(f"Ollama models directory not found: {ollama_models}")
            return None

        # Parse model_id to get name and tag
        if ":" in model_id:
            name, tag = model_id.split(":", 1)
        else:
            name, tag = model_id, "latest"

        # Find the manifest file
        manifest_path = ollama_models / "manifests" / "registry.ollama.ai" / "library" / name / tag

        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text())
                logger.info(f"Found Ollama model '{model_id}' at {manifest_path}")
                return (manifest_path, manifest)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning(f"Failed to read manifest for {model_id}: {e}")
        else:
            logger.debug(f"Ollama manifest not found: {manifest_path}")

        return None

    def _copy_ollama_model(
        self,
        model_id: str,
        dest_models_dir: Path,
    ) -> tuple[int, list[str]] | None:
        """
        Copy a complete Ollama model (manifest + blobs) to destination.

        Args:
            model_id: Model ID like "qwen3:1.7b"
            dest_models_dir: Destination models directory (Ollama format)

        Returns:
            Tuple of (total_size, list_of_blob_checksums) or None if not found
        """
        import json

        result = self._find_ollama_model(model_id)
        if not result:
            return None

        manifest_path, manifest = result
        ollama_models = Path.home() / ".ollama" / "models"

        # Parse model_id to get name and tag
        if ":" in model_id:
            name, tag = model_id.split(":", 1)
        else:
            name, tag = model_id, "latest"

        # Create destination directory structure
        dest_blobs = dest_models_dir / "blobs"
        dest_manifest_dir = dest_models_dir / "manifests" / "registry.ollama.ai" / "library" / name
        dest_blobs.mkdir(parents=True, exist_ok=True)
        dest_manifest_dir.mkdir(parents=True, exist_ok=True)

        total_size = 0
        checksums = []

        # Collect all blobs to copy (config + layers)
        blobs_to_copy = []

        # Config blob
        config = manifest.get("config", {})
        if config.get("digest"):
            blobs_to_copy.append(config)

        # Layer blobs
        blobs_to_copy.extend(manifest.get("layers", []))

        # Copy each blob
        for blob in blobs_to_copy:
            digest = blob.get("digest", "")
            if not digest:
                continue

            blob_filename = digest.replace(":", "-")
            src_blob = ollama_models / "blobs" / blob_filename
            dest_blob = dest_blobs / blob_filename

            if src_blob.exists() and not dest_blob.exists():
                logger.info(f"Copying blob: {blob_filename[:20]}...")
                shutil.copy2(src_blob, dest_blob)

            if dest_blob.exists():
                total_size += dest_blob.stat().st_size
                checksums.append(digest)

        # Copy the manifest file
        dest_manifest = dest_manifest_dir / tag
        shutil.copy2(manifest_path, dest_manifest)
        total_size += dest_manifest.stat().st_size

        return (total_size, checksums)

    def _find_model_file(self, downloads_dir: Path, model_id: str) -> Path | None:
        """
        Find a standalone GGUF model file by ID.

        Searches in downloads_dir for .gguf files.
        For Ollama models, use _find_ollama_model instead.
        """
        # Normalize model_id (e.g., "qwen3:1.7b" -> "qwen3-1.7b")
        normalized_id = model_id.replace(":", "-").replace("/", "-")

        # Search downloads directory for .gguf files
        models_dir = downloads_dir / "models"
        search_dirs = [downloads_dir]
        if models_dir.exists():
            search_dirs.append(models_dir)

        for search_dir in search_dirs:
            for pattern in [f"{normalized_id}*.gguf", f"*{normalized_id}*.gguf"]:
                matches = list(search_dir.glob(pattern))
                if matches:
                    logger.info(f"Found GGUF model '{model_id}' at {matches[0]}")
                    return matches[0]

        logger.debug(f"GGUF model not found for '{model_id}' in {downloads_dir}")
        return None

    def get_manifest(self) -> DataPackManifest | None:
        """Get the manifest from the last build."""
        return self._manifest


async def extract_datapack(
    archive_path: Path,
    output_dir: Path,
    verify_checksums: bool = True,
) -> DataPackManifest:
    """
    Extract a data pack archive and verify contents.

    Args:
        archive_path: Path to the .tar.zst archive
        output_dir: Directory to extract to
        verify_checksums: Whether to verify BLAKE3 checksums

    Returns:
        The manifest from the data pack
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Decompress zstd if needed
    if archive_path.suffix == ".zst":
        try:
            # Use system zstd
            tar_path = output_dir / archive_path.stem
            subprocess.run(
                ["zstd", "-d", str(archive_path), "-o", str(tar_path)],
                capture_output=True,
                check=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            raise RuntimeError("zstd not found, cannot decompress archive")
    else:
        tar_path = archive_path

    # Extract tar
    with tarfile.open(tar_path, "r") as tar:
        tar.extractall(output_dir)

    # Clean up decompressed tar if we created it
    if archive_path.suffix == ".zst" and tar_path.exists():
        tar_path.unlink()

    # Load and verify manifest
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.exists():
        raise ValueError("Data pack missing manifest.json")

    manifest = DataPackManifest.load(manifest_path)

    if verify_checksums:
        # Verify model checksums
        for model in manifest.models:
            model_path = output_dir / model.file
            if not model_path.exists():
                raise ValueError(f"Model file missing: {model.file}")

            actual_checksum = compute_blake3(model_path)
            if actual_checksum != model.blake3:
                raise ValueError(
                    f"Model checksum mismatch for {model.file}: "
                    f"expected {model.blake3}, got {actual_checksum}"
                )

        # Verify ZIM checksums
        for zim in manifest.zim_files:
            zim_path = output_dir / zim.file
            if not zim_path.exists():
                raise ValueError(f"ZIM file missing: {zim.file}")

            actual_checksum = compute_blake3(zim_path)
            if actual_checksum != zim.blake3:
                raise ValueError(
                    f"ZIM checksum mismatch for {zim.file}: "
                    f"expected {zim.blake3}, got {actual_checksum}"
                )

    return manifest
