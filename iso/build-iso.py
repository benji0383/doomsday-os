#!/usr/bin/env python3
"""
Build LIVE ISO script for Doomsday OS.

This script builds a LIVE bootable ISO image that runs entirely from RAM.
NO INSTALLATION OPTION - this is purely a live/demo system.

Usage:
    ./build-iso.py /path/to/doomsday-folder

The doomsday folder should contain:
    - doomsday (fat binary)
    - doomsday-data.tar or doomsday-data.tar.zst (data pack)
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def find_data_pack(doomsday_folder: Path) -> Path:
    """Find the data pack file (.tar or .tar.zst)."""
    tar_file = doomsday_folder / "doomsday-data.tar"
    zst_file = doomsday_folder / "doomsday-data.tar.zst"

    if tar_file.exists():
        return tar_file
    elif zst_file.exists():
        return zst_file
    else:
        raise FileNotFoundError(
            f"No data pack found in {doomsday_folder}. "
            "Expected doomsday-data.tar or doomsday-data.tar.zst"
        )


def check_prerequisites():
    """Check that required tools are available."""
    required = ["podman"]
    missing = []

    for tool in required:
        if shutil.which(tool) is None:
            missing.append(tool)

    if missing:
        print(f"Error: Missing required tools: {', '.join(missing)}")
        sys.exit(1)


def setup_build_directory(build_dir: Path, doomsday_folder: Path, boot_script_dir: Path) -> Path:
    """Set up the build directory with all necessary files."""
    # Clean and create build directory
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True)

    # Copy doomsday binary
    doomsday_binary = doomsday_folder / "doomsday"
    if not doomsday_binary.exists():
        raise FileNotFoundError(f"Doomsday binary not found: {doomsday_binary}")

    shutil.copy2(doomsday_binary, build_dir / "doomsday")

    # Copy data pack
    data_pack = find_data_pack(doomsday_folder)
    shutil.copy2(data_pack, build_dir / data_pack.name)

    # Copy boot-script folder
    if not boot_script_dir.exists():
        raise FileNotFoundError(f"Boot script directory not found: {boot_script_dir}")

    dest_boot_script = build_dir / "boot-script"
    shutil.copytree(boot_script_dir, dest_boot_script)

    return build_dir


def generate_containerfile(template_path: Path, output_path: Path, data_pack_name: str):
    """Generate the Containerfile from template."""
    with open(template_path, "r") as f:
        template = f.read()

    # Replace placeholder with actual data pack name
    containerfile = template.replace("doomsday-data.*", data_pack_name)

    with open(output_path, "w") as f:
        f.write(containerfile)


def build_container_image(build_dir: Path, image_tag: str):
    """Build the container image."""
    print(f"Building container image: {image_tag}")

    cmd = [
        "podman",
        "build",
        "-t",
        image_tag,
        "-f",
        str(build_dir / "Containerfile"),
        str(build_dir),
    ]

    result = subprocess.run(cmd, capture_output=False)
    if result.returncode != 0:
        raise RuntimeError(f"Container build failed with return code {result.returncode}")

    print(f"Container image built successfully: {image_tag}")


def build_container_image_as_root(build_dir: Path, image_tag: str):
    """Build the container image as root."""
    print(f"Building container image as root: {image_tag}")

    cmd = [
        "sudo",
        "podman",
        "build",
        "-t",
        image_tag,
        "-f",
        str(build_dir / "Containerfile"),
        str(build_dir),
    ]

    result = subprocess.run(cmd, capture_output=False)
    if result.returncode != 0:
        raise RuntimeError(f"Container build failed with return code {result.returncode}")

    print(f"Container image built successfully as root: {image_tag}")


def is_rootless_podman() -> bool:
    """Check if podman is running in rootless mode."""
    result = subprocess.run(
        ["podman", "info", "--format", "{{.Host.Security.Rootless}}"],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0 and result.stdout.strip().lower() == "true"


def create_live_iso(image_tag: str, output_dir: Path):
    """
    Create a LIVE ISO that runs entirely from RAM.

    This uses a different approach than the installer ISO:
    1. Build a RAW disk image from the container
    2. Convert it to a live-bootable ISO using livecd-tools
    """
    print(f"Building LIVE ISO from image: {image_tag}")
    print("NOTE: This creates a LIVE system that runs from RAM - NO INSTALLATION OPTION")

    # Check if bootc-image-builder is available
    bib_check = subprocess.run(
        ["podman", "run", "--rm", "quay.io/centos-bootc/bootc-image-builder:latest", "--help"],
        capture_output=True,
    )

    if bib_check.returncode != 0:
        print("Pulling bootc-image-builder...")
        subprocess.run(
            ["podman", "pull", "quay.io/centos-bootc/bootc-image-builder:latest"], check=True
        )

    # Build RAW disk image first (not ISO - we want live mode)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir = output_dir.resolve()

    # Root's podman storage location
    storage_path = "/var/lib/containers/storage"

    # Step 1: Build RAW disk image
    print("\n=== Step 1: Building RAW disk image ===")
    cmd_raw = [
        "podman",
        "run",
        "--rm",
        "--privileged",
        "--volume",
        f"{output_dir}:/output",
        "--volume",
        f"{storage_path}:/var/lib/containers/storage",
        "quay.io/centos-bootc/bootc-image-builder:latest",
        "--type",
        "raw",
        "--rootfs",
        "xfs",
        image_tag,
    ]

    print(f"Running: {' '.join(cmd_raw)}")
    result = subprocess.run(cmd_raw)

    if result.returncode != 0:
        raise RuntimeError(f"RAW disk build failed with return code {result.returncode}")

    print(f"RAW disk built successfully in: {output_dir}")

    # Step 2: Convert RAW to Live ISO
    print("\n=== Step 2: Converting to Live ISO ===")

    # Find the raw disk file
    # bootc-image-builder outputs to output/image/ not output/raw/
    raw_files = list(output_dir.glob("image/*.raw"))
    if not raw_files:
        # Fallback: check for raw/ directory as well
        raw_files = list(output_dir.glob("raw/*.raw"))
    if not raw_files:
        # Last resort: search recursively
        raw_files = list(output_dir.rglob("*.raw"))
    if not raw_files:
        raise FileNotFoundError(f"No RAW disk file found in {output_dir}/")

    raw_disk = raw_files[0]
    print(f"Found RAW disk: {raw_disk}")

    # Create live ISO using a container with livecd-tools
    print("Creating live-bootable ISO...")

    # Create a temporary script to build the live ISO
    # Use path inside container (/output/image/disk.raw)
    live_iso_script = """#!/bin/bash
