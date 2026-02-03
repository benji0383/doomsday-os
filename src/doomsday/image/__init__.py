"""
Simplified ISO builder for Doomsday OS v4.0.

This module creates bootable ISO images using the fat binary architecture
and tmux-based boot scripts. The ISO contains just four files:
- Fat binary (doomsday)
- Data pack (doomsday-data.tar.zst)
- Boot script (boot.sh)
- TUI runner (run-tui.sh)

No complex systemd services - just simple bash scripts!
"""

from doomsday.image.iso_builder import (
    ISOBuildOptions,
    ISOBuildProgress,
    ISOBuildResult,
    ISOBuildStage,
    ISOBuildStatus,
    ISOBuildStep,
    ISOBuilder,
    generate_autologin_service,
    generate_mkosi_conf,
    generate_mkosi_postinst,
)

__all__ = [
    # ISO Builder
    "ISOBuildOptions",
    "ISOBuildProgress",
    "ISOBuildResult",
    "ISOBuildStage",
    "ISOBuildStatus",
    "ISOBuildStep",
    "ISOBuilder",
    # Service generators
    "generate_autologin_service",
    "generate_mkosi_conf",
    "generate_mkosi_postinst",
]
