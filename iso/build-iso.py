#!/usr/bin/env python3
"""
Build ISO script for Doomsday OS.

This script builds a bootable ISO image using bootc-image-builder.
It takes a folder containing the doomsday binary and data pack,
creates a Containerfile, builds it, and generates the ISO.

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


def is_rootless_podman() -> bool:
    """Check if podman is running in rootless mode."""
    result = subprocess.run(
        ["podman", "info", "--format", "{{.Host.Security.Rootless}}"],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0 and result.stdout.strip().lower() == "true"


def build_iso_with_sudo(image_tag: str, output_dir: Path, build_dir: Path):
    """Build the ISO using sudo and a temporary copy of the image."""
    print(f"Building ISO from image: {image_tag} (with sudo)")

    # Save the image to a tar file that root can access
    image_tar = build_dir / "image.tar"
    print(f"Exporting image to {image_tar}...")
    subprocess.run(
        ["podman", "save", "-o", str(image_tar), image_tag],
        check=True,
    )

    # Load the image as root
    print("Loading image as root...")
    subprocess.run(
        ["sudo", "podman", "load", "-i", str(image_tar)],
        check=True,
    )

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

    # Build ISO as root
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir = output_dir.resolve()

    # Get podman storage location
    storage_result = subprocess.run(
        ["podman", "info", "--format", "{{.Store.GraphRoot}}"],
        capture_output=True,
        text=True,
    )
    storage_path = (
        storage_result.stdout.strip()
        if storage_result.returncode == 0
        else "/var/lib/containers/storage"
    )

    cmd = [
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
        "iso",
        "--rootfs",
        "xfs",
        image_tag,
    ]

    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd)

    if result.returncode != 0:
        raise RuntimeError(f"ISO build failed with return code {result.returncode}")

    print(f"ISO built successfully in: {output_dir}")


def build_iso(image_tag: str, output_dir: Path):
    """Build the ISO using bootc-image-builder."""
    print(f"Building ISO from image: {image_tag}")

    # Check if running rootless
    if is_rootless_podman():
        print("\n" + "=" * 60)
        print("WARNING: Running in rootless podman mode!")
        print("=" * 60)
        print("\nbootc-image-builder requires rootful (not rootless) podman.")
        print("\nTo build the ISO, you have two options:")
        print("\n1. Run with sudo:")
        print(f"   sudo ./build-iso.py <doomsday-folder>")
        print("\n2. Switch to rootful podman:")
        print("   podman system migrate")
        print("   # Or restart podman machine with root:")
        print("   podman machine stop")
        print("   podman machine start")
        print("\nNote: The container build can run rootless, but ISO generation")
        print("      requires root privileges for loop device access.")
        print("=" * 60 + "\n")
        raise RuntimeError("Rootless podman detected. ISO build requires rootful podman.")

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

    # Build ISO
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir = output_dir.resolve()

    # Get podman storage location
    storage_result = subprocess.run(
        ["podman", "info", "--format", "{{.Store.GraphRoot}}"],
        capture_output=True,
        text=True,
    )
    storage_path = (
        storage_result.stdout.strip()
        if storage_result.returncode == 0
        else "/var/lib/containers/storage"
    )

    cmd = [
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
        "iso",
        "--rootfs",
        "xfs",
        image_tag,
    ]

    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd)

    if result.returncode != 0:
        raise RuntimeError(f"ISO build failed with return code {result.returncode}")

    print(f"ISO built successfully in: {output_dir}")


def main():
    parser = argparse.ArgumentParser(description="Build a bootable ISO for Doomsday OS")
    parser.add_argument(
        "doomsday_folder", type=Path, help="Path to folder containing doomsday binary and data pack"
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
    if not args.doomsday_folder.exists():
        print(f"Error: Doomsday folder not found: {args.doomsday_folder}")
        sys.exit(1)

    # Check prerequisites
    check_prerequisites()

    # Get paths
    script_dir = Path(__file__).parent.resolve()
    build_dir = script_dir / "build"
    template_path = script_dir / "Containerfile.template"
    boot_script_dir = script_dir.parent / "boot-script"

    # Validate template exists
    if not template_path.exists():
        print(f"Error: Containerfile template not found: {template_path}")
        sys.exit(1)

    try:
        # Setup build directory
        print(f"Setting up build directory: {build_dir}")
        setup_build_directory(build_dir, args.doomsday_folder, boot_script_dir)

        # Find data pack name
        data_pack = find_data_pack(args.doomsday_folder)

        # Generate Containerfile
        print("Generating Containerfile...")
        generate_containerfile(template_path, build_dir / "Containerfile", data_pack.name)

        # Build container image
        build_container_image(build_dir, args.tag)

        # Build ISO (requires rootful podman)
        if is_rootless_podman():
            print("\nDetected rootless podman. Will use sudo for ISO generation...")
            build_iso_with_sudo(args.tag, args.output, build_dir)
        else:
            build_iso(args.tag, args.output)

        print("\n" + "=" * 60)
        print("ISO build completed successfully!")
        print(f"Output directory: {args.output}")
        print("=" * 60)

    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