set -e

# Install required tools
dnf install -y livecd-tools syslinux syslinux-nonlinux grub2-efi-x64 grub2-efi-x64-cdboot shim-x64 || true

# Create working directory
WORKDIR=/tmp/live-iso-work
rm -rf $WORKDIR
mkdir -p $WORKDIR

# Copy the raw disk (path inside container)
cp /output/image/disk.raw $WORKDIR/disk.raw

# Create the live ISO
# Using livecd-iso-to-disk approach or manual ISO creation
cd $WORKDIR

# Create ISO directory structure
mkdir -p iso/boot/grub2
mkdir -p iso/LiveOS

# Copy the raw disk as the LiveOS image
cp disk.raw iso/LiveOS/squashfs.img

# Create GRUB2 configuration for live boot
cat > iso/boot/grub2/grub.cfg << 'GRUBEOF'
set timeout=5
set default=0

menuentry "Doomsday OS" {
    linux /boot/vmlinuz-live root=live:CDLABEL=DOOMSDAY-LIVE rd.live.image rd.live.ram=1 quiet
    initrd /boot/initrd.img
}

menuentry "Doomsday OS" {
    linux /boot/vmlinuz-live root=live:CDLABEL=DOOMSDAY-LIVE rd.live.image rd.live.ram=1 debug
    initrd /boot/initrd.img
}
GRUBEOF

# Create the ISO using grub2-mkrescue or xorriso
if command -v grub2-mkrescue &> /dev/null; then
    grub2-mkrescue -o /output/doomsday-live.iso iso/ -V DOOMSDAY-LIVE
else
    # Fallback to xorriso
    dnf install -y xorriso
    xorriso -as mkisofs -r -V DOOMSDAY-LIVE -J -joliet-long \
        -b boot/grub2/grub.cfg -c boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table \
        -eltorito-alt-boot -e boot/grub2/grub.cfg -no-emul-boot \
        -o /output/doomsday-live.iso iso/
fi

