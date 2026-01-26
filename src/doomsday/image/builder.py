"""
Image builder for creating bootable Doomsday OS images.

This module handles the creation of bootable ISO/IMG files using mkosi
and assembles all components: base OS, ZIM files, LLM models, and services.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from doomsday.config import DoomsdayConfig


class BuildStage(str, Enum):
    """Stages of the image build process."""
    
    VALIDATE = "validate"
    PREPARE = "prepare"
    DOWNLOAD = "download"
    ASSEMBLE = "assemble"
    CONFIGURE = "configure"
    FINALIZE = "finalize"


class BuildStatus(str, Enum):
    """Status of a build operation."""
    
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class BuildStep:
    """A single step in the build process."""
    
    name: str
    description: str
    stage: BuildStage
    status: BuildStatus = BuildStatus.PENDING
    error: str | None = None
    duration_seconds: float | None = None


@dataclass
class BuildProgress:
    """Tracks progress of the build process."""
    
    steps: list[BuildStep] = field(default_factory=list)
    current_step_index: int = 0
    total_steps: int = 0
    
    @property
    def current_step(self) -> BuildStep | None:
        """Get the current step being executed."""
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None
    
    @property
    def percent_complete(self) -> float:
        """Get overall completion percentage."""
        if self.total_steps == 0:
            return 0.0
        completed = sum(1 for s in self.steps if s.status == BuildStatus.COMPLETED)
        return (completed / self.total_steps) * 100


@dataclass
class BuildResult:
    """Result of a build operation."""
    
    success: bool
    output_path: Path | None = None
    error: str | None = None
    duration_seconds: float = 0.0
    image_size_bytes: int = 0
    checksum: str | None = None


class BuildOptions(BaseModel):
    """Options for the build process."""
    
    model_config = {"arbitrary_types_allowed": True}
    
    # Output configuration
    output_path: Path = Path("doomsday.iso")
    output_format: str = "iso"  # "iso", "img", "raw"
    compression: str = "zstd"   # "zstd", "xz", "gzip", "none"
    
    # Content options
    include_web_ui: bool = True
    include_tui: bool = True
    default_interface: str = "tui"  # "tui" or "gui"
    
    # Build behavior
    cache_dir: Path | None = None
    downloads_dir: Path = Path("./downloads")
    force_rebuild: bool = False
    keep_build_dir: bool = False
    
    # Development options
    skip_download: bool = False  # Use existing downloads
    skip_checksum: bool = False  # Skip verification


class ImageBuilder:
    """
    Builds bootable Doomsday OS images.
    
    The build process follows these stages:
    1. VALIDATE - Verify configuration and requirements
    2. PREPARE - Set up build directories and environment
    3. DOWNLOAD - Download ZIM files and models (if not cached)
    4. ASSEMBLE - Copy files into image structure
    5. CONFIGURE - Generate systemd services and config files
    6. FINALIZE - Create the final ISO/IMG file
    """
    
    def __init__(
        self,
        config: DoomsdayConfig,
        options: BuildOptions | None = None,
    ) -> None:
        """
        Initialize the image builder.
        
        Args:
            config: Doomsday configuration with ZIM files and models
            options: Build options (uses defaults if not provided)
        """
        self.config = config
        self.options = options or BuildOptions()
        self.progress = BuildProgress()
        self._progress_callback: Callable[[BuildProgress], None] | None = None
    
    def set_progress_callback(
        self, callback: Callable[[BuildProgress], None]
    ) -> None:
        """Set a callback to receive progress updates."""
        self._progress_callback = callback
    
    def _notify_progress(self) -> None:
        """Notify the progress callback if set."""
        if self._progress_callback:
            self._progress_callback(self.progress)
    
    def _init_steps(self) -> None:
        """Initialize the build steps based on configuration."""
        self.progress.steps = [
            # Validation
            BuildStep(
                name="validate_config",
                description="Validate configuration",
                stage=BuildStage.VALIDATE,
            ),
            BuildStep(
                name="check_dependencies",
                description="Check build dependencies",
                stage=BuildStage.VALIDATE,
            ),
            BuildStep(
                name="validate_downloads",
                description="Verify downloaded assets",
                stage=BuildStage.VALIDATE,
            ),
            
            # Preparation
            BuildStep(
                name="create_build_dir",
                description="Create build directory",
                stage=BuildStage.PREPARE,
            ),
            BuildStep(
                name="copy_base_config",
                description="Copy mkosi configuration",
                stage=BuildStage.PREPARE,
            ),
            
            # Assembly
            BuildStep(
                name="copy_zim_files",
                description="Copy ZIM knowledge files",
                stage=BuildStage.ASSEMBLE,
            ),
            BuildStep(
                name="install_runtime",
                description="Install agent runtime",
                stage=BuildStage.ASSEMBLE,
            ),
            BuildStep(
                name="install_python_bundle",
                description="Install Python standalone bundle",
                stage=BuildStage.ASSEMBLE,
            ),
            BuildStep(
                name="install_tui",
                description="Install Rust TUI binary",
                stage=BuildStage.ASSEMBLE,
            ),
            
            # Configuration
            BuildStep(
                name="write_systemd_services",
                description="Generate systemd service files",
                stage=BuildStage.CONFIGURE,
            ),
            BuildStep(
                name="configure_squashfs",
                description="Configure SquashFS/live boot",
                stage=BuildStage.CONFIGURE,
            ),
            BuildStep(
                name="configure_ollama",
                description="Configure Ollama with models",
                stage=BuildStage.CONFIGURE,
            ),
            BuildStep(
                name="configure_kiwix",
                description="Configure Kiwix server",
                stage=BuildStage.CONFIGURE,
            ),
            BuildStep(
                name="configure_grub",
                description="Configure GRUB bootloader",
                stage=BuildStage.CONFIGURE,
            ),
            
            # Finalization
            BuildStep(
                name="run_mkosi",
                description="Build image with mkosi",
                stage=BuildStage.FINALIZE,
            ),
            BuildStep(
                name="compute_checksum",
                description="Compute image checksum",
                stage=BuildStage.FINALIZE,
            ),
            BuildStep(
                name="generate_test_scripts",
                description="Generate QEMU test scripts",
                stage=BuildStage.FINALIZE,
            ),
        ]
        self.progress.total_steps = len(self.progress.steps)
    
    async def build(self) -> BuildResult:
        """
        Execute the full build process.
        
        Returns:
            BuildResult with success status and output path
        """
        import time
        
        start_time = time.monotonic()
        self._init_steps()
        self._notify_progress()
        
        try:
            # Run each step
            for i, step in enumerate(self.progress.steps):
                self.progress.current_step_index = i
                step.status = BuildStatus.RUNNING
                self._notify_progress()
                
                step_start = time.monotonic()
                
                # Execute the step
                await self._execute_step(step)
                
                step.duration_seconds = time.monotonic() - step_start
                step.status = BuildStatus.COMPLETED
                self._notify_progress()
            
            # Calculate final stats
            duration = time.monotonic() - start_time
            
            # Get output file size
            output_size = 0
            if self.options.output_path.exists():
                output_size = self.options.output_path.stat().st_size
            
            return BuildResult(
                success=True,
                output_path=self.options.output_path,
                duration_seconds=duration,
                image_size_bytes=output_size,
            )
            
        except Exception as e:
            # Mark current step as failed
            if self.progress.current_step:
                self.progress.current_step.status = BuildStatus.FAILED
                self.progress.current_step.error = str(e)
            self._notify_progress()
            
            return BuildResult(
                success=False,
                error=str(e),
                duration_seconds=time.monotonic() - start_time,
            )
    
    async def _execute_step(self, step: BuildStep) -> None:
        """Execute a single build step."""
        method_name = f"_step_{step.name}"
        method = getattr(self, method_name, None)
        
        if method is None:
            raise NotImplementedError(f"Build step not implemented: {step.name}")
        
        await method()
    
    # --- Step implementations ---
    
    async def _step_validate_config(self) -> None:
        """Validate the configuration."""
        if not self.config.models:
            raise ValueError("No models configured. Run 'doomsday init' first.")
        
        if not self.config.zim_files:
            raise ValueError("No ZIM files configured. Run 'doomsday init' first.")
    
    async def _step_check_dependencies(self) -> None:
        """Check that required build tools are available."""
        import shutil
        
        required_tools = ["mkosi"]
        missing = []
        
        for tool in required_tools:
            if shutil.which(tool) is None:
                missing.append(tool)
        
        if missing:
            raise RuntimeError(
                f"Missing required tools: {', '.join(missing)}. "
                f"Install with: sudo dnf install {' '.join(missing)}"
            )
    
    async def _step_validate_downloads(self) -> None:
        """Verify that downloaded assets exist."""
        downloads_dir = self.options.downloads_dir
        
        # Check ZIM files
        for zim in self.config.zim_files:
            zim_path = downloads_dir / f"{zim.id}.zim"
            if not zim_path.exists():
                raise FileNotFoundError(
                    f"ZIM file not found: {zim_path}. "
                    f"Run 'doomsday download' first."
                )
    
    async def _step_create_build_dir(self) -> None:
        """Create the build directory structure."""
        build_dir = self._get_build_dir()
        build_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        (build_dir / "mkosi.skeleton").mkdir(exist_ok=True)
        (build_dir / "mkosi.extra").mkdir(exist_ok=True)
    
    async def _step_copy_base_config(self) -> None:
        """Copy the mkosi base configuration."""
        build_dir = self._get_build_dir()
        
        # Write mkosi.conf
        mkosi_config = self._generate_mkosi_config()
        (build_dir / "mkosi.conf").write_text(mkosi_config)
    
    async def _step_copy_zim_files(self) -> None:
        """Copy ZIM files to the image structure."""
        build_dir = self._get_build_dir()
        zim_dest = build_dir / "mkosi.extra" / "data" / "zim"
        zim_dest.mkdir(parents=True, exist_ok=True)
        
        import shutil
        
        for zim in self.config.zim_files:
            src = self.options.downloads_dir / f"{zim.id}.zim"
            dst = zim_dest / f"{zim.id}.zim"
            
            if not dst.exists():
                shutil.copy2(src, dst)
    
    async def _step_install_runtime(self) -> None:
        """Install the agent runtime into the image."""
        build_dir = self._get_build_dir()
        
        # Create the doomsday package directory
        opt_dir = build_dir / "mkosi.extra" / "opt" / "doomsday"
        opt_dir.mkdir(parents=True, exist_ok=True)
        
        # Write a requirements.txt file for the runtime
        requirements = """\
