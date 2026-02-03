"""
Simplified ISO builder for Doomsday OS v4.0.

This module creates bootable ISO images using the fat binary architecture.
The ISO contains just two files (fat binary + data pack) and boots into
a minimal system that extracts data and starts services.
"""

from doomsday.image.iso_builder import (
    ISOBuildOptions,
    ISOBuildProgress,
    ISOBuildResult,
    ISOBuildStage,
    ISOBuildStatus,
    ISOBuildStep,
    ISOBuilder,
    generate_doomsday_service,
    generate_doomsday_tui_service,
    generate_first_boot_script,
    generate_first_boot_service,
    generate_getty_override,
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
    "generate_doomsday_service",
    "generate_doomsday_tui_service",
    "generate_first_boot_script",
    "generate_first_boot_service",
    "generate_getty_override",
    "generate_mkosi_conf",
    "generate_mkosi_postinst",
]