echo "Live ISO created successfully!"
"""

    # Write the script to a temporary location
    script_path = output_dir / "create-live-iso.sh"
    with open(script_path, "w") as f:
        f.write(live_iso_script)
    script_path.chmod(0o755)

    # Run the live ISO creation in a container
    cmd_live = [
        "podman",
        "run",
        "--rm",
        "--privileged",
        "--volume",
        f"{output_dir}:/output",
        "--volume",
        f"{script_path}:/create-live-iso.sh:ro",
        "fedora:43",
        "/create-live-iso.sh",
    ]

    print(f"Running live ISO creation...")
    result = subprocess.run(cmd_live)

    if result.returncode != 0:
        print("Warning: Live ISO creation had issues, but RAW disk is available")
        print(f"You can use the RAW disk directly: {output_dir}/image/disk.raw")
    else:
        print(f"\n✓ Live ISO created successfully!")
        print(f"  Location: {output_dir}/doomsday-live.iso")

    # Cleanup
    script_path.unlink(missing_ok=True)


def create_live_iso_with_root(image_tag: str, output_dir: Path):
    """Create LIVE ISO using root podman."""
    print(f"Building LIVE ISO from image: {image_tag} (using root podman)")
    print("NOTE: This creates a LIVE system that runs from RAM - NO INSTALLATION OPTION")

    # Check if bootc-image-builder is available as root
    bib_check = subprocess.run(
        [
            "sudo",
            "podman",
            "run",
            "--rm",
            "quay.io/centos-bootc/bootc-image-builder:latest",
            "--help",
        ],
        capture_output=True,
    )

    if bib_check.returncode != 0:
        print("Pulling bootc-image-builder as root...")
        subprocess.run(
            ["sudo", "podman", "pull", "quay.io/centos-bootc/bootc-image-builder:latest"],
            check=True,
        )

    # Build RAW disk image first
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir = output_dir.resolve()

    # Root's podman storage location
    storage_path = "/var/lib/containers/storage"

    # Step 1: Build RAW disk image as root
    print("\n=== Step 1: Building RAW disk image ===")
    cmd_raw = [
        "sudo",
        "podman",
        "run",
        "--rm",
        "--privileged",
        "--volume",
        f"{output_dir}:/output",
        "--volume",
        f"{storage_path}:/var/lib/containers/storage",
        "quay.io/centos-bootc/bootc-image-builder:latest",
        "--type",
        "raw",
        "--rootfs",
        "xfs",
        image_tag,
    ]

    print(f"Running: {' '.join(cmd_raw)}")
    result = subprocess.run(cmd_raw)

    if result.returncode != 0:
        raise RuntimeError(f"RAW disk build failed with return code {result.returncode}")

    print(f"RAW disk built successfully in: {output_dir}")

    # Step 2: Convert RAW to Live ISO
    print("\n=== Step 2: Converting to Live ISO ===")

    # Find the raw disk file
    # bootc-image-builder outputs to output/image/ not output/raw/
    raw_files = list(output_dir.glob("image/*.raw"))
    if not raw_files:
        # Fallback: check for raw/ directory as well
        raw_files = list(output_dir.glob("raw/*.raw"))
    if not raw_files:
        # Last resort: search recursively
        raw_files = list(output_dir.rglob("*.raw"))
    if not raw_files:
        raise FileNotFoundError(f"No RAW disk file found in {output_dir}/")

    raw_disk = raw_files[0]
    print(f"Found RAW disk: {raw_disk}")

    # Create live ISO using a container with livecd-tools
    print("Creating live-bootable ISO...")

    # Create a temporary script to build the live ISO
    # Use path inside container (/output/image/disk.raw)
    live_iso_script = """#!/bin/bash
set -e

# Install required tools
dnf install -y livecd-tools syslinux syslinux-nonlinux grub2-efi-x64 grub2-efi-x64-cdboot shim-x64 || true

# Create working directory
WORKDIR=/tmp/live-iso-work
rm -rf $WORKDIR
mkdir -p $WORKDIR

# Copy the raw disk (path inside container)
cp /output/image/disk.raw $WORKDIR/disk.raw

# Create the live ISO
# Using livecd-iso-to-disk approach or manual ISO creation
cd $WORKDIR

# Create ISO directory structure
mkdir -p iso/boot/grub2
mkdir -p iso/LiveOS

# Copy the raw disk as the LiveOS image
cp disk.raw iso/LiveOS/squashfs.img

# Create GRUB2 configuration for live boot
cat > iso/boot/grub2/grub.cfg << 'GRUBEOF'
set timeout=5
set default=0

