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
from doomsday.image.squashfs import (
    LiveBootConfig,
    LiveBootMode,
    generate_dracut_conf,
    generate_fstab_live,
    generate_live_boot_cmdline,
    generate_mksquashfs_command,
    generate_overlay_mount_script,
    generate_squashfs_exclude_list,
    get_all_squashfs_files,
    get_squashfs_packages,
)
from doomsday.image.qemu import (
    QemuConfig,
    generate_create_persistence_disk_script,
    generate_qemu_command,
    generate_qemu_test_script,
    generate_setup_persistence_script,
    get_all_qemu_files,
)
from doomsday.image.python_bundle import (
    Architecture,
    Platform,
    PythonBundleConfig,
    PythonBundleResult,
    PythonVersion,
    calculate_bundle_size,
    generate_python_download_script,
    generate_python_env_script,
    generate_python_install_script,
    generate_python_venv_setup_script,
    get_all_python_bundle_files,
    get_python_bundle_filename,
    get_python_bundle_url,
)
from doomsday.image.mkosi_runner import (
    HybridIsoCreator,
    MkosiOutputFormat,
    MkosiRunResult,
    MkosiRunner,
    generate_iso_creation_script,
    get_iso_info,
)
from doomsday.image.iso_builder import (
    ISOBuildOptions,
    ISOBuildProgress,
    ISOBuildResult,
    ISOBuildStage,
    ISOBuildStatus,
    ISOBuildStep,
    ISOBuilder,
    generate_doomsday_service,
    generate_doomsday_tui_service as generate_iso_tui_service,
    generate_first_boot_script as generate_iso_first_boot_script,
    generate_first_boot_service as generate_iso_first_boot_service,
    generate_mkosi_conf as generate_iso_mkosi_conf,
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
    # SquashFS/Live boot
    "LiveBootConfig",
    "LiveBootMode",
    "generate_dracut_conf",
    "generate_fstab_live",
    "generate_live_boot_cmdline",
    "generate_mksquashfs_command",
    "generate_overlay_mount_script",
    "generate_squashfs_exclude_list",
    "get_all_squashfs_files",
    "get_squashfs_packages",
    # QEMU testing
    "QemuConfig",
    "generate_create_persistence_disk_script",
    "generate_qemu_command",
    "generate_qemu_test_script",
    "generate_setup_persistence_script",
    "get_all_qemu_files",
    # Python bundling
    "Architecture",
    "Platform",
    "PythonBundleConfig",
    "PythonBundleResult",
    "PythonVersion",
    "calculate_bundle_size",
    "generate_python_download_script",
    "generate_python_env_script",
    "generate_python_install_script",
    "generate_python_venv_setup_script",
    "get_all_python_bundle_files",
    "get_python_bundle_filename",
    "get_python_bundle_url",
    # mkosi runner / ISO generation
    "HybridIsoCreator",
    "MkosiOutputFormat",
    "MkosiRunResult",
    "MkosiRunner",
    "generate_iso_creation_script",
    "get_iso_info",
    # Simplified ISO builder (v4.0)
    "ISOBuildOptions",
    "ISOBuildProgress",
    "ISOBuildResult",
    "ISOBuildStage",
    "ISOBuildStatus",
    "ISOBuildStep",
    "ISOBuilder",
    "generate_doomsday_service",
    "generate_iso_tui_service",
    "generate_iso_first_boot_script",
    "generate_iso_first_boot_service",
    "generate_iso_mkosi_conf",
]
