# Doomsday OS - ISO Builder

This directory contains scripts for building a bootable Fedora Live ISO with Doomsday OS pre-installed.

## Overview

The ISO is a standard Fedora Live image with the following customizations:

1. **Auto-login as root** - No login prompt, boots directly to Doomsday
2. **Pre-installed Doomsday** - Fat binary and data pack included
3. **Boot scripts included** - All scripts from `../boot-script/` are available
4. **Auto-start on boot** - Runs `boot.sh` automatically on tty1

## Requirements

### Option 1: Native Build (requires Fedora)

- Fedora system (or compatible)
- Root privileges
- `lorax` package (provides `livemedia-creator`)
- `pykickstart` package (provides `ksflatten`)

Install dependencies:
```bash
sudo dnf install lorax pykickstart
```

### Option 2: Container Build (any Linux with Docker/Podman)

- Docker or Podman
- Rootless container support recommended

## Usage

### Quick Build (Native)

```bash
cd iso
sudo ./build-iso.sh ../dist
```

Where `../dist` is a folder containing:
- `doomsday` - The fat binary
- `doomsday-data.tar.zst` (or `.tar`) - The data archive

### Container Build

```bash
cd iso
./build-iso-container.sh ../dist
```

### Build Options

Both scripts support these options:

```bash
# Specify output directory
./build-iso.sh ../dist --output /tmp/iso-build

# Specify Fedora release (default: 41)
./build-iso.sh ../dist --fedora 40

# Specify architecture (default: x86_64)
./build-iso.sh ../dist --arch x86_64

# For container build, specify engine
./build-iso-container.sh ../dist --engine docker
```

## Output

The ISO is created in the `output/` directory:

```
iso/output/
├── doomsday-os-live.iso    # The bootable ISO
├── livemedia-creator.log   # Build log
└── build.log               # Console output
```

## Testing

### With QEMU

```bash
# Basic test (4GB RAM)
./test-iso.sh

# With custom memory
DOOMSDAY_MEMORY=8192 ./test-iso.sh

# With specific ISO
./test-iso.sh /path/to/doomsday-os-live.iso
```

### Writing to USB

```bash
# Find your USB device (be careful!)
lsblk

# Write ISO to USB (replace sdX with your device)
sudo dd if=iso/output/doomsday-os-live.iso of=/dev/sdX bs=4M status=progress
```

## How It Works

1. **Kickstart File** - Defines the Fedora installation with:
   - Minimal package set
   - Auto-login configuration
   - Doomsday files copied to `/opt/doomsday/`
   - Systemd service for auto-start

2. **livemedia-creator** - Builds the ISO:
   - Downloads Fedora packages
   - Creates squashfs root filesystem
   - Generates bootable ISO with isolinux/GRUB

3. **Boot Process**:
   - System boots to tty1
   - Auto-login as root
   - `doomsday-boot.service` starts
   - `boot.sh` runs with tmux split (TUI top, server bottom)

## File Structure

```
iso/
├── build-iso.sh              # Native build script
├── build-iso-container.sh    # Container build script
├── test-iso.sh               # QEMU test script
├── README.md                 # This file
└── output/                   # Build output (created)
    ├── doomsday-os-live.iso
    └── *.log
```

## Troubleshooting

### Build fails with "No space left on device"

The build requires significant temporary space. Set a custom temp directory:
```bash
export TMPDIR=/mnt/large-disk/tmp
sudo ./build-iso.sh ../dist
```

### Container build fails with permissions

Run with `--privileged` (already in script) or use rootless podman:
```bash
export CONTAINER_ENGINE=podman
./build-iso-container.sh ../dist
```

### ISO boots but Doomsday doesn't start

Check the service status in the VM:
```bash
systemctl status doomsday-boot.service
journalctl -u doomsday-boot.service
```

### Testing requires more RAM

The default 4GB may not be enough for larger models:
```bash
DOOMSDAY_MEMORY=16384 ./test-iso.sh  # 16GB
```

## Notes

- The ISO includes the full data pack, so it can be quite large (several GB)
- First boot extracts the data archive, which may take a few minutes
- The live environment runs entirely in RAM (tmpfs)
- No persistence by default - changes are lost on reboot
