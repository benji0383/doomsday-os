"""
Bootc-based image builder for Doomsday OS v4.0.

This module creates bootable ISO images using the fat binary architecture
and tmux-based boot scripts. The ISO contains just four files:
- Fat binary (doomsday)
- Data pack (doomsday-data.tar.zst)
- Boot script (boot.sh)
- TUI runner (run-tui.sh)

Uses bootc-image-builder for reliable, modern bootable images.
"""

from doomsday.image.bootc_builder import (
    BootcBuildOptions,
    BootcBuildProgress,
    BootcBuildResult,
    BootcBuildStage,
    BootcBuildStatus,
    BootcBuildStep,
    BootcImageBuilder,
)

__all__ = [
    # Bootc Builder
    "BootcBuildOptions",
    "BootcBuildProgress",
    "BootcBuildResult",
    "BootcBuildStage",
    "BootcBuildStatus",
    "BootcBuildStep",
    "BootcImageBuilder",
]
