"""
SquashFS and live boot configuration for Doomsday OS.

This module handles:
- SquashFS root filesystem configuration
- OverlayFS for read-write operations on live system
- Dracut configuration for live boot initramfs
- Persistence partition setup
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class LiveBootMode(str, Enum):
    """Boot mode for the live system."""
    
    READONLY = "readonly"      # Pure SquashFS, no persistence
    TMPFS = "tmpfs"           # Changes stored in RAM
    PERSISTENT = "persistent"  # Changes stored on disk partition


@dataclass
class LiveBootConfig:
    """Configuration for live boot behavior."""
    
    mode: LiveBootMode = LiveBootMode.TMPFS
    persistence_label: str = "DOOMSDAY_DATA"
    tmpfs_size: str = "50%"    # Percentage of RAM for tmpfs overlay
    squashfs_compression: str = "zstd"
    squashfs_block_size: int = 262144  # 256KB blocks
    
    def validate(self) -> None:
        """Validate the configuration."""
        if self.mode == LiveBootMode.PERSISTENT and not self.persistence_label:
            raise ValueError("Persistence label required for persistent mode")
        
        valid_compressions = ("zstd", "lz4", "gzip", "xz", "lzo")
        if self.squashfs_compression not in valid_compressions:
            raise ValueError(
                f"Invalid compression: {self.squashfs_compression}. "
                f"Valid options: {', '.join(valid_compressions)}"
            )


def generate_dracut_conf() -> str:
    """
    Generate dracut configuration for live boot.
    
    Dracut is used to create the initramfs that handles:
    - Finding and mounting the SquashFS image
    - Setting up OverlayFS for read-write operations
    - Mounting persistence partition if available
    """
    return """\
# Doomsday OS dracut configuration
# /etc/dracut.conf.d/doomsday.conf

# Include live boot modules
add_dracutmodules+=" dmsquash-live livenet "

# Include overlay filesystem support
filesystems+=" squashfs overlay "

# Include networking for potential network boot
add_drivers+=" virtio_net virtio_blk virtio_pci "

# Include filesystem drivers
add_drivers+=" ext4 vfat "

# Compression for initramfs
compress="zstd"

# Don't include plymouth (we have our own boot TUI)
omit_dracutmodules+=" plymouth "

# Early microcode loading
early_microcode="yes"

# Show boot messages
quiet="no"

# Host-only mode off for portable images
hostonly="no"
hostonly_cmdline="no"
"""


def generate_live_boot_cmdline(config: LiveBootConfig) -> str:
    """
    Generate kernel command line parameters for live boot.
    
    Args:
        config: Live boot configuration
        
    Returns:
        Kernel command line string
    """
    params = [
        "rd.live.image",           # Use live image mode
        "rd.live.squashimg=/LiveOS/squashfs.img",  # SquashFS location
        "enforcing=0",             # SELinux permissive
        "rd.timeout=30",           # Wait for devices
    ]
    
    if config.mode == LiveBootMode.TMPFS:
        params.extend([
            f"rd.live.overlay.overlayfs=1",
            f"rd.live.overlay.size={config.tmpfs_size}",
        ])
    elif config.mode == LiveBootMode.PERSISTENT:
        params.extend([
            "rd.live.overlay.persistent=1",
            f"rd.live.overlay.label={config.persistence_label}",
        ])
    elif config.mode == LiveBootMode.READONLY:
        params.append("rd.live.overlay.readonly=1")
    
    return " ".join(params)


def generate_squashfs_exclude_list() -> str:
    """
    Generate the list of paths to exclude from SquashFS.
    
    These paths contain runtime data and shouldn't be in the read-only image.
    """
    return """\
# Paths excluded from SquashFS rootfs
# These will be on separate partitions or tmpfs

/data
/var/log
/var/cache
/var/tmp
/tmp
/home
/root/.cache
/opt/doomsday/venv/lib/python*/site-packages/__pycache__
*.pyc
*.pyo
.git
.gitignore
"""


def generate_fstab_live() -> str:
    """
    Generate /etc/fstab for live boot system.
    
    The root is handled by dracut, but we need entries for:
    - /data partition (ZIM files, models, conversations)
    - Persistent swap if available
    
    Note: The data partition uses nofail and x-systemd.device-timeout=0 to
    allow boot to continue gracefully when the partition doesn't exist (e.g.,
    booting from USB without a separate data partition). The fsck pass is
    set to 0 to prevent systemd-fsck from creating a hard dependency.
    """
    return """\
# /etc/fstab - Doomsday OS live boot
#
# The root filesystem is handled by dracut live boot
# Other mounts are configured here

# Data partition - contains ZIM files, models, and conversations
# Will be mounted if a partition with this label exists
# nofail: boot continues if device is missing
# x-systemd.device-timeout=0: don't wait for device (0 = use system default with nofail)
# fsck pass 0: no filesystem check (prevents systemd-fsck dependency failure)
LABEL=DOOMSDAY_DATA /data           ext4    defaults,nofail,x-systemd.device-timeout=0   0   0

# EFI System Partition (for UEFI boot)
LABEL=EFI           /boot/efi       vfat    defaults,nofail   0   2

