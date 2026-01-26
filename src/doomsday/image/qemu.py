"""
QEMU testing utilities for Doomsday OS images.

This module provides utilities for:
- Testing bootable images in QEMU
- Automated boot testing
- Screenshot capture for documentation
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass
class QemuConfig:
    """Configuration for QEMU virtual machine."""
    
    # VM Hardware
    memory_mb: int = 4096           # RAM in MB
    cpus: int = 2                    # Number of CPU cores
    cpu_model: str = "host"          # CPU model (host, qemu64, etc.)
    
    # Display
    display: Literal["gtk", "sdl", "vnc", "none"] = "gtk"
    vnc_port: int = 5900             # VNC port if display=vnc
    
    # Boot settings
    boot_mode: Literal["uefi", "bios"] = "uefi"
    boot_timeout_seconds: int = 300  # Max wait for boot
    
    # Storage
    extra_disk_gb: int | None = None  # Additional disk for persistence
    
    # Network
    enable_network: bool = True
    forward_ports: list[tuple[int, int]] | None = None  # [(host, guest), ...]
    
    # Testing
    enable_kvm: bool = True          # Use hardware virtualization
    headless: bool = False           # Run without display


def generate_qemu_command(
    image_path: Path,
    config: QemuConfig | None = None,
    ovmf_path: Path | None = None,
) -> list[str]:
    """
    Generate QEMU command line for testing an image.
    
    Args:
        image_path: Path to the ISO or disk image
        config: QEMU configuration (uses defaults if not provided)
        ovmf_path: Path to OVMF UEFI firmware (auto-detected if not provided)
        
    Returns:
        Command as list of strings
    """
    if config is None:
        config = QemuConfig()
    
    # Detect OVMF path if not provided
    if config.boot_mode == "uefi" and ovmf_path is None:
        ovmf_paths = [
            Path("/usr/share/edk2/ovmf/OVMF_CODE.fd"),           # Fedora
            Path("/usr/share/OVMF/OVMF_CODE.fd"),                # Debian/Ubuntu
            Path("/usr/share/ovmf/x64/OVMF_CODE.fd"),            # Arch
            Path("/usr/share/edk2-ovmf/x64/OVMF_CODE.fd"),       # Other
        ]
        for path in ovmf_paths:
            if path.exists():
                ovmf_path = path
                break
    
    cmd = [
        "qemu-system-x86_64",
        "-m", str(config.memory_mb),
        "-smp", str(config.cpus),
    ]
    
    # CPU configuration
    if config.enable_kvm:
        cmd.extend(["-enable-kvm", "-cpu", config.cpu_model])
    else:
        cmd.extend(["-cpu", "qemu64"])
    
    # UEFI firmware
    if config.boot_mode == "uefi":
        if ovmf_path and ovmf_path.exists():
            cmd.extend([
                "-drive", f"if=pflash,format=raw,readonly=on,file={ovmf_path}",
            ])
        else:
            # Fallback to BIOS if OVMF not found
            pass
    
    # Boot image
    if image_path.suffix.lower() == ".iso":
        cmd.extend([
            "-cdrom", str(image_path),
            "-boot", "d",
        ])
    else:
        cmd.extend([
            "-drive", f"file={image_path},format=raw,if=virtio",
        ])
    
    # Extra disk for persistence testing
    if config.extra_disk_gb:
        extra_disk = image_path.parent / "doomsday-data.qcow2"
        cmd.extend([
            "-drive", f"file={extra_disk},format=qcow2,if=virtio",
        ])
    
    # Display configuration
    if config.headless or config.display == "none":
        cmd.extend(["-display", "none"])
    elif config.display == "vnc":
        port = config.vnc_port - 5900
        cmd.extend(["-vnc", f":{port}"])
    else:
        cmd.extend(["-display", config.display])
    
    # Network configuration
    if config.enable_network:
        if config.forward_ports:
            hostfwds = ",".join(
                f"hostfwd=tcp::{host}-:{guest}"
                for host, guest in config.forward_ports
            )
            cmd.extend([
                "-device", "virtio-net-pci,netdev=net0",
                "-netdev", f"user,id=net0,{hostfwds}",
            ])
        else:
            cmd.extend([
                "-device", "virtio-net-pci,netdev=net0",
                "-netdev", "user,id=net0",
            ])
    else:
        cmd.extend(["-nic", "none"])
    
    # Add serial console for debugging
    cmd.extend([
        "-serial", "mon:stdio",
    ])
    
    # USB support for passthrough
    cmd.extend([
        "-usb",
        "-device", "usb-tablet",  # Better mouse handling
    ])
    
    return cmd


def generate_qemu_test_script(
    image_path: Path,
    config: QemuConfig | None = None,
) -> str:
    """
    Generate a shell script for testing the image in QEMU.
    
    Args:
        image_path: Path to the image
        config: QEMU configuration
        
    Returns:
        Shell script content
    """
    if config is None:
        config = QemuConfig()
    
    # Set up default port forwarding for Doomsday services
    if config.forward_ports is None:
        config.forward_ports = [
            (8000, 8000),   # Agent runtime API
            (8080, 8080),   # Kiwix server / Web UI
            (11434, 11434), # Ollama
        ]
    
    # Determine if image is compressed and needs decompression
    image_name = image_path.name
    is_compressed = image_name.endswith('.zst') or image_name.endswith('.xz') or image_name.endswith('.gz')
    is_iso = image_name.endswith('.iso')
    
    # Generate command for the decompressed/final image
    final_image_path = image_path
    if is_compressed:
        # For the command, we'll use the decompressed path
        if image_name.endswith('.raw.zst'):
            final_image_path = image_path.with_suffix('')  # Remove .zst
        elif image_name.endswith('.raw.xz'):
            final_image_path = image_path.with_suffix('')
        elif image_name.endswith('.raw.gz'):
            final_image_path = image_path.with_suffix('')
    
    cmd = generate_qemu_command(final_image_path, config)
    cmd_str = " \\\n    ".join(cmd)
    
    # Build decompression logic for the script
    decompress_block = ""
    if is_compressed:
        decompress_block = f'''
# Decompress image if needed
COMPRESSED_IMAGE="{image_path.name}"
DECOMPRESSED_IMAGE="{final_image_path.name}"

if [ -f "$COMPRESSED_IMAGE" ] && [ ! -f "$DECOMPRESSED_IMAGE" ]; then
    echo "Decompressing image..."
    if command -v zstd &> /dev/null; then
        zstd -d "$COMPRESSED_IMAGE" -o "$DECOMPRESSED_IMAGE"
    elif command -v unzstd &> /dev/null; then
        unzstd "$COMPRESSED_IMAGE" -o "$DECOMPRESSED_IMAGE"
    else
        echo "Error: zstd not found. Install with: sudo dnf install zstd"
        exit 1
    fi
    echo "Decompression complete."
fi

IMAGE_PATH="$DECOMPRESSED_IMAGE"
'''
    else:
        decompress_block = f'IMAGE_PATH="{image_path.name}"'
    
    persistence_var = "${IMAGE_PATH%.raw}" if not is_iso else "${IMAGE_PATH%.iso}"
    
    return f"""\
