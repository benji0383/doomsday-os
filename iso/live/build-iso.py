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


def create_raw_image(image_tag: str, output_dir: Path):
    """
    Create a RAW disk image from the container.

    This builds a bootable RAW disk image that can be used directly.
    """
    print(f"Building RAW disk image from: {image_tag}")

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

    # Build RAW disk image
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir = output_dir.resolve()

    # Root's podman storage location
    storage_path = "/var/lib/containers/storage"

    print("\n=== Building RAW disk image ===")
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

    # Find the raw disk file
    raw_files = list(output_dir.glob("image/*.raw"))
    if not raw_files:
        raw_files = list(output_dir.glob("raw/*.raw"))
    if not raw_files:
        raw_files = list(output_dir.rglob("*.raw"))
    if not raw_files:
        raise FileNotFoundError(f"No RAW disk file found in {output_dir}/")

    raw_disk = raw_files[0]
    print(f"\n✓ RAW disk image created successfully!")
    print(f"  Location: {raw_disk}")


def create_raw_image_with_root(image_tag: str, output_dir: Path):
    """Create RAW disk image using root podman."""
    print(f"Building RAW disk image from: {image_tag} (using root podman)")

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

    # Build RAW disk image
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir = output_dir.resolve()

    # Root's podman storage location
    storage_path = "/var/lib/containers/storage"

    print("\n=== Building RAW disk image ===")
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

    # Find the raw disk file
    raw_files = list(output_dir.glob("image/*.raw"))
    if not raw_files:
        raw_files = list(output_dir.glob("raw/*.raw"))
    if not raw_files:
        raw_files = list(output_dir.rglob("*.raw"))
    if not raw_files:
        raise FileNotFoundError(f"No RAW disk file found in {output_dir}/")

    raw_disk = raw_files[0]
    print(f"\n✓ RAW disk image created successfully!")
    print(f"  Location: {raw_disk}")


def main():
    parser = argparse.ArgumentParser(description="Build a RAW disk image for Doomsday OS")
    parser.add_argument(
        "--dist",
        type=Path,
        required=True,
        help="Path to folder containing doomsday binary and data pack",
    )
    parser.add_argument(
        "--type",
        choices=["tui"],
        default="tui",
        help="Type of image to build: tui (TTY only) (default: tui)",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("./output"),
        help="Output directory for the RAW image (default: ./output)",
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
    boot_script_dir = script_dir.parent.parent / "boot-script"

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

        # Build RAW image (requires rootful podman)
        if is_rootless_podman():
            print("\nDetected rootless podman. Building everything as root...")
            build_container_image_as_root(build_dir, args.tag)
            create_raw_image_with_root(args.tag, args.output)
        else:
            # Build container image as current user (already rootful)
            build_container_image(build_dir, args.tag)
            create_raw_image(args.tag, args.output)

        # Change ownership of output directory to current user
        import pwd

        current_uid = os.getuid()
        current_gid = os.getgid()
        user_info = pwd.getpwuid(current_uid)

        print(f"\nChanging ownership of {args.output} to {user_info.pw_name}...")
        chown_cmd = ["sudo", "chown", "-R", f"{current_uid}:{current_gid}", str(args.output)]
        result = subprocess.run(chown_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"Warning: Failed to change ownership: {result.stderr}")
        else:
            print(f"✓ Ownership changed to {user_info.pw_name}")

        print("\n" + "=" * 60)
        print("RAW disk image build completed!")
        print(f"Output directory: {args.output}")
        print("=" * 60)

    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