# Doomsday OS Runtime Dependencies
# These will be installed into the venv during post-install

typer[all]>=0.9.0
rich>=13.7.0
httpx>=0.26.0
pydantic>=2.5.0
tomli>=2.0.0
fastapi>=0.109.0
uvicorn>=0.27.0
ollama>=0.1.0
aiosqlite>=0.19.0
"""
        (opt_dir / "requirements.txt").write_text(requirements)
        
        # Create a marker file indicating runtime should be installed
        (opt_dir / ".install-runtime").touch()
    
    async def _step_install_python_bundle(self) -> None:
        """Install Python standalone bundle scripts and configuration."""
        build_dir = self._get_build_dir()
        extra_dir = build_dir / "mkosi.extra"
        
        from doomsday.image.python_bundle import (
            PythonBundleConfig,
            get_all_python_bundle_files,
            get_python_bundle_url,
        )
        
        # Generate Python bundle configuration
        config = PythonBundleConfig()
        
        # Get all Python bundle files (scripts and configs)
        bundle_files = get_all_python_bundle_files(config)
        
        for file_path, content in bundle_files.items():
            full_path = extra_dir / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content)
            
            # Make scripts executable
            if file_path.startswith("usr/local/bin/"):
                full_path.chmod(0o755)
        
        # Write the download URL to a config file for reference
        config_dir = extra_dir / "etc" / "doomsday"
        config_dir.mkdir(parents=True, exist_ok=True)
        
        python_config = f"""# Python Bundle Configuration for Doomsday OS
