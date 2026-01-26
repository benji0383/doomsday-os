"""
mkosi execution and ISO generation for Doomsday OS.

This module provides:
- mkosi command execution with progress tracking
- Hybrid ISO generation (bootable from both USB and CD)
- Build artifact management
"""

import asyncio
import shutil
import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable

from .mkosi import MkosiConfig


class MkosiOutputFormat(str, Enum):
    """Output formats supported by mkosi."""
    
    DISK = "disk"      # Raw disk image
    ISO = "iso"        # ISO 9660 image (requires additional tools)
    DIRECTORY = "directory"  # Unpacked filesystem
    TAR = "tar"        # Tar archive
    CPIO = "cpio"      # CPIO archive
    UKI = "uki"        # Unified Kernel Image


@dataclass
class MkosiRunResult:
    """Result of a mkosi build run."""
    
    success: bool
    output_path: Path | None = None
    error: str | None = None
    stdout: str = ""
    stderr: str = ""
    duration_seconds: float = 0.0


@dataclass
class MkosiRunner:
    """
    Runs mkosi to build Doomsday OS images.
    
    This class handles:
    - Invoking mkosi with correct arguments
    - Capturing build output
    - Post-processing to create hybrid ISOs
    """
    
    build_dir: Path
    config: MkosiConfig
    progress_callback: Callable[[str], None] | None = None
    
    def _notify(self, message: str) -> None:
        """Send a progress notification."""
        if self.progress_callback:
            self.progress_callback(message)
    
    def check_mkosi_available(self) -> tuple[bool, str]:
        """
        Check if mkosi is available and return version info.
        
        Returns:
            Tuple of (available, version_or_error)
        """
        try:
            result = subprocess.run(
                ["mkosi", "--version"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0:
                version = result.stdout.strip()
                return True, version
            return False, result.stderr.strip()
        except FileNotFoundError:
            return False, "mkosi not found in PATH"
        except subprocess.TimeoutExpired:
            return False, "mkosi version check timed out"
        except Exception as e:
            return False, str(e)
    
    def check_required_tools(self) -> dict[str, bool]:
        """
        Check if required tools for ISO generation are available.
        
        Returns:
            Dictionary mapping tool names to availability
        """
        tools = {
            "mkosi": False,
            "mksquashfs": False,
            "xorriso": False,  # For hybrid ISO
            "grub2-mkrescue": False,  # Alternative ISO method
        }
        
        for tool in tools:
            tools[tool] = shutil.which(tool) is not None
        
        return tools
    
    async def build(self, output_format: MkosiOutputFormat = MkosiOutputFormat.DISK) -> MkosiRunResult:
        """
        Run mkosi to build the image.
        
        Args:
            output_format: Desired output format
            
        Returns:
            MkosiRunResult with build status
        """
        import time
        
        start_time = time.monotonic()
        
        # Check mkosi availability
        available, version_or_error = self.check_mkosi_available()
        if not available:
            return MkosiRunResult(
                success=False,
                error=f"mkosi not available: {version_or_error}",
            )
        
        self._notify(f"Using {version_or_error}")
        
        # Build the command
        cmd = self._build_mkosi_command(output_format)
        
        self._notify(f"Running: {' '.join(cmd)}")
        
        try:
            # Run mkosi
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.build_dir,
            )
            
            stdout_lines = []
            stderr_lines = []
            
            # Stream output
            async def read_stream(stream, lines: list, prefix: str):
                while True:
                    line = await stream.readline()
                    if not line:
                        break
                    line_str = line.decode().rstrip()
                    lines.append(line_str)
                    self._notify(f"{prefix}: {line_str}")
            
            await asyncio.gather(
                read_stream(process.stdout, stdout_lines, "mkosi"),
                read_stream(process.stderr, stderr_lines, "mkosi"),
            )
            
            await process.wait()
            
            duration = time.monotonic() - start_time
            
            if process.returncode != 0:
                return MkosiRunResult(
                    success=False,
                    error=f"mkosi exited with code {process.returncode}",
                    stdout="\n".join(stdout_lines),
                    stderr="\n".join(stderr_lines),
                    duration_seconds=duration,
                )
            
            # Find output file
            output_path = self._find_output_file(output_format)
            
            return MkosiRunResult(
                success=True,
                output_path=output_path,
                stdout="\n".join(stdout_lines),
                stderr="\n".join(stderr_lines),
                duration_seconds=duration,
            )
            
        except Exception as e:
            return MkosiRunResult(
                success=False,
                error=str(e),
                duration_seconds=time.monotonic() - start_time,
            )
    
    def _build_mkosi_command(self, output_format: MkosiOutputFormat) -> list[str]:
        """Build the mkosi command line."""
        cmd = [
            "mkosi",
            "--force",  # Overwrite existing output
            "--directory", str(self.build_dir),
        ]
        
        # Set output format
        if output_format != MkosiOutputFormat.DISK:
            cmd.extend(["--format", output_format.value])
        
        cmd.append("build")
        
        return cmd
    
    def _find_output_file(self, output_format: MkosiOutputFormat) -> Path | None:
        """Find the output file after a successful build."""
        output_dir = self.build_dir / "output"
        
        if not output_dir.exists():
            return None
        
        # Look for the image file based on format
        # Include compressed variants (.zst, .xz, .gz)
        extensions = {
            MkosiOutputFormat.DISK: [".raw.zst", ".raw.xz", ".raw.gz", ".raw", ".img"],
            MkosiOutputFormat.TAR: [".tar.zst", ".tar.xz", ".tar.gz", ".tar"],
            MkosiOutputFormat.CPIO: [".cpio.zst", ".cpio"],
            MkosiOutputFormat.UKI: [".efi", ".uki"],
            MkosiOutputFormat.DIRECTORY: [],
        }
        
        for ext in extensions.get(output_format, []):
            for path in output_dir.glob(f"*{ext}"):
                # Skip symlinks to avoid duplicates
                if not path.is_symlink():
                    return path
        
        # For directory format, return the directory itself
        if output_format == MkosiOutputFormat.DIRECTORY:
            for path in output_dir.iterdir():
                if path.is_dir() and path.name.startswith(self.config.image_id):
                    return path
        
        # Return any image file found (fallback)
        for path in output_dir.iterdir():
            if path.is_file() and not path.is_symlink():
                name = path.name
                if name.endswith((".raw.zst", ".raw", ".img")):
                    return path
        
        return None


@dataclass 
class HybridIsoCreator:
    """
    Creates hybrid ISO images from mkosi output.
    
    A hybrid ISO can boot from both:
    - CD/DVD (El Torito boot)
    - USB drive (written directly with dd)
    """
    
    source_image: Path  # mkosi disk image or directory
    output_path: Path
    volume_label: str = "DOOMSDAY"
    progress_callback: Callable[[str], None] | None = None
    
    def _notify(self, message: str) -> None:
        """Send a progress notification."""
        if self.progress_callback:
            self.progress_callback(message)
    
    def check_xorriso_available(self) -> bool:
        """Check if xorriso is available for ISO creation."""
        return shutil.which("xorriso") is not None
    
    async def create_iso_with_xorriso(
        self,
        boot_catalog: Path | None = None,
        efi_image: Path | None = None,
    ) -> MkosiRunResult:
        """
        Create a hybrid bootable ISO using xorriso.
        
        This creates an ISO that can boot via:
        - BIOS (El Torito with isolinux/grub)
        - UEFI (EFI System Partition)
        - USB (isohybrid MBR)
        
        Args:
            boot_catalog: Path to boot catalog (auto-detected if None)
            efi_image: Path to EFI boot image (auto-detected if None)
            
        Returns:
            MkosiRunResult with build status
        """
        import time
        
        start_time = time.monotonic()
        
        if not self.check_xorriso_available():
            return MkosiRunResult(
                success=False,
                error="xorriso not found. Install with: sudo dnf install xorriso",
            )
        
        self._notify("Creating hybrid ISO with xorriso...")
        
        # Build xorriso command
        cmd = self._build_xorriso_command(boot_catalog, efi_image)
        
        self._notify(f"Running: {' '.join(cmd)}")
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            stdout, stderr = await process.communicate()
            duration = time.monotonic() - start_time
            
            if process.returncode != 0:
                return MkosiRunResult(
                    success=False,
                    error=f"xorriso exited with code {process.returncode}",
                    stdout=stdout.decode(),
                    stderr=stderr.decode(),
                    duration_seconds=duration,
                )
            
            # Verify output
            if not self.output_path.exists():
                return MkosiRunResult(
                    success=False,
                    error=f"ISO not created at {self.output_path}",
                    stdout=stdout.decode(),
                    stderr=stderr.decode(),
                    duration_seconds=duration,
                )
            
            self._notify(f"ISO created: {self.output_path}")
            
            return MkosiRunResult(
                success=True,
                output_path=self.output_path,
                stdout=stdout.decode(),
                stderr=stderr.decode(),
                duration_seconds=duration,
            )
            
        except Exception as e:
            return MkosiRunResult(
                success=False,
                error=str(e),
                duration_seconds=time.monotonic() - start_time,
            )
    
    def _build_xorriso_command(
        self,
        boot_catalog: Path | None,
        efi_image: Path | None,
    ) -> list[str]:
        """Build the xorriso command for hybrid ISO creation."""
        cmd = [
            "xorriso",
            "-as", "mkisofs",
            "-o", str(self.output_path),
            "-V", self.volume_label[:32],  # Volume label (max 32 chars)
            "-J",  # Joliet extensions (Windows compatibility)
            "-r",  # Rock Ridge extensions (Unix permissions)
            "-iso-level", "3",  # Allow files > 4GB
        ]
        
        # BIOS boot (El Torito)
        if boot_catalog:
            cmd.extend([
                "-b", str(boot_catalog.relative_to(self.source_image)),
                "-c", "boot.catalog",
                "-no-emul-boot",
                "-boot-load-size", "4",
                "-boot-info-table",
            ])
        
        # EFI boot
        if efi_image:
            cmd.extend([
                "-eltorito-alt-boot",
                "-e", str(efi_image.relative_to(self.source_image)),
                "-no-emul-boot",
            ])
        
        # Make it a hybrid ISO (bootable from USB)
        cmd.extend([
            "-isohybrid-mbr", "/usr/share/syslinux/isohdpfx.bin",
        ])
        
        # Source directory
        cmd.append(str(self.source_image))
        
        return cmd


def generate_iso_creation_script(
    source_dir: Path,
    output_path: Path,
    volume_label: str = "DOOMSDAY",
) -> str:
    """
    Generate a shell script for creating a hybrid ISO.
    
    This script can be used if mkosi doesn't directly support ISO output,
    or for manual ISO creation.
    
    Args:
        source_dir: Directory containing the filesystem to pack
        output_path: Where to write the ISO
        volume_label: ISO volume label
        
    Returns:
        Shell script content
    """
    return f"""\
#!/bin/bash
# Doomsday OS ISO creation script
# Creates a hybrid bootable ISO from a directory

set -e

SOURCE_DIR="{source_dir}"
OUTPUT_PATH="{output_path}"
VOLUME_LABEL="{volume_label}"

echo "=== Creating Doomsday OS Hybrid ISO ==="
echo "Source: $SOURCE_DIR"
echo "Output: $OUTPUT_PATH"

# Check for required tools
command -v xorriso >/dev/null 2>&1 || {{ echo "Error: xorriso not found"; exit 1; }}
command -v mksquashfs >/dev/null 2>&1 || {{ echo "Error: mksquashfs not found"; exit 1; }}

# Create temporary directory for ISO structure
WORK_DIR=$(mktemp -d)
trap "rm -rf $WORK_DIR" EXIT

echo "Working directory: $WORK_DIR"

# Create ISO directory structure
mkdir -p "$WORK_DIR/LiveOS"
mkdir -p "$WORK_DIR/EFI/BOOT"
mkdir -p "$WORK_DIR/boot/grub"

# Create SquashFS root filesystem
echo "Creating SquashFS filesystem..."
mksquashfs "$SOURCE_DIR" "$WORK_DIR/LiveOS/squashfs.img" \\
    -comp zstd \\
    -Xcompression-level 19 \\
    -b 256K \\
    -noappend \\
    -progress

# Copy boot files
echo "Copying boot files..."
if [ -d "$SOURCE_DIR/boot" ]; then
    cp -a "$SOURCE_DIR/boot/vmlinuz-"* "$WORK_DIR/boot/vmlinuz" 2>/dev/null || true
    cp -a "$SOURCE_DIR/boot/initramfs-"*.img "$WORK_DIR/boot/initramfs.img" 2>/dev/null || true
fi

# Copy EFI files
if [ -d "$SOURCE_DIR/boot/efi/EFI" ]; then
    cp -a "$SOURCE_DIR/boot/efi/EFI/BOOT/"* "$WORK_DIR/EFI/BOOT/" 2>/dev/null || true
fi

# Generate GRUB configuration for ISO
cat > "$WORK_DIR/boot/grub/grub.cfg" << 'GRUBCFG'
set timeout=5
set default=0

menuentry "Doomsday OS" {{
    linux /boot/vmlinuz root=live:CDLABEL=$VOLUME_LABEL rd.live.image rd.live.overlay.overlayfs=1 quiet
    initrd /boot/initramfs.img
}}

menuentry "Doomsday OS (Safe Mode)" {{
    linux /boot/vmlinuz root=live:CDLABEL=$VOLUME_LABEL rd.live.image rd.live.overlay.overlayfs=1 nomodeset
    initrd /boot/initramfs.img
}}
GRUBCFG

# Create the ISO
echo "Creating ISO..."
xorriso -as mkisofs \\
    -o "$OUTPUT_PATH" \\
    -V "$VOLUME_LABEL" \\
    -J -r \\
    -iso-level 3 \\
    -boot-info-table \\
    -eltorito-boot boot/grub/i386-pc/eltorito.img \\
    -no-emul-boot \\
    -eltorito-alt-boot \\
    -efi-boot EFI/BOOT/BOOTX64.EFI \\
    -no-emul-boot \\
    -isohybrid-gpt-basdat \\
    "$WORK_DIR"

echo "=== ISO Creation Complete ==="
echo "Output: $OUTPUT_PATH"
ls -lh "$OUTPUT_PATH"
"""


def get_iso_info(iso_path: Path) -> dict:
    """
    Get information about an ISO file.
    
    Args:
        iso_path: Path to the ISO file
        
    Returns:
        Dictionary with ISO information
    """
    info = {
        "path": str(iso_path),
        "exists": iso_path.exists(),
        "size_bytes": 0,
        "size_human": "",
        "volume_label": "",
    }
    
    if not iso_path.exists():
        return info
    
    info["size_bytes"] = iso_path.stat().st_size
    
    # Human-readable size
    size = info["size_bytes"]
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size < 1024:
            info["size_human"] = f"{size:.1f} {unit}"
            break
        size /= 1024
    
    # Try to get volume label with isoinfo
    try:
        result = subprocess.run(
            ["isoinfo", "-d", "-i", str(iso_path)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            for line in result.stdout.split("\n"):
                if "Volume id:" in line:
                    info["volume_label"] = line.split(":", 1)[1].strip()
                    break
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    
    return info
