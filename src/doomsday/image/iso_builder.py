"""
Simplified ISO builder for Doomsday OS.

This module creates a bootable ISO with just two files:
1. The fat binary (doomsday) 
2. The data pack (doomsday-data.tar.zst)

The ISO boots into a minimal Linux system that:
1. Extracts the data pack to /opt/doomsday/data
2. Runs `doomsday serve --data /opt/doomsday/data` in background
3. Launches `doomsday tui` on the console

This is a complete rewrite from the old multi-service approach.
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
    output_path: Path = Path("doomsday.iso")
    
    # Build options
    cache_dir: Path | None = None
    keep_build_dir: bool = False
    volume_label: str = "DOOMSDAY"


def generate_doomsday_service() -> str:
    """
    Generate the single systemd service for Doomsday.
    
    This service runs `doomsday serve --data /opt/doomsday/data` which:
    - Starts kiwix-serve internally
    - Starts ollama internally
    - Starts the API server
    
    All subprocess management is handled by the fat binary.
    """
    return """\
[Unit]
Description=Doomsday AI Agent System
Documentation=https://github.com/doomsday-os
After=local-fs.target network.target

[Service]
Type=simple
ExecStart=/opt/doomsday/doomsday serve --data /opt/doomsday/data
Restart=always
RestartSec=5
TimeoutStartSec=300

# The fat binary manages all subprocesses internally
# No need for separate ollama, kiwix, agent-runtime services

# Environment
Environment="HOME=/root"
Environment="TERM=xterm-256color"

# Resource limits
LimitNOFILE=65536
MemoryMax=90%

[Install]
WantedBy=multi-user.target
"""


def generate_doomsday_tui_service() -> str:
    """
    Generate the TUI service that runs on tty1.
    
    This connects to the running doomsday server and provides the UI.
    """
    return """\
[Unit]
Description=Doomsday TUI Interface
Documentation=https://github.com/doomsday-os
After=doomsday.service
Requires=doomsday.service

[Service]
Type=simple
ExecStartPre=/bin/sleep 5
ExecStart=/opt/doomsday/doomsday tui
Restart=always
RestartSec=3
StandardInput=tty
StandardOutput=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
TTYVTDisallocate=yes

Environment="TERM=xterm-256color"