# This file contains the Python standalone build configuration.

PYTHON_VERSION="{config.version}"
PYTHON_RELEASE="{config.release}"
PYTHON_DOWNLOAD_URL="{get_python_bundle_url(config)}"
PYTHON_INSTALL_PATH="{config.install_path}"
"""
        (config_dir / "python.conf").write_text(python_config)
    
    async def _step_install_tui(self) -> None:
        """Install the Rust TUI binary."""
        build_dir = self._get_build_dir()
        bin_dir = build_dir / "mkosi.extra" / "usr" / "local" / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        
        # Check if the TUI binary exists in the project
        # First try the release build, then debug
        tui_paths = [
            Path("tui/target/release/doomsday-tui"),
            Path("tui/target/debug/doomsday-tui"),
        ]
        
        tui_binary = None
        for path in tui_paths:
            if path.exists():
                tui_binary = path
                break
        
        if tui_binary:
            import shutil
            shutil.copy2(tui_binary, bin_dir / "doomsday-tui")
            (bin_dir / "doomsday-tui").chmod(0o755)
        else:
            # Write a placeholder script that explains the TUI isn't available
            placeholder = """#!/bin/bash
echo "Doomsday TUI binary not found."
echo "Build the TUI with: cd tui && cargo build --release"
exit 1
"""
            tui_placeholder = bin_dir / "doomsday-tui"
            tui_placeholder.write_text(placeholder)
            tui_placeholder.chmod(0o755)
    
    async def _step_write_systemd_services(self) -> None:
        """Generate and write systemd service files."""
        build_dir = self._get_build_dir()
        systemd_dir = build_dir / "mkosi.extra" / "etc" / "systemd" / "system"
        systemd_dir.mkdir(parents=True, exist_ok=True)
        
        from doomsday.image.systemd import (
            generate_ollama_service,
            generate_kiwix_service,
            generate_agent_runtime_service,
            generate_doomsday_tui_service,
            generate_first_boot_service,
            generate_first_boot_script,
            generate_zram_service,
            generate_zram_script,
            generate_wait_for_services_script,
        )
        from doomsday.image.first_boot import get_all_first_boot_files
        
        # Write service files
        (systemd_dir / "ollama.service").write_text(generate_ollama_service())
        (systemd_dir / "kiwix.service").write_text(generate_kiwix_service())
        (systemd_dir / "agent-runtime.service").write_text(
            generate_agent_runtime_service()
        )
        (systemd_dir / "doomsday-tui.service").write_text(
            generate_doomsday_tui_service()
        )
        (systemd_dir / "doomsday-first-boot.service").write_text(
            generate_first_boot_service()
        )
        (systemd_dir / "doomsday-zram.service").write_text(
            generate_zram_service()
        )
        
        # Write helper scripts
        scripts_dir = build_dir / "mkosi.extra" / "usr" / "local" / "bin"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        
        wait_script = scripts_dir / "doomsday-wait-for-services"
        wait_script.write_text(generate_wait_for_services_script())
        wait_script.chmod(0o755)
        
        first_boot_script = scripts_dir / "doomsday-first-boot"
        first_boot_script.write_text(generate_first_boot_script())
        first_boot_script.chmod(0o755)
        
        zram_script = scripts_dir / "doomsday-setup-zram"
        zram_script.write_text(generate_zram_script())
        zram_script.chmod(0o755)
        
        # Write first-boot TUI files
        first_boot_files = get_all_first_boot_files()
        extra_dir = build_dir / "mkosi.extra"
        for file_path, content in first_boot_files.items():
            full_path = extra_dir / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content)
            
            # Make scripts executable
            if file_path.startswith("usr/local/bin/"):
                full_path.chmod(0o755)
    
    async def _step_configure_ollama(self) -> None:
        """Configure Ollama with selected models."""
        # Write a script to pull models on first boot
        build_dir = self._get_build_dir()
        scripts_dir = build_dir / "mkosi.extra" / "usr" / "local" / "bin"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        
        model_ids = [m.id for m in self.config.models]
        
        script = f"""#!/bin/bash
