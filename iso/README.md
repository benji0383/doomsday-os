# Doomsday OS - LIVE ISO Builder

This directory contains scripts and templates for building a **LIVE** bootable ISO image.

## ⚠️ IMPORTANT: LIVE MODE ONLY

**This ISO runs entirely from RAM. There is NO installation option.**

- All changes are lost when you reboot
- No disk installation is possible
- Perfect for demos, testing, and ephemeral environments
- The system boots directly into the Doomsday TUI

## Structure

- `build-iso.py` - Main script to build the LIVE ISO
- `Containerfile.template` - Template for the live container image
- `build/` - Build output directory (generated)

## Usage

```bash
./build-iso.py /path/to/doomsday-folder
```

The doomsday folder should contain:
- `doomsday` - The fat binary
- `doomsday-data.tar` or `doomsday-data.tar.zst` - The data pack

## How It Works

1. **Builds a container image** with all Doomsday OS components
2. **Creates a RAW disk image** from the container using `bootc-image-builder`
3. **Converts to Live ISO** that boots entirely from RAM using livecd-tools

## Requirements

- Podman (rootful mode required)
- bootc-image-builder
- Sufficient RAM (the entire OS runs from memory)

## Output

The script produces:
- `output/doomsday-live.iso` - The live bootable ISO
- `output/raw/disk.raw` - The intermediate RAW disk image (can be used directly)

## Booting

1. Write the ISO to a USB drive using `dd`, balenaEtcher, or similar
2. Boot from the USB drive
3. The system will automatically boot into Doomsday OS
4. **All changes are ephemeral** - they disappear on reboot

## Technical Details

The live ISO uses:
- `dracut-live` for live boot support
- `rd.live.ram=1` kernel parameter to load everything into RAM
- tmpfs for the root filesystem
- No persistent storage mounted

This ensures a clean, immutable experience every boot.
