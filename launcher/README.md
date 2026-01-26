# Doomsday Launcher

Rust-based self-extracting launcher stub for the Doomsday fat binary.

## Overview

The launcher is a small (~1MB) Rust binary that:

1. Parses CLI arguments
2. Detects and extracts the embedded archive (if present)
3. Sets up environment variables
4. Executes into the appropriate component (Python supervisor, TUI, etc.)

## Building

```bash
cargo build --release
```

## Testing

```bash
cargo test
```

## Archive Format

The fat binary has this structure:

```
┌────────────────────────────────────┐
│  Launcher ELF binary               │
├────────────────────────────────────┤
│  __DOOMSDAY_ARCHIVE__ marker       │
├────────────────────────────────────┤
│  Embedded archive (zstd + tar)     │
├────────────────────────────────────┤
│  Trailer:                          │
│    - Archive offset (8 bytes)      │
│    - Archive size (8 bytes)        │
│    - Magic: DOOMSDAY_END (12 bytes)│
└────────────────────────────────────┘
```