# First-boot model setup for Doomsday OS
# This script ensures all configured models are available

MODELS=({' '.join(f'"{m}"' for m in model_ids)})

for model in "${{MODELS[@]}}"; do
    if ! ollama list | grep -q "$model"; then
        echo "Pulling model: $model"
        ollama pull "$model"
    fi
done

echo "All models ready."
"""
        
        script_path = scripts_dir / "doomsday-setup-models"
        script_path.write_text(script)
        script_path.chmod(0o755)
    
    async def _step_configure_kiwix(self) -> None:
        """Configure Kiwix server."""
        build_dir = self._get_build_dir()
        config_dir = build_dir / "mkosi.extra" / "etc" / "doomsday"
        config_dir.mkdir(parents=True, exist_ok=True)
        
        # Write kiwix library configuration
        zim_paths = [f"/data/zim/{z.id}.zim" for z in self.config.zim_files]
        
        kiwix_config = f"""# Kiwix configuration for Doomsday OS
# ZIM files to serve

KIWIX_PORT=8080
KIWIX_ZIM_FILES="{' '.join(zim_paths)}"
"""
        
        (config_dir / "kiwix.conf").write_text(kiwix_config)
    
    async def _step_configure_squashfs(self) -> None:
        """Configure SquashFS and live boot settings."""
        build_dir = self._get_build_dir()
        extra_dir = build_dir / "mkosi.extra"
        
        from doomsday.image.squashfs import (
            LiveBootConfig,
            get_all_squashfs_files,
        )
        
        # Generate SquashFS configuration files
        squashfs_config = LiveBootConfig()
        squashfs_files = get_all_squashfs_files(squashfs_config)
        
        for file_path, content in squashfs_files.items():
            full_path = extra_dir / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content)
            
            # Make scripts executable
            if file_path.startswith("usr/local/bin/"):
                full_path.chmod(0o755)
    
    async def _step_configure_grub(self) -> None:
        """Configure the GRUB bootloader with live boot support."""
        build_dir = self._get_build_dir()
        grub_dir = build_dir / "mkosi.extra" / "etc" / "default"
        grub_dir.mkdir(parents=True, exist_ok=True)
        
        from doomsday.image.squashfs import LiveBootConfig, generate_live_boot_cmdline
        
        # Generate live boot kernel parameters
        live_config = LiveBootConfig()
        live_cmdline = generate_live_boot_cmdline(live_config)
        
        grub_config = f"""# GRUB configuration for Doomsday OS