#!/bin/bash
# Doomsday OS QEMU Test Script
# Generated by doomsday build
#
# Usage:
#   ./test-qemu.sh           # Start VM with GUI
#   ./test-qemu.sh --headless  # Start VM headless
#
# Services will be available at:
#   - Agent API:    http://localhost:8000
#   - Web UI:       http://localhost:8080  
#   - Kiwix:        http://localhost:8080
#   - Ollama:       http://localhost:11434

set -e

cd "$(dirname "$0")"

{decompress_block}

# Check if image exists
if [ ! -f "$IMAGE_PATH" ]; then
    echo "Error: Image not found: $IMAGE_PATH"
    exit 1
fi

# Check for KVM support
KVM_OPTS=""
if [ -r /dev/kvm ]; then
    KVM_OPTS="-enable-kvm"
    echo "KVM acceleration enabled"
else
    echo "Warning: KVM not available, using software emulation (slow)"
fi

# Check for headless mode
DISPLAY_OPTS="-display gtk"
if [ "$1" = "--headless" ]; then
    DISPLAY_OPTS="-display none"
    echo "Running in headless mode"
fi

# Create persistence disk if it doesn't exist
PERSISTENCE_DISK="{persistence_var}-data.qcow2"
if [ ! -f "$PERSISTENCE_DISK" ]; then
    echo "Creating persistence disk: $PERSISTENCE_DISK"
    qemu-img create -f qcow2 "$PERSISTENCE_DISK" 10G