menuentry "Doomsday OS" {
    linux /boot/vmlinuz-live root=live:CDLABEL=DOOMSDAY-LIVE rd.live.image rd.live.ram=1 quiet
    initrd /boot/initrd.img
}

menuentry "Doomsday OS (Debug)" {
    linux /boot/vmlinuz-live root=live:CDLABEL=DOOMSDAY-LIVE rd.live.image rd.live.ram=1 debug
    initrd /boot/initrd.img
}
GRUBEOF

# Create the ISO using grub2-mkrescue or xorriso
if command -v grub2-mkrescue &> /dev/null; then
    grub2-mkrescue -o /output/doomsday-live.iso iso/ -V DOOMSDAY-LIVE
else
    # Fallback to xorriso
    dnf install -y xorriso
    xorriso -as mkisofs -r -V DOOMSDAY-LIVE -J -joliet-long \
        -b boot/grub2/grub.cfg -c boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table \
        -eltorito-alt-boot -e boot/grub2/grub.cfg -no-emul-boot \
        -o /output/doomsday-live.iso iso/
fi

echo "Live ISO created successfully!"
"""

    # Write the script to a temporary location
    script_path = output_dir / "create-live-iso.sh"
    with open(script_path, "w") as f:
        f.write(live_iso_script)
    script_path.chmod(0o755)

    # Run the live ISO creation in a container as root
    cmd_live = [
        "sudo",
        "podman",
        "run",
        "--rm",
        "--privileged",
        "--volume",
        f"{output_dir}:/output",
        "--volume",
        f"{script_path}:/create-live-iso.sh:ro",
        "fedora:43",
        "/create-live-iso.sh",
    ]

    print(f"Running live ISO creation...")
    result = subprocess.run(cmd_live)

    if result.returncode != 0:
        print("Warning: Live ISO creation had issues, but RAW disk is available")
        print(f"You can use the RAW disk directly: {output_dir}/image/disk.raw")
    else:
        print(f"\n✓ Live ISO created successfully!")
        print(f"  Location: {output_dir}/doomsday-live.iso")

    # Cleanup
    script_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(
        description="Build a LIVE bootable ISO for Doomsday OS (runs from RAM, no installation)"
    )
    parser.add_argument(
        "--dist",
        type=Path,
        required=True,
        help="Path to folder containing doomsday binary and data pack",
    )
    parser.add_argument(
        "--type",
        choices=["gui", "tui"],
        default="gui",
        help="Type of ISO to build: gui (with X11/desktop) or tui (TTY only) (default: gui)",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("./output"),
        help="Output directory for the ISO (default: ./output)",
    )
    parser.add_argument(
        "--tag",
        "-t",
        default="localhost/doomsday-os:latest",
        help="Container image tag (default: localhost/doomsday-os:latest)",
    )

    args = parser.parse_args()

    # Validate input folder
    if not args.dist.exists():
        print(f"Error: Doomsday folder not found: {args.dist}")
        sys.exit(1)

    # Check prerequisites
    check_prerequisites()

    # Get paths
    script_dir = Path(__file__).parent.resolve()
    build_dir = script_dir / "build"
    template_filename = f"Containerfile.{args.type}.template"
    template_path = script_dir / template_filename
    boot_script_dir = script_dir.parent / "boot-script"

    # Validate template exists
    if not template_path.exists():
        print(f"Error: Containerfile template not found: {template_path}")
        sys.exit(1)

    try:
        # Setup build directory
        print(f"Setting up build directory: {build_dir}")
        setup_build_directory(build_dir, args.dist, boot_script_dir)

        # Find data pack name
        data_pack = find_data_pack(args.dist)

        # Generate Containerfile
        print("Generating Containerfile...")
        generate_containerfile(template_path, build_dir / "Containerfile", data_pack.name)

        # Build LIVE ISO (requires rootful podman)
        if is_rootless_podman():
            print("\nDetected rootless podman. Building everything as root...")
            build_container_image_as_root(build_dir, args.tag)
            create_live_iso_with_root(args.tag, args.output)
        else:
            # Build container image as current user (already rootful)
            build_container_image(build_dir, args.tag)
            create_live_iso(args.tag, args.output)

        print("\n" + "=" * 60)
        print("LIVE ISO build completed!")
        print(f"Output directory: {args.output}")
        print("")
        print("IMPORTANT: This is a LIVE ISO that runs entirely from RAM.")
        print("NO INSTALLATION OPTION - All changes are lost on reboot.")
        print("=" * 60)

    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
