"""
Simplified ISO builder for Doomsday OS.

This module creates a bootable ISO with three essential items:
1. The fat binary (doomsday)
2. The data pack (doomsday-data.tar.zst)
3. Boot scripts (boot.sh and run-tui.sh)

The ISO boots into a minimal Linux system that auto-runs boot.sh,
which starts tmux with the server and TUI.

NO SYSTEMD NEEDED - just simple bash scripts!
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable
import shutil
import tempfile
import subprocess
import os

from pydantic import BaseModel


class ISOBuildStage(str, Enum):
    """Stages of the ISO build process."""

    VALIDATE = "validate"
    PREPARE = "prepare"
    ASSEMBLE = "assemble"
    BUILD = "build"


class ISOBuildStatus(str, Enum):
    """Status of a build step."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class ISOBuildStep:
    """A single step in the ISO build process."""

    name: str
    description: str
    stage: ISOBuildStage
    status: ISOBuildStatus = ISOBuildStatus.PENDING
    error: str | None = None
    duration_seconds: float | None = None


@dataclass
class ISOBuildProgress:
    """Tracks progress of the ISO build."""

    steps: list[ISOBuildStep] = field(default_factory=list)
    current_step_index: int = 0
    total_steps: int = 0

    @property
    def current_step(self) -> ISOBuildStep | None:
        """Get the current step being executed."""
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None

    @property
    def percent_complete(self) -> float:
        """Get overall completion percentage."""
        if self.total_steps == 0:
            return 0.0
        completed = sum(1 for s in self.steps if s.status == ISOBuildStatus.COMPLETED)
        return (completed / self.total_steps) * 100


@dataclass
class ISOBuildResult:
    """Result of the ISO build."""

    success: bool
    output_path: Path | None = None
    error: str | None = None
    duration_seconds: float = 0.0
    image_size_bytes: int = 0


class ISOBuildOptions(BaseModel):
    """Options for ISO build."""

    model_config = {"arbitrary_types_allowed": True}

    # Required inputs
    fat_binary: Path
    data_pack: Path

    # Output
    output_path: Path = Path("doomsday.raw")

    # Build options
    cache_dir: Path | None = None
    keep_build_dir: bool = False
    volume_label: str = "DOOMSDAY"


def generate_mkosi_conf(volume_label: str = "DOOMSDAY") -> str:
    """Generate mkosi configuration for minimal bootable image."""
    return f"""\
[Distribution]
Distribution=fedora
Release=41

[Output]
Format=disk
ImageId=doomsday
ImageVersion=0.1.0
CompressOutput=false

# Minimal packages - just what we need to boot and run
Packages=
    # Boot essentials
    systemd
    systemd-boot
    kernel
    kernel-modules
    linux-firmware
    dracut
    
    # Filesystem support
    xfsprogs
    e2fsprogs
    
    # Required for extraction
    tar
    zstd
    pv
    
    # Required for our boot script
    tmux
    bash
    coreutils
    util-linux
    curl
    
    # For TUI
    ncurses
    ncurses-libs

[Validation]
SecureBoot=no

[Content]
Bootable=yes
Bootloader=systemd-boot
UnifiedKernelImages=no
KernelCommandLine=rw quiet

[Runtime]
RAM=4G
"""


def generate_autologin_service() -> str:
    """Generate autologin service that runs boot.sh."""
    return """\
[Unit]
Description=Doomsday Auto-Start
After=systemd-user-sessions.service getty.target
Before=getty@tty1.service

[Service]
Type=simple
ExecStart=/opt/doomsday/boot.sh /opt/doomsday
StandardInput=tty
StandardOutput=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
Restart=always
RestartSec=1

# Run as root
User=root
Group=root

Environment="TERM=xterm-256color"
Environment="HOME=/root"
Environment="LANG=en_US.UTF-8"

[Install]
WantedBy=multi-user.target
"""