fi

echo "Starting Doomsday OS in QEMU..."
echo "Press Ctrl+C to stop"
echo ""

{cmd_str}

echo "VM stopped."
"""


def generate_create_persistence_disk_script() -> str:
    """
    Generate a script to create a persistence disk for testing.
    """
    return """\
#!/bin/bash
# Create a persistence disk for Doomsday OS testing
#
# Usage: ./create-persistence-disk.sh [size_gb] [output_file]

set -e

SIZE_GB="${1:-10}"
OUTPUT_FILE="${2:-doomsday-data.qcow2}"

echo "Creating ${SIZE_GB}GB persistence disk: $OUTPUT_FILE"

# Create qcow2 disk
qemu-img create -f qcow2 "$OUTPUT_FILE" "${SIZE_GB}G"

echo "Persistence disk created."
echo ""
echo "To format for use with Doomsday OS, boot the image with this disk attached"
echo "and run: doomsday-setup-persistence /dev/vdb"
"""


def generate_setup_persistence_script() -> str:
    """
    Generate a script to format a disk for Doomsday persistence.
    
    This script runs inside the VM to set up a persistence partition.
    """
    return """\
#!/bin/bash
# Set up a disk for Doomsday OS persistence
# Run this inside the VM to format an additional disk
#
# Usage: doomsday-setup-persistence /dev/vdb

set -e

DEVICE="${1:-/dev/vdb}"

if [ ! -b "$DEVICE" ]; then
    echo "Error: Device not found: $DEVICE"
    echo "Available devices:"
    lsblk
    exit 1
fi

echo "WARNING: This will erase all data on $DEVICE"
read -p "Are you sure? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "Aborted."
    exit 1
fi

echo "Creating partition table..."
parted -s "$DEVICE" mklabel gpt

echo "Creating data partition..."
parted -s "$DEVICE" mkpart primary ext4 1MiB 100%

# Wait for partition to appear
sleep 1
PARTITION="${DEVICE}1"
if [ ! -b "$PARTITION" ]; then
    PARTITION="${DEVICE}p1"
fi

echo "Formatting partition..."
mkfs.ext4 -L DOOMSDAY_DATA "$PARTITION"

echo "Creating directory structure..."
MOUNT_POINT="/mnt/doomsday-data"
mkdir -p "$MOUNT_POINT"
mount "$PARTITION" "$MOUNT_POINT"

# Create required directories
mkdir -p "$MOUNT_POINT/zim"
mkdir -p "$MOUNT_POINT/models"  
mkdir -p "$MOUNT_POINT/conversations"
mkdir -p "$MOUNT_POINT/agents"
mkdir -p "$MOUNT_POINT/.overlay/upper"
mkdir -p "$MOUNT_POINT/.overlay/work"

# Set permissions
chown -R root:root "$MOUNT_POINT"
chmod 755 "$MOUNT_POINT"

umount "$MOUNT_POINT"
rmdir "$MOUNT_POINT"

echo ""
echo "Persistence disk ready!"
echo "Label: DOOMSDAY_DATA"
echo ""
echo "Reboot to activate persistence."
"""


def get_all_qemu_files(image_path: Path) -> dict[str, str]:
    """
    Get all QEMU-related helper files.
    
    Args:
        image_path: Path to the image file
        
    Returns:
        Dictionary mapping file paths to content
    """
    return {
        # Test script (placed next to the image)
        "test-qemu.sh": generate_qemu_test_script(image_path),
        
        # Persistence setup scripts (included in the image)
        "usr/local/bin/doomsday-setup-persistence": generate_setup_persistence_script(),
    }