GRUB_TIMEOUT=5
GRUB_DISTRIBUTOR="Doomsday OS"
GRUB_DEFAULT=0
GRUB_DISABLE_SUBMENU=true
GRUB_TERMINAL_OUTPUT="console"
GRUB_CMDLINE_LINUX="{live_cmdline}"
GRUB_DISABLE_RECOVERY=true
"""
        
        (grub_dir / "grub").write_text(grub_config)
    
    async def _step_run_mkosi(self) -> None:
        """Run mkosi to build the image."""
        from doomsday.image.mkosi_runner import (
            MkosiOutputFormat,
            MkosiRunner,
            HybridIsoCreator,
            generate_iso_creation_script,
        )
        from doomsday.image.mkosi import MkosiConfig
        
        build_dir = self._get_build_dir()
        
        # Create mkosi configuration
        # Note: mkosi doesn't support 'iso' format directly - we always build a disk image
        # and then convert to ISO using xorriso if needed
        mkosi_format = "disk"  # Always use disk for mkosi, ISO is created via post-processing
        if self.options.output_format in ("tar", "directory", "cpio"):
            mkosi_format = self.options.output_format
        
        mkosi_config = MkosiConfig(
            image_id="doomsday-os",
            image_version="1.0.0",
            output_format=mkosi_format,
            compression=self.options.compression,
        )
        
        # Create runner with progress callback
        def progress_cb(msg: str):
            if self._progress_callback:
                # Update current step description with mkosi output
                pass
        
        runner = MkosiRunner(
            build_dir=build_dir,
            config=mkosi_config,
            progress_callback=progress_cb,
        )
        
        # Check if mkosi is available
        available, version_or_error = runner.check_mkosi_available()
        if not available:
            # If mkosi not available, generate a script for manual execution
            self._generate_build_script(build_dir, mkosi_config)
            raise RuntimeError(
                f"mkosi not available: {version_or_error}. "
                f"A build script has been generated at {build_dir / 'build.sh'}. "
                f"Install mkosi and run the script manually, or run: "
                f"sudo dnf install mkosi"
            )
        
        # Determine output format
        output_format = MkosiOutputFormat.DISK
        if self.options.output_format == "iso":
            # mkosi builds disk first, then we convert to ISO
            output_format = MkosiOutputFormat.DISK
        
        # Run the build
        result = await runner.build(output_format)
        
        if not result.success:
            raise RuntimeError(f"mkosi build failed: {result.error}\n{result.stderr}")
        
        # If ISO output requested, create hybrid ISO from disk image
        if self.options.output_format == "iso" and result.output_path:
            iso_creator = HybridIsoCreator(
                source_image=result.output_path,
                output_path=self.options.output_path,
                volume_label="DOOMSDAY",
                progress_callback=progress_cb,
            )
            
            iso_result = await iso_creator.create_iso_with_xorriso()
            if not iso_result.success:
                # Generate a conversion script for manual execution
                script_path = self.options.output_path.parent / "convert-to-iso.sh"
                script_content = generate_iso_creation_script(
                    source_dir=result.output_path,
                    output_path=self.options.output_path,
                    volume_label="DOOMSDAY",
                )
                script_path.write_text(script_content)
                script_path.chmod(0o755)
                
                raise RuntimeError(
                    f"ISO conversion failed: {iso_result.error}. "
                    f"A conversion script has been generated at {script_path}. "
                    f"Install xorriso and run the script manually."
                )
        else:
            # For non-ISO output, copy/move the output file
            if result.output_path and result.output_path != self.options.output_path:
                import shutil
                self.options.output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(result.output_path, self.options.output_path)
    
    def _generate_build_script(self, build_dir: Path, config) -> None:
        """Generate a shell script for manual build execution."""
        script_content = f"""#!/bin/bash
