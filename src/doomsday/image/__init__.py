"""
Image builder for creating bootable Doomsday OS images.

This module handles the creation of bootable ISO/IMG files using mkosi
and assembles all components: base OS, ZIM files, LLM models, and services.
"""

from doomsday.image.builder import (
    BuildOptions,
    BuildProgress,
    BuildResult,
    BuildStage,
    BuildStatus,
    BuildStep,
    ImageBuilder,
)
from doomsday.image.mkosi import (
    MkosiConfig,
    generate_grub_theme,
    generate_mkosi_postinst_script,
    generate_mkosi_skeleton_structure,
    write_mkosi_structure,
)
from doomsday.image.systemd import (
    generate_agent_runtime_service,
    generate_doomsday_gui_service,
    generate_doomsday_tui_service,
    generate_first_boot_script,
    generate_first_boot_service,
    generate_kiwix_service,
    generate_ollama_service,
    generate_wait_for_services_script,
    generate_zram_script,
    generate_zram_service,
)
from doomsday.image.first_boot import (
    generate_boot_mode_selector_script,
    generate_boot_mode_service,
    generate_console_getty_override,
    generate_first_boot_tui_script,
    generate_first_boot_tui_service,
    get_all_first_boot_files,
)

__all__ = [
    # Builder classes
    "BuildOptions",
    "BuildProgress",
    "BuildResult",
    "BuildStage",
    "BuildStatus",
    "BuildStep",
    "ImageBuilder",
    # mkosi
    "MkosiConfig",
    "generate_grub_theme",
    "generate_mkosi_postinst_script",
    "generate_mkosi_skeleton_structure",
    "write_mkosi_structure",
    # Systemd generators
    "generate_agent_runtime_service",
    "generate_doomsday_gui_service",
    "generate_doomsday_tui_service",
    "generate_first_boot_script",
    "generate_first_boot_service",
    "generate_kiwix_service",
    "generate_ollama_service",
    "generate_wait_for_services_script",
    "generate_zram_script",
    "generate_zram_service",
    # First-boot TUI
    "generate_boot_mode_selector_script",
    "generate_boot_mode_service",
    "generate_console_getty_override",
    "generate_first_boot_tui_script",
    "generate_first_boot_tui_service",
    "get_all_first_boot_files",
]
