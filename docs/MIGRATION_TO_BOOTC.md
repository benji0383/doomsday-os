# Migration Guide: From mkosi to bootc

## Overview

Doomsday OS has migrated from **mkosi** to **bootc-image-builder** for building bootable images. This provides:

- ✅ Better UEFI/Secure Boot support
- ✅ Container-based workflow (easier to understand and debug)
- ✅ Modern tooling (actively maintained by Red Hat)
- ✅ Multiple output formats (ISO, QCOW2, VMDK, AMI, etc.)
- ✅ No more mkosi complexity and broken builds

## What Changed

### Old Way (mkosi)
```bash
# Complex mkosi configuration files
# Fragile builds that often broke
# Hard to debug

doomsday build-iso --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst
```

### New Way (bootc)
```bash
# Simple Containerfile
# Container-based, easy to debug
# Reliable builds

doomsday build-bootc --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst
```

## Migration Steps

### 1. Update Your Build Commands

Replace `build-iso` with `build-bootc`:

```bash
# Old (mkosi)
doomsday build-iso --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst

# New (bootc)
doomsday build-bootc --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst
```

### 2. New Output Location

The output file is now an ISO by default (not a raw disk image):

```bash
# Old output: ./dist/doomsday.raw
# New output: ./dist/doomsday.iso
```

### 3. Additional Options

The new `build-bootc` command supports more output types:

```bash
# Build ISO (default)
doomsday build-bootc --type iso --output ./dist/doomsday.iso

# Build QCOW2 for VMs
doomsday build-bootc --type qcow2 --output ./dist/doomsday.qcow2

# Build VMDK for VMware
doomsday build-bootc --type vmdk --output ./dist/doomsday.vmdk

# Build raw disk image
doomsday build-bootc --type raw --output ./dist/doomsday.raw
```

## Architecture Changes

### Container-Based Build

The new system uses a **Containerfile** to define the OS:

```dockerfile
# Containerfile.doomsday
FROM quay.io/centos-bootc/centos-bootc:stream9

# Install only runtime dependencies (NOT Python/Ollama/Kiwix)
# These are all in the fat binary!
RUN dnf install -y tmux curl tar zstd util-linux kbd

# Copy fat binary and data
COPY doomsday /opt/doomsday/
COPY doomsday-data.tar.zst /opt/doomsday/
COPY boot-script/ /opt/doomsday/

# Configure systemd service
RUN systemctl enable doomsday-boot.service
```

### Build Process

1. **Build Container**: `podman build` creates a container image
2. **Convert to ISO**: `bootc-image-builder` converts container to bootable ISO
3. **Output**: Ready-to-boot ISO file

## Troubleshooting

### Podman Not Running

```bash
# Check podman status
podman version

# On macOS/Windows, ensure podman machine is running
podman machine start
```

### Container Build Fails

```bash
# Check Containerfile exists
ls -la Containerfile.doomsday

# Try building manually to see errors
podman build -t test-build -f Containerfile.doomsday .
```

### Bootc Image Builder Issues

```bash
# Pull the builder image manually
podman pull quay.io/centos-bootc/bootc-image-builder:latest

# Check available disk space
df -h .
```

## Benefits of the New Approach

1. **Debuggable**: Container builds are easy to debug - just run the container
2. **Reproducible**: Same container image every time
3. **Flexible**: Easy to customize by editing the Containerfile
4. **Modern**: Uses industry-standard container tools
5. **Multiple Formats**: One build, many output formats
6. **No mkosi**: No more dealing with mkosi's complexity and bugs

## Files Added

- `Containerfile.doomsday` - Defines the OS container image
- `bootc-config.toml` - Configuration for bootc-image-builder
- `src/doomsday/image/bootc_builder.py` - New builder module

## Files Removed/Deprecated

- `src/doomsday/image/iso_builder.py` - Old mkosi-based builder (deprecated)
- `tmp/.doomsday-build/mkosi.*` - mkosi configuration files

## Backward Compatibility

The old `build-iso` command still exists but is deprecated. It will be removed in a future version. Please migrate to `build-bootc`.

## Testing the New Build

```bash
# 1. Build the fat binary
doomsday build-binary

# 2. Build the data pack
doomsday build-data

# 3. Build the bootable ISO (NEW WAY)
doomsday build-bootc

# 4. Test with QEMU
qemu-system-x86_64 -m 8G -enable-kvm -cdrom ./dist/doomsday.iso
```
