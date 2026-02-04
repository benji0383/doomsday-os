"""
Bootc-based image builder for Doomsday OS.

This module creates bootable ISOs using bootc-image-builder instead of mkosi.
It builds a container image from a Containerfile, then converts it to a
bootable ISO using bootc-image-builder.
"""

import asyncio
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable

from pydantic import BaseModel


class BootcBuildStage(str, Enum):
    """Stages of the bootc build process."""

    VALIDATE = "validate"
    CONTAINER_BUILD = "container_build"
    IMAGE_BUILD = "image_build"


class BootcBuildStatus(str, Enum):
    """Status of a build step."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class BootcBuildStep:
    """A single step in the bootc build process."""

    name: str
    description: str
    stage: BootcBuildStage
    status: BootcBuildStatus = BootcBuildStatus.PENDING
    error: str | None = None
    duration_seconds: float | None = None


@dataclass
class BootcBuildProgress:
    """Tracks progress of the bootc build."""

    steps: list[BootcBuildStep] = field(default_factory=list)
    current_step_index: int = 0
    total_steps: int = 0

    @property
    def current_step(self) -> BootcBuildStep | None:
        """Get the current step being executed."""
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None

    @property
    def percent_complete(self) -> float:
        """Get overall completion percentage."""
        if self.total_steps == 0:
            return 0.0
        completed = sum(1 for s in self.steps if s.status == BootcBuildStatus.COMPLETED)
        return (completed / self.total_steps) * 100


@dataclass
class BootcBuildResult:
    """Result of the bootc build."""

    success: bool
    output_path: Path | None = None
    container_image: str | None = None
    error: str | None = None
    duration_seconds: float = 0.0
    image_size_bytes: int = 0


class BootcBuildOptions(BaseModel):
    """Options for bootc image build."""

    model_config = {"arbitrary_types_allowed": True}

    # Required inputs
    fat_binary: Path
    data_pack: Path

    # Output
    output_path: Path = Path("doomsday.iso")
    output_type: str = "iso"  # iso, qcow2, raw, vmdk, ami

    # Build options
    cache_dir: Path | None = None
    keep_container: bool = False
    container_tag: str = "doomsday-os:latest"
    bootc_builder_image: str = "quay.io/centos-bootc/bootc-image-builder:latest"
    config_file: Path | None = None

    # Container build options
    containerfile: Path = Path("Containerfile.doomsday")
    build_context: Path = Path(".")  # Directory to use as build context for podman build
    fat_binary_path_for_build: str | None = (
        None  # Path to use for COPY in Containerfile (relative to build_context)
    )
    data_pack_path_for_build: str | None = (
        None  # Path to use for COPY in Containerfile (relative to build_context)
    )


class BootcImageBuilder:
    """
    Bootc-based image builder for Doomsday OS.

    Creates a bootable ISO by:
    1. Building a container image from Containerfile.doomsday
    2. Using bootc-image-builder to convert it to a bootable ISO
    """

    def __init__(self, options: BootcBuildOptions) -> None:
        """Initialize the bootc image builder."""
        self.options = options
        self.progress = BootcBuildProgress()
        self._progress_callback: Callable[[BootcBuildProgress], None] | None = None
        self._build_dir: Path | None = None

    def set_progress_callback(self, callback: Callable[[BootcBuildProgress], None]) -> None:
        """Set a callback to receive progress updates."""
        self._progress_callback = callback

    def _notify_progress(self) -> None:
        """Notify the progress callback if set."""
        if self._progress_callback:
            self._progress_callback(self.progress)

    def _init_steps(self) -> None:
        """Initialize build steps."""
        self.progress.steps = [
            BootcBuildStep(
                name="validate_inputs",
                description="Validate fat binary and data pack",
                stage=BootcBuildStage.VALIDATE,
            ),
            BootcBuildStep(
                name="check_dependencies",
                description="Check podman and bootc-image-builder",
                stage=BootcBuildStage.VALIDATE,
            ),
            BootcBuildStep(
                name="build_container",
                description="Build container image with podman",
                stage=BootcBuildStage.CONTAINER_BUILD,
            ),
            BootcBuildStep(
                name="build_bootable_image",
                description="Convert container to bootable ISO",
                stage=BootcBuildStage.IMAGE_BUILD,
            ),
        ]
        self.progress.total_steps = len(self.progress.steps)

    async def build(self) -> BootcBuildResult:
        """Execute the bootc build process."""
        import time

        start_time = time.monotonic()
        self._init_steps()
        self._notify_progress()

        try:
            for i, step in enumerate(self.progress.steps):
                self.progress.current_step_index = i
                step.status = BootcBuildStatus.RUNNING
                self._notify_progress()

                step_start = time.monotonic()
                await self._execute_step(step)
                step.duration_seconds = time.monotonic() - step_start
                step.status = BootcBuildStatus.COMPLETED
                self._notify_progress()

            duration = time.monotonic() - start_time

            output_size = 0
            if self.options.output_path.exists():
                output_size = self.options.output_path.stat().st_size

            return BootcBuildResult(
                success=True,
                output_path=self.options.output_path,
                container_image=self.options.container_tag,
                duration_seconds=duration,
                image_size_bytes=output_size,
            )

        except Exception as e:
            if self.progress.current_step:
                self.progress.current_step.status = BootcBuildStatus.FAILED
                self.progress.current_step.error = str(e)
            self._notify_progress()

            return BootcBuildResult(
                success=False,
                error=str(e),
                duration_seconds=time.monotonic() - start_time,
            )

    async def _execute_step(self, step: BootcBuildStep) -> None:
        """Execute a single build step."""
        method = getattr(self, f"_step_{step.name}", None)
        if method is None:
            raise NotImplementedError(f"Step not implemented: {step.name}")
        await method()

    # --- Step implementations ---

    async def _step_validate_inputs(self) -> None:
        """Validate that input files exist."""
        if not self.options.fat_binary.exists():
            raise FileNotFoundError(
                f"Fat binary not found: {self.options.fat_binary}\n"
                f"Build it with: uv run doomsday build-binary"
            )

        if not self.options.data_pack.exists():
            raise FileNotFoundError(
                f"Data pack not found: {self.options.data_pack}\n"
                f"Build it with: uv run doomsday build-data"
            )

        # Verify fat binary is executable
        if not self.options.fat_binary.stat().st_mode & 0o111:
            raise ValueError(f"Fat binary is not executable: {self.options.fat_binary}")

        # Check Containerfile exists
        if not self.options.containerfile.exists():
            raise FileNotFoundError(
                f"Containerfile not found: {self.options.containerfile}\n"
                f"Make sure Containerfile.doomsday exists in the project root."
            )

    async def _step_check_dependencies(self) -> None:
        """Check that required tools are available."""
        required = ["podman"]
        missing = []

        for tool in required:
            if shutil.which(tool) is None:
                missing.append(tool)

        if missing:
            raise RuntimeError(
                f"Missing required tools: {', '.join(missing)}\n"
                f"Install with: sudo dnf install {' '.join(missing)}"
            )

        # Check if podman machine is running (for macOS/Windows)
        result = subprocess.run(
            ["podman", "machine", "list", "--format", "json"],
            capture_output=True,
            text=True,
        )

        # Try to run a simple podman command to verify it's working
        result = subprocess.run(
            ["podman", "version"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Podman is not running or not configured properly:\n{result.stderr}"
            )

    async def _step_build_container(self) -> None:
        """Build the container image with podman."""
        # Use the paths specified for the build (relative to build context)
        # Fall back to the original paths if not specified
        fat_binary_path = self.options.fat_binary_path_for_build or str(self.options.fat_binary)
        data_pack_path = self.options.data_pack_path_for_build or str(self.options.data_pack)

        # Build the container image
        cmd = [
            "podman",
            "build",
            "-t",
            self.options.container_tag,
            "-f",
            str(self.options.containerfile),
            "--build-arg",
            f"FAT_BINARY_PATH={fat_binary_path}",
            "--build-arg",
            f"DATA_PACK_PATH={data_pack_path}",
            str(self.options.build_context),
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise RuntimeError(f"Container build failed:\n{result.stderr}\n{result.stdout}")

    async def _step_build_bootable_image(self) -> None:
        """Convert container to bootable image using bootc-image-builder."""
        # Create output directory
        self.options.output_path.parent.mkdir(parents=True, exist_ok=True)

        # Build the bootc-image-builder command
        cmd = [
            "podman",
            "run",
            "--rm",
            "-it",
            "--privileged",
            "--pull=newer",
            "--security-opt",
            "label=type:unconfined_t",
            "-v",
            f"{self.options.output_path.parent.absolute()}:/output",
            "-v",
            "/var/lib/containers/storage:/var/lib/containers/storage",
        ]

        # Mount rootless containers storage if it exists (for rootless podman)
        import os

        user_storage = Path.home() / ".local/share/containers/storage"
        if user_storage.exists():
            cmd.extend(
                [
                    "-v",
                    f"{user_storage}:/var/lib/containers/storage:ro",
                ]
            )

        # Also check for XDG_RUNTIME_DIR containers storage
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
        if runtime_dir:
            runtime_storage = Path(runtime_dir) / "containers"
            if runtime_storage.exists():
                cmd.extend(
                    [
                        "-v",
                        f"{runtime_storage}:/run/containers:ro",
                    ]
                )

        # Add config file if provided
        if self.options.config_file and self.options.config_file.exists():
            cmd.extend(
                [
                    "-v",
                    f"{self.options.config_file.absolute()}:/config.toml:ro",
                ]
            )
            cmd.extend(["--config", "/config.toml"])

        # Add the builder image and arguments
        cmd.extend(
            [
                self.options.bootc_builder_image,
                "--type",
                self.options.output_type,
                "--output",
                "/output",
                "--local",  # Use local container storage, don't try to pull from registry
            ]
        )

        # Add the container image reference with localhost prefix for local images
        cmd.append(f"localhost/{self.options.container_tag}")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise RuntimeError(f"Bootc image build failed:\n{result.stderr}\n{result.stdout}")

        # The output file will be in the output directory with a name based on type
        # For ISO: bootiso/doomsday-os.iso
        # For QCOW2: qcow2/disk.qcow2
        # etc.

        # Find the actual output file
        output_dir = self.options.output_path.parent
        possible_names = {
            "iso": ["bootiso/doomsday-os.iso", "bootiso/*.iso"],
            "qcow2": ["qcow2/disk.qcow2", "qcow2/*.qcow2"],
            "raw": ["raw/disk.raw", "raw/*.raw"],
            "vmdk": ["vmdk/disk.vmdk", "vmdk/*.vmdk"],
        }

        found_output = None
        for pattern in possible_names.get(self.options.output_type, []):
            matches = list(output_dir.glob(pattern))
            if matches:
                found_output = matches[0]
                break

        if found_output and found_output != self.options.output_path:
            # Rename to the desired output path
            shutil.move(found_output, self.options.output_path)

        if not self.options.output_path.exists():
            raise FileNotFoundError(
                f"Expected output file not found: {self.options.output_path}\n"
                f"Build may have succeeded but output is in unexpected location.\n"
                f"Check {output_dir} for generated files."
            )

    def cleanup(self) -> None:
        """Clean up resources."""
        if not self.options.keep_container:
            # Remove the container image
            subprocess.run(
                ["podman", "rmi", self.options.container_tag],
                capture_output=True,
            )