def generate_mkosi_postinst() -> str:
    """Generate post-install script for mkosi.

    NOTE: This runs in a read-only environment during the 'final' phase.
    All file writes should be done via mkosi.skeleton instead.
    This script should only run commands that don't write to disk.
    """
    return """\
#!/bin/bash
set -e

# Disable unnecessary services (uses symlinks, which work)
systemctl mask systemd-firstboot.service 2>/dev/null || true

# Disable timedatectl initialization to prevent timezone prompt
systemctl mask systemd-timedated.service 2>/dev/null || true

# Set default timezone to UTC (prevents interactive prompts)
ln -sf /usr/share/zoneinfo/UTC /etc/localtime 2>/dev/null || true

echo "Doomsday OS post-install complete"
"""


class ISOBuilder:
    """
    Simplified ISO builder for Doomsday OS.

    Creates a bootable ISO containing:
    - Minimal Fedora base (via mkosi)
    - The fat binary
    - The data pack
    - Boot scripts for automatic startup via tmux

    NO SYSTEMD SERVICES FOR DOOMSDAY - just simple bash scripts!
    """

    def __init__(self, options: ISOBuildOptions) -> None:
        """Initialize the ISO builder."""
        self.options = options
        self.progress = ISOBuildProgress()
        self._progress_callback: Callable[[ISOBuildProgress], None] | None = None
        self._build_dir: Path | None = None

        # Find the boot-script directory
        self._boot_script_dir = self._find_boot_script_dir()

    def _find_boot_script_dir(self) -> Path:
        """Find the boot-script directory."""
        # Try relative to this file
        module_dir = Path(__file__).parent
        candidates = [
            module_dir.parent.parent.parent / "boot-script",  # From src/doomsday/image/
            Path.cwd() / "boot-script",
            Path("/opt/doomsday/boot-script"),
        ]

        for candidate in candidates:
            if candidate.exists() and (candidate / "boot.sh").exists():
                return candidate

        # Return the first candidate even if it doesn't exist yet
        return candidates[0]

    def set_progress_callback(self, callback: Callable[[ISOBuildProgress], None]) -> None:
        """Set a callback to receive progress updates."""
        self._progress_callback = callback

    def _notify_progress(self) -> None:
        """Notify the progress callback if set."""
        if self._progress_callback:
            self._progress_callback(self.progress)

    def _init_steps(self) -> None:
        """Initialize build steps."""
        self.progress.steps = [
            # Validate
            ISOBuildStep(
                name="validate_inputs",
                description="Validate fat binary and data pack",
                stage=ISOBuildStage.VALIDATE,
            ),
            ISOBuildStep(
                name="check_dependencies",
                description="Check mkosi and required tools",
                stage=ISOBuildStage.VALIDATE,
            ),
            # Prepare
            ISOBuildStep(
                name="create_build_dir",
                description="Create build directory structure",
                stage=ISOBuildStage.PREPARE,
            ),
            ISOBuildStep(
                name="write_mkosi_config",
                description="Generate mkosi configuration",
                stage=ISOBuildStage.PREPARE,
            ),
            # Assemble
            ISOBuildStep(
                name="copy_fat_binary",
                description="Copy fat binary to image",
                stage=ISOBuildStage.ASSEMBLE,
            ),
            ISOBuildStep(
                name="copy_data_pack",
                description="Copy data pack to image",
                stage=ISOBuildStage.ASSEMBLE,
            ),
            ISOBuildStep(
                name="copy_boot_scripts",
                description="Copy boot scripts to image",
                stage=ISOBuildStage.ASSEMBLE,
            ),
            ISOBuildStep(
                name="write_autologin_service",
                description="Generate autologin service",
                stage=ISOBuildStage.ASSEMBLE,
            ),
            # Build
            ISOBuildStep(
                name="run_mkosi",
                description="Build image with mkosi",
                stage=ISOBuildStage.BUILD,
            ),
            ISOBuildStep(
                name="convert_to_iso",
                description="Convert disk image to ISO",
                stage=ISOBuildStage.BUILD,
            ),
        ]
        self.progress.total_steps = len(self.progress.steps)

    async def build(self) -> ISOBuildResult:
        """Execute the ISO build process."""
        import time

        start_time = time.monotonic()
        self._init_steps()
        self._notify_progress()

        try:
            for i, step in enumerate(self.progress.steps):
                self.progress.current_step_index = i
                step.status = ISOBuildStatus.RUNNING
                self._notify_progress()

                step_start = time.monotonic()
                await self._execute_step(step)
                step.duration_seconds = time.monotonic() - step_start
                step.status = ISOBuildStatus.COMPLETED
                self._notify_progress()

            duration = time.monotonic() - start_time

            output_size = 0
            if self.options.output_path.exists():
                output_size = self.options.output_path.stat().st_size

            return ISOBuildResult(
                success=True,
                output_path=self.options.output_path,
                duration_seconds=duration,
                image_size_bytes=output_size,
            )

        except Exception as e:
            if self.progress.current_step:
                self.progress.current_step.status = ISOBuildStatus.FAILED
                self.progress.current_step.error = str(e)
            self._notify_progress()

            return ISOBuildResult(
                success=False,
                error=str(e),
                duration_seconds=time.monotonic() - start_time,
            )
        finally:
            # Cleanup
            if self._build_dir and not self.options.keep_build_dir:
                if self._build_dir.exists():
                    shutil.rmtree(self._build_dir, ignore_errors=True)

    async def _execute_step(self, step: ISOBuildStep) -> None:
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
        if not os.access(self.options.fat_binary, os.X_OK):
            raise ValueError(f"Fat binary is not executable: {self.options.fat_binary}")

        # Verify boot scripts exist
        boot_sh = self._boot_script_dir / "boot.sh"
        run_tui_sh = self._boot_script_dir / "run-tui.sh"

        if not boot_sh.exists():
            raise FileNotFoundError(
                f"Boot script not found: {boot_sh}\nExpected in: {self._boot_script_dir}"
            )

        if not run_tui_sh.exists():
            raise FileNotFoundError(
                f"Run-TUI script not found: {run_tui_sh}\nExpected in: {self._boot_script_dir}"
            )

    async def _step_check_dependencies(self) -> None:
        """Check that required tools are available."""
        required = ["mkosi"]
        missing = []

        for tool in required:
            if shutil.which(tool) is None:
                missing.append(tool)

        if missing:
            raise RuntimeError(
                f"Missing required tools: {', '.join(missing)}\n"
                f"Install with: sudo dnf install {' '.join(missing)}"
            )

    async def _step_create_build_dir(self) -> None:
        """Create build directory structure."""
        if self.options.cache_dir:
            self._build_dir = self.options.cache_dir / "iso-build"
        else:
            self._build_dir = Path(tempfile.mkdtemp(prefix="doomsday-iso-"))

        self._build_dir.mkdir(parents=True, exist_ok=True)

        # Create mkosi structure
        skeleton = self._build_dir / "mkosi.skeleton"
        (skeleton / "opt" / "doomsday").mkdir(parents=True)
        (skeleton / "etc" / "systemd" / "system").mkdir(parents=True)
        (self._build_dir / "mkosi.extra").mkdir(exist_ok=True)
        (self._build_dir / "mkosi.postinst.d").mkdir(exist_ok=True)

        # Create hostname file in skeleton (avoids read-only fs issues)
        (skeleton / "etc" / "hostname").write_text("doomsday\n")

        # Create os-release in skeleton
        os_release = """\
NAME="Doomsday OS"
VERSION="0.1.0"
ID=doomsday
ID_LIKE=fedora
VERSION_ID=0.1.0
PRETTY_NAME="Doomsday OS 0.1.0"
HOME_URL="https://github.com/doomsday-os"
"""
        (skeleton / "etc" / "os-release").write_text(os_release)

    async def _step_write_mkosi_config(self) -> None:
        """Write mkosi configuration files."""
        assert self._build_dir is not None

        # Main config
        (self._build_dir / "mkosi.conf").write_text(generate_mkosi_conf(self.options.volume_label))

        # Post-install script
        postinst = self._build_dir / "mkosi.postinst.d" / "50-doomsday.sh"
        postinst.write_text(generate_mkosi_postinst())
        postinst.chmod(0o755)

    async def _step_copy_fat_binary(self) -> None:
        """Copy the fat binary to the image."""
        assert self._build_dir is not None

        dest = self._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "doomsday"
        shutil.copy2(self.options.fat_binary, dest)
        dest.chmod(0o755)

    async def _step_copy_data_pack(self) -> None:
        """Copy the data pack to the image."""
        assert self._build_dir is not None

        dest = self._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "doomsday-data.tar.zst"
        shutil.copy2(self.options.data_pack, dest)

    async def _step_copy_boot_scripts(self) -> None:
        """Copy boot scripts to the image."""
        assert self._build_dir is not None

        doomsday_dir = self._build_dir / "mkosi.skeleton" / "opt" / "doomsday"

        # Copy boot.sh
        boot_src = self._boot_script_dir / "boot.sh"
        boot_dest = doomsday_dir / "boot.sh"
        shutil.copy2(boot_src, boot_dest)
        boot_dest.chmod(0o755)

        # Copy run-tui.sh
        tui_src = self._boot_script_dir / "run-tui.sh"
        tui_dest = doomsday_dir / "run-tui.sh"
        shutil.copy2(tui_src, tui_dest)
        tui_dest.chmod(0o755)

    async def _step_write_autologin_service(self) -> None:
        """Write the autologin service that starts boot.sh."""
        assert self._build_dir is not None

        systemd_dir = self._build_dir / "mkosi.skeleton" / "etc" / "systemd" / "system"

        # Write the autologin service
        service_file = systemd_dir / "doomsday-boot.service"
        service_file.write_text(generate_autologin_service())

        # Enable the service via symlink
        multi_user_wants = systemd_dir / "multi-user.target.wants"
        multi_user_wants.mkdir(exist_ok=True)
        (multi_user_wants / "doomsday-boot.service").symlink_to(
            "/etc/systemd/system/doomsday-boot.service"
        )

        # Disable getty@tty1 to prevent login prompt
        getty_mask_dir = systemd_dir / "getty.target.wants"
        getty_mask_dir.mkdir(exist_ok=True)
        # Create a symlink to /dev/null to mask getty@tty1
        (getty_mask_dir / "getty@tty1.service").symlink_to("/dev/null")

    async def _step_run_mkosi(self) -> None:
        """Run mkosi to build the image."""
        assert self._build_dir is not None

        # Run mkosi
        result = subprocess.run(
            ["mkosi", "build"],
            cwd=self._build_dir,
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise RuntimeError(f"mkosi build failed:\n{result.stderr}\n{result.stdout}")

    async def _step_convert_to_iso(self) -> None:
        """Placeholder: keep mkosi's raw disk output as-is."""
        assert self._build_dir is not None

        # mkosi outputs to image.raw by default
        disk_image = self._build_dir / "image.raw"

        if not disk_image.exists():
            # Try other possible output names
            for name in ["doomsday.raw", "image.disk", "doomsday.disk"]:
                alt = self._build_dir / name
                if alt.exists():
                    disk_image = alt
                    break

        if not disk_image.exists():
            # Try versioned filenames like doomsday_0.1.0.raw
            for f in self._build_dir.glob("doomsday_*.raw"):
                disk_image = f
                break

        if not disk_image.exists():
            raise FileNotFoundError(
                f"mkosi output not found. Expected: {disk_image}\n"
                f"Build directory contents: {list(self._build_dir.iterdir())}"
            )

        # Placeholder: mkosi already produces a bootable raw disk image.
        # We keep it as-is (with a .raw extension) and do not attempt to
        # convert to a true ISO here.
        shutil.copy2(disk_image, self.options.output_path)