# Doomsday OS Build Script
# Run this script to build the image manually
#
# Requirements:
#   - mkosi >= 20
#   - Root privileges (sudo)

set -e

cd "{build_dir}"

echo "=== Building Doomsday OS Image ==="
echo "Build directory: {build_dir}"
echo ""

# Check for mkosi
if ! command -v mkosi &> /dev/null; then
    echo "Error: mkosi not found. Install with:"
    echo "  sudo dnf install mkosi"
    exit 1
fi

# Run mkosi
sudo mkosi --force build

echo ""
echo "=== Build Complete ==="
echo "Output: {build_dir}/output/"
ls -lh "{build_dir}/output/"
"""
        script_path = build_dir / "build.sh"
        script_path.write_text(script_content)
        script_path.chmod(0o755)
    
    async def _step_compute_checksum(self) -> None:
        """Compute the checksum of the final image."""
        if not self.options.output_path.exists():
            return
        
        # Use blake3 for fast checksumming
        try:
            import blake3
            
            hasher = blake3.blake3()
            with open(self.options.output_path, "rb") as f:
                while chunk := f.read(1024 * 1024):  # 1MB chunks
                    hasher.update(chunk)
            
            checksum = hasher.hexdigest()
            checksum_file = self.options.output_path.with_suffix(
                self.options.output_path.suffix + ".blake3"
            )
            checksum_file.write_text(f"{checksum}  {self.options.output_path.name}\n")
            
        except ImportError:
            # Fallback to SHA256 if blake3 not available
            import hashlib
            
            hasher = hashlib.sha256()
            with open(self.options.output_path, "rb") as f:
                while chunk := f.read(1024 * 1024):
                    hasher.update(chunk)
            
            checksum = hasher.hexdigest()
            checksum_file = self.options.output_path.with_suffix(
                self.options.output_path.suffix + ".sha256"
            )
            checksum_file.write_text(f"{checksum}  {self.options.output_path.name}\n")
    
    async def _step_generate_test_scripts(self) -> None:
        """Generate QEMU test scripts for the image."""
        from doomsday.image.qemu import (
            QemuConfig,
            generate_qemu_test_script,
            generate_setup_persistence_script,
        )
        
        # Generate QEMU test script next to the image
        output_dir = self.options.output_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)
        
        qemu_config = QemuConfig(
            memory_mb=4096,
            cpus=2,
            forward_ports=[
                (8000, 8000),   # Agent runtime API
                (8080, 8080),   # Kiwix / Web UI
                (11434, 11434), # Ollama
            ],
        )
        
        test_script = generate_qemu_test_script(self.options.output_path, qemu_config)
        test_script_path = output_dir / "test-qemu.sh"
        test_script_path.write_text(test_script)
        test_script_path.chmod(0o755)
        
        # Also include persistence setup script in the image
        build_dir = self._get_build_dir()
        bin_dir = build_dir / "mkosi.extra" / "usr" / "local" / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        
        persistence_script = generate_setup_persistence_script()
        persistence_script_path = bin_dir / "doomsday-setup-persistence"
        persistence_script_path.write_text(persistence_script)
        persistence_script_path.chmod(0o755)
    
    # --- Helper methods ---
    
    def _get_build_dir(self) -> Path:
        """Get the build directory path."""
        if self.options.cache_dir:
            return self.options.cache_dir / "build"
        return Path(".doomsday-build").resolve()
    
    def _generate_mkosi_config(self) -> str:
        """Generate the mkosi.conf file content."""
        # mkosi doesn't support 'iso' format directly - we build a disk image
        # and convert to ISO afterwards. Map the output format appropriately.
        mkosi_format = self.options.output_format
        if mkosi_format == "iso":
            mkosi_format = "disk"
        
        return f"""# Doomsday OS mkosi configuration
# Generated by doomsday build

[Distribution]
Distribution=fedora
Release=41

[Output]
ImageId=doomsday-os
ImageVersion=1.0.0
OutputDirectory=output
Format={mkosi_format}
CompressOutput={self.options.compression != 'none'}
CompressLevel=3

[Content]
Bootable=yes
Bootloader=grub
WithDocs=no
CleanPackageMetadata=yes

Packages=
    # Base system
    systemd
    systemd-resolved
    systemd-boot
    dbus
    NetworkManager
    
    # Boot (EFI/GRUB required for bootable image)
    grub2-efi-x64
    grub2-efi-x64-modules
    grub2-tools
    shim-x64
    efibootmgr
    
    # Kernel and initrd
    kernel-core
    kernel-modules
    dracut
    dracut-live
    
    # Ollama dependencies
    curl
    
    # Kiwix
    kiwix-tools
    
    # Python for agent runtime
    python3
    python3-pip
    
    # Terminal
    tmux
    
    # Utilities
    util-linux
    coreutils
"""
