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
            BuildStep(
                name="install_webui",
                description="Install web UI static files",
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
                name="bundle_ollama",
                description="Bundle Ollama binary and models",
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
            
            # Get actual output path and size
            actual_output = getattr(self, '_actual_output_path', None) or self.options.output_path
            output_size = 0
            if actual_output.exists():
                output_size = actual_output.stat().st_size
            
            return BuildResult(
                success=True,
                output_path=actual_output,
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
        (build_dir / "mkosi.postinst.d").mkdir(exist_ok=True)
    
    async def _step_copy_base_config(self) -> None:
        """Copy the mkosi base configuration and skeleton structure."""
        build_dir = self._get_build_dir()
        
        # Write mkosi.conf
        mkosi_config = self._generate_mkosi_config()
        (build_dir / "mkosi.conf").write_text(mkosi_config)
        
        # Write skeleton structure (base config files)
        from doomsday.image.mkosi import generate_mkosi_skeleton_structure
        
        skeleton = generate_mkosi_skeleton_structure()
        for path, content in skeleton.items():
            full_path = build_dir / "mkosi.skeleton" / path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            if content:
                full_path.write_text(content)
            else:
                full_path.touch()
        
        # Write post-installation script
        postinst_script = self._generate_postinst_script()
        postinst_path = build_dir / "mkosi.postinst.d" / "50-doomsday.sh"
        postinst_path.write_text(postinst_script)
        postinst_path.chmod(0o755)
    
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
        """Install the agent runtime into the image.
        
        The runtime consists of:
        1. The doomsday Python package source code
        2. Required dependencies (bundled via python-build-standalone)
        
        Note: We do NOT use pip install here - the mkosi chroot has no network.
        The Python standalone bundle includes all dependencies pre-installed.
        The doomsday package is added to PYTHONPATH via /etc/profile.d/doomsday-path.sh
        """
        import shutil
        
        build_dir = self._get_build_dir()
        
        # Create the doomsday package directory
        opt_dir = build_dir / "mkosi.extra" / "opt" / "doomsday"
        opt_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy the actual doomsday source package to the image
        # It will be used via PYTHONPATH, not pip install
        src_dir = Path(__file__).parent.parent  # src/doomsday
        doomsday_dest = opt_dir / "src" / "doomsday"
        
        if src_dir.exists():
            if doomsday_dest.exists():
                shutil.rmtree(doomsday_dest)
            shutil.copytree(
                src_dir, 
                doomsday_dest,
                ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo')
            )
        
        # Create /etc/profile.d/doomsday-path.sh via mkosi.extra
        # (can't create in postinst - filesystem is read-only then)
        profile_dir = build_dir / "mkosi.extra" / "etc" / "profile.d"
        profile_dir.mkdir(parents=True, exist_ok=True)
        profile_script = profile_dir / "doomsday-path.sh"
        profile_script.write_text('''# Doomsday OS Python path configuration
if [ -d /opt/python/bin ]; then
    export PATH="/opt/python/bin:$PATH"
fi
export PYTHONPATH="/opt/doomsday/src:${PYTHONPATH:-}"
''')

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
    
    async def _step_install_webui(self) -> None:
        """
        Install the web UI static files.
        
        The web UI is a SvelteKit application built with adapter-static,
        producing static HTML/JS/CSS files that are served by the
        FastAPI agent runtime.
        """
        if not self.options.include_web_ui:
            return
        
        import shutil
        
        build_dir = self._get_build_dir()
        webui_dest = build_dir / "mkosi.extra" / "opt" / "doomsday" / "webui"
        webui_dest.mkdir(parents=True, exist_ok=True)
        
        # Check if the web UI build exists in the project
        webui_build_paths = [
            Path("webui/build"),
        ]
        
        webui_source = None
        for path in webui_build_paths:
            if path.exists() and (path / "index.html").exists():
                webui_source = path
                break
        
        if webui_source:
            # Copy the entire build directory
            if webui_dest.exists():
                shutil.rmtree(webui_dest)
            shutil.copytree(webui_source, webui_dest)
        else:
            # Write a placeholder index.html explaining the web UI isn't available
            placeholder_html = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Doomsday OS - Web UI Not Available</title>
    <style>
        body { font-family: system-ui, sans-serif; max-width: 600px; margin: 50px auto; padding: 20px; }
        h1 { color: #e53e3e; }
        code { background: #f3f4f6; padding: 2px 6px; border-radius: 4px; }
    </style>
</head>
<body>
    <h1>Web UI Not Available</h1>
    <p>The web UI was not built before creating this image.</p>
    <p>To build the web UI:</p>
    <pre><code>cd webui
npm install
npm run build</code></pre>
    <p>Then rebuild the image.</p>
    <p>API documentation is available at <a href="/docs">/docs</a>.</p>
</body>
</html>
"""
            (webui_dest / "index.html").write_text(placeholder_html)
    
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
    
    async def _step_bundle_ollama(self) -> None:
        """Bundle Ollama binary and pre-downloaded models into the image.
        
        This step copies:
        1. The Ollama binary to /usr/local/bin/ollama
        2. Pre-downloaded model files to /data/models (Ollama's OLLAMA_MODELS path)
        
        For an air-gapped/offline OS, we cannot download anything at runtime.
        All models must be pre-downloaded during the `doomsday download` phase.
        """
        import shutil
        
        build_dir = self._get_build_dir()
        
        # 1. Bundle Ollama binary
        # Check for pre-downloaded binary in downloads dir
        ollama_binary_src = self.options.downloads_dir / "ollama"
        bin_dir = build_dir / "mkosi.extra" / "usr" / "local" / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        
        if ollama_binary_src.exists():
            shutil.copy2(ollama_binary_src, bin_dir / "ollama")
            (bin_dir / "ollama").chmod(0o755)
        else:
            # Check if ollama is installed on the host system
            host_ollama = shutil.which("ollama")
            if host_ollama:
                shutil.copy2(host_ollama, bin_dir / "ollama")
                (bin_dir / "ollama").chmod(0o755)
            else:
                # Write a placeholder that explains the situation
                placeholder = """#!/bin/bash
echo "ERROR: Ollama binary not found!"
echo ""
echo "The Ollama binary was not bundled into this image."
echo "To fix this, run 'doomsday download --include-ollama-binary' before building."
echo ""
echo "For an air-gapped OS, the Ollama binary must be pre-bundled."
exit 1
"""
                ollama_path = bin_dir / "ollama"
                ollama_path.write_text(placeholder)
                ollama_path.chmod(0o755)
        
        # 2. Bundle pre-downloaded Ollama models
        # Models are stored in ~/.ollama/models by OllamaDownloader
        # We copy them to /data/models in the image (OLLAMA_MODELS env var)
        ollama_models_src = Path.home() / ".ollama" / "models"
        models_dest = build_dir / "mkosi.extra" / "data" / "models"
        models_dest.mkdir(parents=True, exist_ok=True)
        
        if ollama_models_src.exists():
            # Copy the entire models directory structure
            for item in ollama_models_src.iterdir():
                src_path = ollama_models_src / item.name
                dst_path = models_dest / item.name
                if src_path.is_dir():
                    if dst_path.exists():
                        shutil.rmtree(dst_path)
                    shutil.copytree(src_path, dst_path)
                else:
                    shutil.copy2(src_path, dst_path)
        
        # 3. Write Ollama configuration to use /data/models
        config_dir = build_dir / "mkosi.extra" / "etc" / "doomsday"
        config_dir.mkdir(parents=True, exist_ok=True)
        
        model_ids = [m.id for m in self.config.models]
        ollama_config = f"""# Ollama configuration for Doomsday OS
# Models are pre-bundled - NO NETWORK REQUIRED

# Model storage location (must match OLLAMA_MODELS in ollama.service)
OLLAMA_MODELS=/data/models

# Bundled models
OLLAMA_BUNDLED_MODELS="{' '.join(model_ids)}"
"""
        (config_dir / "ollama.conf").write_text(ollama_config)
    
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
        
        # Store the actual output path for later use
        self._actual_output_path = result.output_path
        
        # For now, ISO creation from raw disk images requires complex processing
        # (mounting image, extracting filesystem, creating squashfs, setting up live boot)
        # Instead, we copy the raw disk image which works with QEMU and can be dd'd to USB
        if result.output_path:
            import shutil
            self.options.output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Determine output filename based on source
            if result.output_path.name.endswith('.raw.zst'):
                # Copy compressed raw image
                actual_output = self.options.output_path.with_suffix('.raw.zst')
                if str(self.options.output_path).endswith('.iso'):
                    # User requested ISO but we're providing raw disk image
                    actual_output = self.options.output_path.parent / (
                        self.options.output_path.stem + '.raw.zst'
                    )
            else:
                actual_output = self.options.output_path.with_suffix(result.output_path.suffix)
            
            if result.output_path != actual_output:
                shutil.copy2(result.output_path, actual_output)
            
            self._actual_output_path = actual_output
    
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
        # Use actual output path if available
        output_path = getattr(self, '_actual_output_path', None) or self.options.output_path
        
        if not output_path.exists():
            return
        
        # Use blake3 for fast checksumming
        try:
            import blake3
            
            hasher = blake3.blake3()
            with open(output_path, "rb") as f:
                while chunk := f.read(1024 * 1024):  # 1MB chunks
                    hasher.update(chunk)
            
            checksum = hasher.hexdigest()
            checksum_file = output_path.with_suffix(
                output_path.suffix + ".blake3"
            )
            checksum_file.write_text(f"{checksum}  {output_path.name}\n")
            
        except ImportError:
            # Fallback to SHA256 if blake3 not available
            import hashlib
            
            hasher = hashlib.sha256()
            with open(output_path, "rb") as f:
                while chunk := f.read(1024 * 1024):
                    hasher.update(chunk)
            
            checksum = hasher.hexdigest()
            checksum_file = output_path.with_suffix(
                output_path.suffix + ".sha256"
            )
            checksum_file.write_text(f"{checksum}  {output_path.name}\n")
    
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
        
        # Doomsday OS is designed for offline/air-gapped operation
        # The VM runs standalone without host network access
        qemu_config = QemuConfig(
            memory_mb=4096,
            cpus=2,
            enable_network=False,  # Simulate true offline/air-gapped operation
        )
        
        # Use actual output path if available, otherwise use configured path
        actual_image_path = getattr(self, '_actual_output_path', None) or self.options.output_path
        
        test_script = generate_qemu_test_script(actual_image_path, qemu_config)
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

# Include skeleton and extra trees
SkeletonTrees=mkosi.skeleton
ExtraTrees=mkosi.extra

# Post-installation scripts
PostInstallationScripts=mkosi.postinst.d

Packages=
    # Base system
    systemd
    systemd-resolved
    dbus
    passwd
    shadow-utils
    
    # Networking
    NetworkManager
    iproute
    iputils
    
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
    dracut-squash
    squashfs-tools
    
    # Kiwix
    kiwix-tools
    
    # Python for agent runtime (system Python as fallback)
    python3
    python3-pip
    python3-devel
    
    # Terminal and utilities
    tmux
    vim-minimal
    less
    grep
    findutils
    tar
    gzip
    xz
    zstd
    
    # Compression and filesystems
    dosfstools
    e2fsprogs
    
    # Hardware support
    hwdata
    pciutils
    usbutils
    
    # Core utilities
    util-linux
    coreutils
    bash
    sudo
    curl
    wget
"""
    
    def _generate_postinst_script(self) -> str:
        """Generate the mkosi post-installation script.
        
        This script runs inside the chroot after package installation
        but before the image is finalized.
        
        IMPORTANT: mkosi chroot has NO NETWORK access!
        - Do NOT use curl, wget, pip install, or any network operations
        - Users are created via sysusers.d (see _generate_sysusers_config)
        - Directories are created via tmpfiles.d (see _generate_tmpfiles_config)
        - Ollama binary must be pre-bundled during build
        - Python dependencies use standalone bundle
        
        This script only:
        1. Enables systemd services
        2. Makes scripts executable
        3. Sets up symlinks and paths
        """
        return '''#!/bin/bash
# mkosi post-installation script for Doomsday OS
# This script runs in the chroot after package installation
#
# IMPORTANT: NO NETWORK ACCESS in mkosi chroot!
# All assets must be pre-bundled. Users/directories are created
# via sysusers.d and tmpfiles.d.

set -e

echo "=== Doomsday OS Post-Installation ==="

# Make all doomsday scripts executable
echo "Setting up scripts..."
chmod +x /usr/local/bin/doomsday-* 2>/dev/null || true

# Make pre-bundled Ollama binary executable (if present)
if [ -f /usr/local/bin/ollama ]; then
    chmod +x /usr/local/bin/ollama
    echo "Ollama binary found and made executable"
fi

# Python environment is configured via /etc/profile.d/doomsday-path.sh
# (created in mkosi.extra, not here - filesystem is read-only during postinst)

# Enable systemd services
echo "Enabling services..."
systemctl enable ollama.service 2>/dev/null || true
systemctl enable kiwix.service 2>/dev/null || true
systemctl enable agent-runtime.service 2>/dev/null || true
systemctl enable doomsday-first-boot.service 2>/dev/null || true
systemctl enable doomsday-zram.service 2>/dev/null || true
systemctl enable doomsday-tui.service 2>/dev/null || true

# Set default target (use ln -sf because systemctl set-default doesn't work in chroot)
ln -sf /usr/lib/systemd/system/multi-user.target /etc/systemd/system/default.target 2>/dev/null || true

echo "=== Post-Installation Complete ==="
'''
