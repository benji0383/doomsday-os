# Blueboots ISO Builder

This directory contains scripts and templates for building a bootable ISO image.

## Structure

- `build-iso.py` - Main script to build the ISO
- `Containerfile.template` - Template for the ISO Containerfile
- `build/` - Build output directory (generated)

## Usage

```bash
./build-iso.py /path/to/doomsday-folder
```

The doomsday folder should contain:
- `doomsday` - The fat binary
- `doomsday-data.tar` or `doomsday-data.tar.zst` - The data pack

## Requirements

- Podman
- bootc-image-builder