[Install]
WantedBy=multi-user.target
"""


def generate_first_boot_script() -> str:
    """
    Generate the first boot script that extracts the data pack.
    
    This script:
    1. Shows progress messages on the console
    2. Extracts doomsday-data.tar.zst to /opt/doomsday/data
    3. Sets up the environment
    """
    return '''\
#!/bin/bash
# Doomsday OS First Boot Script
# Extracts the data pack and prepares the system

set -e

# Colors for output
RED='\\033[0;31m'
GREEN='\\033[0;32m'
YELLOW='\\033[1;33m'
BLUE='\\033[0;34m'
CYAN='\\033[0;36m'
NC='\\033[0m' # No Color
BOLD='\\033[1m'

# Print with color
print_step() {
    echo -e "${CYAN}[DOOMSDAY]${NC} ${BOLD}$1${NC}"
}

print_success() {
    echo -e "${GREEN}[  OK  ]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_info() {
    echo -e "${BLUE}[INFO ]${NC} $1"
}

# Clear screen and show banner
clear
echo -e "${CYAN}"
cat << 'EOF'
    ____                                    __           
   / __ \\____  ____  ____ ___  _____  ____/ /___ ___  __
  / / / / __ \\/ __ \\/ __ `__ \\/ ___/ / __  / __ `/ / / /
 / /_/ / /_/ / /_/ / / / / / (__  ) / /_/ / /_/ / /_/ / 
/_____/\\____/\\____/_/ /_/ /_/____/  \\__,_/\\__,_/\\__, /  
                                               /____/   
          AI Agents for the End of the World
EOF
echo -e "${NC}"
echo ""

# Check if first boot marker exists
MARKER_FILE="/opt/doomsday/.first_boot_complete"
DATA_PACK="/opt/doomsday/doomsday-data.tar.zst"
DATA_DIR="/opt/doomsday/data"
BINARY="/opt/doomsday/doomsday"

if [ -f "$MARKER_FILE" ]; then
    print_info "System already initialized. Skipping first boot setup."
    exit 0
fi

print_step "Starting first boot initialization..."
echo ""

# Step 1: Verify files exist
print_step "Step 1/4: Verifying installation files..."

if [ ! -f "$BINARY" ]; then
    print_error "Fat binary not found at $BINARY"
    exit 1
fi
print_success "Fat binary found ($(du -h "$BINARY" | cut -f1))"

if [ ! -f "$DATA_PACK" ]; then
    print_error "Data pack not found at $DATA_PACK"
    exit 1
fi
print_success "Data pack found ($(du -h "$DATA_PACK" | cut -f1))"
echo ""

# Step 2: Create data directory
print_step "Step 2/4: Creating data directory..."
mkdir -p "$DATA_DIR"
print_success "Created $DATA_DIR"
echo ""

# Step 3: Extract data pack
print_step "Step 3/4: Extracting data pack (this may take a while)..."
print_info "Source: $DATA_PACK"
print_info "Destination: $DATA_DIR"
echo ""

# Extract with progress
cd "$DATA_DIR"
if command -v pv &> /dev/null; then
    # Use pv for progress if available
    pv "$DATA_PACK" | tar --zstd -xf -
else
    # Fall back to tar with verbose
    tar --zstd -xvf "$DATA_PACK" 2>&1 | while read line; do
        echo -ne "\\r\\033[K${BLUE}[INFO ]${NC} Extracting: ${line:0:60}"
    done
    echo ""
fi

# Show what was extracted
print_success "Extraction complete!"
echo ""
print_info "Contents:"
if [ -d "$DATA_DIR/models" ]; then
    model_count=$(find "$DATA_DIR/models" -name "*.gguf" -o -name "sha256-*" 2>/dev/null | wc -l)
    model_size=$(du -sh "$DATA_DIR/models" 2>/dev/null | cut -f1)
    print_info "  - Models: $model_count files ($model_size)"
fi
if [ -d "$DATA_DIR/zim" ]; then
    zim_count=$(find "$DATA_DIR/zim" -name "*.zim" 2>/dev/null | wc -l)
    zim_size=$(du -sh "$DATA_DIR/zim" 2>/dev/null | cut -f1)
    print_info "  - ZIM files: $zim_count files ($zim_size)"
fi
echo ""

# Step 4: Mark first boot complete
print_step "Step 4/4: Finalizing setup..."

# Make binary executable (should already be, but just in case)
chmod +x "$BINARY"

# Create marker file
touch "$MARKER_FILE"
print_success "First boot marker created"
echo ""

# Summary
echo -e "${GREEN}${BOLD}"
echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║           DOOMSDAY OS INITIALIZATION COMPLETE                 ║"
echo "╚═══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"
echo ""
print_info "The system will now start the Doomsday services."
print_info "The TUI will appear shortly on this console."
echo ""
'''


def generate_first_boot_service() -> str:
    """Generate the systemd service for first boot."""
    return """\
[Unit]
Description=Doomsday First Boot Setup
Documentation=https://github.com/doomsday-os
ConditionPathExists=!/opt/doomsday/.first_boot_complete
DefaultDependencies=no
After=local-fs.target
Before=doomsday.service

[Service]
Type=oneshot
ExecStart=/opt/doomsday/first-boot.sh
RemainAfterExit=yes
StandardOutput=tty
StandardError=tty
TTYPath=/dev/tty1
TTYReset=yes
TimeoutStartSec=600

[Install]
WantedBy=multi-user.target
"""


def generate_getty_override() -> str:
    """Generate getty override to disable login on tty1."""
    return """\
# Disable automatic login on tty1 - we use it for the TUI
[Service]
ExecStart=
ExecStart=-/sbin/agetty --skip-login --nonewline --noissue --autologin root --noclear %I $TERM
"""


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

[Content]
Bootable=yes
Bootloader=grub
UnifiedKernelImages=no

# Minimal packages - just what we need to boot and run
Packages=
    # Boot essentials
    systemd
    systemd-boot
    kernel-core
    linux-firmware
    
    # Required for extraction
    tar
    zstd
    pv
    
    # Networking (optional but useful)
    NetworkManager
    
    # Utilities
    bash
    coreutils
    util-linux
    
    # For TUI
    ncurses
    ncurses-libs

[Validation]
SecureBoot=no

[Host]
QemuMem=4G
QemuSmp=4
"""


def generate_mkosi_postinst() -> str:
    """Generate post-install script for mkosi."""
    return """\
#!/bin/bash
set -e

# Services are enabled via symlinks in the skeleton, no need for systemctl enable

# Disable unnecessary services for faster boot (ignore errors if service doesn't exist)
systemctl mask systemd-firstboot.service 2>/dev/null || true
systemctl mask systemd-machine-id-commit.service 2>/dev/null || true

# Set default target via symlink (systemctl set-default doesn't work in chroot)
mkdir -p /etc/systemd/system
ln -sf /usr/lib/systemd/system/multi-user.target /etc/systemd/system/default.target

# Create doomsday directory
mkdir -p /opt/doomsday

# Set hostname
echo "doomsday" > /etc/hostname

# Configure basic system
cat > /etc/os-release << 'EOF'
NAME="Doomsday OS"
VERSION="0.1.0"
ID=doomsday
ID_LIKE=fedora
VERSION_ID=0.1.0
PRETTY_NAME="Doomsday OS 0.1.0"
HOME_URL="https://github.com/doomsday-os"
EOF

echo "Doomsday OS post-install complete"
"""