# Tmpfs for runtime data
tmpfs               /tmp            tmpfs   defaults,nosuid,nodev,size=25%    0   0
tmpfs               /var/tmp        tmpfs   defaults,nosuid,nodev,size=10%    0   0
"""


def generate_overlay_mount_service() -> str:
    """
    Generate systemd service for setting up additional overlay mounts.
    
    This handles mounting persistent data directories over the SquashFS root.
    """
    return """\
[Unit]
Description=Mount persistent overlay directories
DefaultDependencies=no
Before=local-fs.target
After=systemd-remount-fs.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/doomsday-mount-overlays
RemainAfterExit=yes

[Install]
WantedBy=local-fs.target
"""


def generate_overlay_mount_script() -> str:
    """
    Generate script for mounting overlay directories.
    """
    return """\
#!/bin/bash
# Mount overlay directories for persistent storage
# This allows /data to be on a separate partition while the root is SquashFS

set -e

DATA_PARTITION="/data"
UPPER_DIR="${DATA_PARTITION}/.overlay/upper"
WORK_DIR="${DATA_PARTITION}/.overlay/work"

# Check if data partition is mounted
if ! mountpoint -q "$DATA_PARTITION"; then
    echo "Data partition not mounted, skipping overlays"
    exit 0
fi

# Create overlay directories if they don't exist
mkdir -p "$UPPER_DIR/etc" "$WORK_DIR/etc"
mkdir -p "$UPPER_DIR/var/lib" "$WORK_DIR/var/lib"

# Mount overlay for /etc (allows persistent configuration changes)
if [ ! -f "/etc/.overlay-mounted" ]; then
    mount -t overlay overlay \
        -o lowerdir=/etc,upperdir=${UPPER_DIR}/etc,workdir=${WORK_DIR}/etc \
        /etc
    touch /etc/.overlay-mounted
fi

# Mount overlay for /var/lib (allows package state persistence)
if [ ! -f "/var/lib/.overlay-mounted" ]; then
    mount -t overlay overlay \
        -o lowerdir=/var/lib,upperdir=${UPPER_DIR}/var/lib,workdir=${WORK_DIR}/var/lib \
        /var/lib
    touch /var/lib/.overlay-mounted
fi

echo "Overlays mounted successfully"
"""


def generate_mkosi_live_conf_extension() -> str:
    """
    Generate mkosi configuration extension for live boot images.
    
    This extends the base mkosi.conf with live-specific settings.
    """
    return """\
# Doomsday OS Live Boot Configuration
# This extends the base mkosi.conf for live boot images

[Content]
# Create a live ISO with SquashFS root
MakeInitrd=yes

# Additional packages for live boot
Packages=
    # Live boot support
    dracut
    dracut-live
    dracut-squash
    squashfs-tools
    
    # Overlay filesystem
    fuse-overlayfs
    
    # USB and storage support
    udisks2
    lvm2
    
    # Hardware detection
    hwdata
    pciutils
    usbutils
"""


def get_squashfs_packages() -> list[str]:
    """
    Get the list of packages needed for SquashFS/live boot support.
    
    Returns:
        List of package names
    """
    return [
        # Live boot
        "dracut",
        "dracut-live",
        "dracut-squash",
        "squashfs-tools",
        
        # Overlay filesystem
        "fuse-overlayfs",
        
        # Storage support
        "udisks2",
        "lvm2",
        "parted",
        
        # Hardware detection
        "hwdata",
        "pciutils",
        "usbutils",
    ]


def get_all_squashfs_files(config: LiveBootConfig | None = None) -> dict[str, str]:
    """
    Get all files needed for SquashFS/live boot configuration.
    
    Args:
        config: Live boot configuration (uses defaults if not provided)
        
    Returns:
        Dictionary mapping file paths to content
    """
    if config is None:
        config = LiveBootConfig()
    
    config.validate()
    
    return {
        # Dracut configuration
        "etc/dracut.conf.d/doomsday.conf": generate_dracut_conf(),
        
        # Fstab for live system
        "etc/fstab": generate_fstab_live(),
        
        # SquashFS exclude list (used during build)
        "etc/doomsday/squashfs-exclude.txt": generate_squashfs_exclude_list(),
        
        # Overlay mount script
        "usr/local/bin/doomsday-mount-overlays": generate_overlay_mount_script(),
    }


def generate_mksquashfs_command(
    source_dir: Path,
    output_file: Path,
    config: LiveBootConfig | None = None,
    exclude_file: Path | None = None,
) -> list[str]:
    """
    Generate the mksquashfs command for creating the root filesystem.
    
    Args:
        source_dir: Directory containing the root filesystem
        output_file: Output SquashFS file path
        config: Live boot configuration
        exclude_file: File containing paths to exclude
        
    Returns:
        Command as list of strings
    """
    if config is None:
        config = LiveBootConfig()
    
    cmd = [
        "mksquashfs",
        str(source_dir),
        str(output_file),
        "-comp", config.squashfs_compression,
        "-b", str(config.squashfs_block_size),
        "-no-recovery",    # Don't create recovery files
        "-no-xattrs",      # Don't store extended attributes
        "-wildcards",      # Enable wildcard pattern matching
    ]
    
    if exclude_file and exclude_file.exists():
        cmd.extend(["-ef", str(exclude_file)])
    
    return cmd