class ISOBuilder:
    """
    Simplified ISO builder for Doomsday OS.
    
    Creates a bootable ISO containing:
    - Minimal Fedora base (via mkosi)
    - The fat binary
    - The data pack
    - Systemd services for automatic startup
    """
    
    def __init__(self, options: ISOBuildOptions) -> None:
        """Initialize the ISO builder."""
        self.options = options
        self.progress = ISOBuildProgress()
        self._progress_callback: Callable[[ISOBuildProgress], None] | None = None
        self._build_dir: Path | None = None
    
    def set_progress_callback(
        self, callback: Callable[[ISOBuildProgress], None]
    ) -> None:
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
            ISOBuildStep(
                name="write_systemd_services",
                description="Generate systemd service files",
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
                name="write_boot_scripts",
                description="Generate boot scripts",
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
            raise ValueError(
                f"Fat binary is not executable: {self.options.fat_binary}"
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
        (self._build_dir / "mkosi.skeleton" / "opt" / "doomsday").mkdir(parents=True)
        (self._build_dir / "mkosi.skeleton" / "etc" / "systemd" / "system").mkdir(parents=True)
        (self._build_dir / "mkosi.extra").mkdir(exist_ok=True)
        (self._build_dir / "mkosi.postinst.d").mkdir(exist_ok=True)
    
    async def _step_write_mkosi_config(self) -> None:
        """Write mkosi configuration files."""
        assert self._build_dir is not None
        
        # Main config
        (self._build_dir / "mkosi.conf").write_text(
            generate_mkosi_conf(self.options.volume_label)
        )
        
        # Post-install script
        postinst = self._build_dir / "mkosi.postinst.d" / "50-doomsday.sh"
        postinst.write_text(generate_mkosi_postinst())
        postinst.chmod(0o755)
    
    async def _step_write_systemd_services(self) -> None:
        """Write systemd service files."""
        assert self._build_dir is not None
        
        systemd_dir = self._build_dir / "mkosi.skeleton" / "etc" / "systemd" / "system"
        
        # Main doomsday service
        (systemd_dir / "doomsday.service").write_text(generate_doomsday_service())
        
        # TUI service
        (systemd_dir / "doomsday-tui.service").write_text(generate_doomsday_tui_service())
        
        # First boot service
        (systemd_dir / "doomsday-first-boot.service").write_text(generate_first_boot_service())
        
        # Create symlinks to enable services (instead of using systemctl enable)
        # This is more reliable in chroot/container build environments
        multi_user_wants = systemd_dir / "multi-user.target.wants"
        multi_user_wants.mkdir(exist_ok=True)
        
        # Enable doomsday-first-boot.service
        (multi_user_wants / "doomsday-first-boot.service").symlink_to(
            "/etc/systemd/system/doomsday-first-boot.service"
        )
        # Enable doomsday.service
        (multi_user_wants / "doomsday.service").symlink_to(
            "/etc/systemd/system/doomsday.service"
        )
        # Enable doomsday-tui.service
        (multi_user_wants / "doomsday-tui.service").symlink_to(
            "/etc/systemd/system/doomsday-tui.service"
        )
        
        # Getty override for tty1
        getty_dir = systemd_dir / "getty@tty1.service.d"
        getty_dir.mkdir(exist_ok=True)
        (getty_dir / "override.conf").write_text(generate_getty_override())
    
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
    
    async def _step_write_boot_scripts(self) -> None:
        """Write boot and initialization scripts."""
        assert self._build_dir is not None
        
        # First boot script
        script = self._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "first-boot.sh"
        script.write_text(generate_first_boot_script())
        script.chmod(0o755)
    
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
            raise RuntimeError(
                f"mkosi build failed:\n{result.stderr}\n{result.stdout}"
            )
    
    async def _step_convert_to_iso(self) -> None:
        """Convert the disk image to ISO format."""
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
            raise FileNotFoundError(
                f"mkosi output not found. Expected: {disk_image}\n"
                f"Build directory contents: {list(self._build_dir.iterdir())}"
            )
        
        # For now, just copy the disk image
        # TODO: Convert to proper hybrid ISO with xorriso
        # The disk image can be directly written to USB with dd
        shutil.copy2(disk_image, self.options.output_path)
