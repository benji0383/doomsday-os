"""Tests for SquashFS and live boot configuration."""

from pathlib import Path

import pytest

from doomsday.image.squashfs import (
    LiveBootConfig,
    LiveBootMode,
    generate_dracut_conf,
    generate_fstab_live,
    generate_live_boot_cmdline,
    generate_mksquashfs_command,
    generate_overlay_mount_script,
    generate_overlay_mount_service,
    generate_squashfs_exclude_list,
    get_all_squashfs_files,
    get_squashfs_packages,
)


class TestLiveBootConfig:
    """Tests for LiveBootConfig dataclass."""
    
    def test_default_config(self):
        """Test default live boot configuration."""
        config = LiveBootConfig()
        
        assert config.mode == LiveBootMode.TMPFS
        assert config.persistence_label == "DOOMSDAY_DATA"
        assert config.tmpfs_size == "50%"
        assert config.squashfs_compression == "zstd"
        assert config.squashfs_block_size == 262144
    
    def test_custom_config(self):
        """Test custom live boot configuration."""
        config = LiveBootConfig(
            mode=LiveBootMode.PERSISTENT,
            persistence_label="MY_DATA",
            tmpfs_size="75%",
            squashfs_compression="lz4",
            squashfs_block_size=131072,
        )
        
        assert config.mode == LiveBootMode.PERSISTENT
        assert config.persistence_label == "MY_DATA"
        assert config.tmpfs_size == "75%"
        assert config.squashfs_compression == "lz4"
        assert config.squashfs_block_size == 131072
    
    def test_validate_success(self):
        """Test validation passes for valid config."""
        config = LiveBootConfig()
        config.validate()  # Should not raise
    
    def test_validate_invalid_compression(self):
        """Test validation fails for invalid compression."""
        config = LiveBootConfig(squashfs_compression="invalid")
        
        with pytest.raises(ValueError, match="Invalid compression"):
            config.validate()
    
    def test_validate_persistent_without_label(self):
        """Test validation fails for persistent mode without label."""
        config = LiveBootConfig(
            mode=LiveBootMode.PERSISTENT,
            persistence_label="",
        )
        
        with pytest.raises(ValueError, match="Persistence label required"):
            config.validate()


class TestLiveBootCmdline:
    """Tests for kernel command line generation."""
    
    def test_tmpfs_mode_cmdline(self):
        """Test command line for tmpfs mode."""
        config = LiveBootConfig(mode=LiveBootMode.TMPFS)
        cmdline = generate_live_boot_cmdline(config)
        
        assert "rd.live.image" in cmdline
        assert "rd.live.overlay.overlayfs=1" in cmdline
        assert "rd.live.overlay.size=50%" in cmdline
    
    def test_persistent_mode_cmdline(self):
        """Test command line for persistent mode."""
        config = LiveBootConfig(
            mode=LiveBootMode.PERSISTENT,
            persistence_label="MY_DATA",
        )
        cmdline = generate_live_boot_cmdline(config)
        
        assert "rd.live.image" in cmdline
        assert "rd.live.overlay.persistent=1" in cmdline
        assert "rd.live.overlay.label=MY_DATA" in cmdline
    
    def test_readonly_mode_cmdline(self):
        """Test command line for readonly mode."""
        config = LiveBootConfig(mode=LiveBootMode.READONLY)
        cmdline = generate_live_boot_cmdline(config)
        
        assert "rd.live.image" in cmdline
        assert "rd.live.overlay.readonly=1" in cmdline


class TestDracutConf:
    """Tests for dracut configuration generation."""
    
    def test_dracut_conf_content(self):
        """Test dracut configuration has required content."""
        conf = generate_dracut_conf()
        
        # Check for essential modules
        assert "dmsquash-live" in conf
        assert "livenet" in conf
        
        # Check for filesystem support
        assert "squashfs" in conf
        assert "overlay" in conf
        
        # Check for compression
        assert "compress=" in conf


class TestFstabLive:
    """Tests for live boot fstab generation."""
    
    def test_fstab_content(self):
        """Test fstab has required mounts."""
        fstab = generate_fstab_live()
        
        # Data partition
        assert "DOOMSDAY_DATA" in fstab
        assert "/data" in fstab
        
        # EFI partition
        assert "/boot/efi" in fstab
        
        # tmpfs mounts
        assert "tmpfs" in fstab
        assert "/tmp" in fstab
        assert "/var/tmp" in fstab
    
    def test_fstab_nofail_for_data(self):
        """Test that data partition has nofail option for graceful boot."""
        fstab = generate_fstab_live()
        
        # Find the DOOMSDAY_DATA line
        data_line = [line for line in fstab.split('\n') 
                     if 'DOOMSDAY_DATA' in line and not line.strip().startswith('#')][0]
        
        # Must have nofail to continue boot without the partition
        assert "nofail" in data_line
        # Must have device-timeout=0 to not wait for missing device
        assert "x-systemd.device-timeout=0" in data_line
        # Fsck pass must be 0 to prevent systemd-fsck dependency failure
        # The line format is: <device> <mount> <type> <options> <dump> <pass>
        fields = data_line.split()
        assert len(fields) >= 6
        assert fields[-1] == "0", "fsck pass must be 0 to prevent systemd-fsck failures"


class TestSquashfsExcludeList:
    """Tests for SquashFS exclude list generation."""
    
    def test_exclude_list_content(self):
        """Test exclude list contains expected paths."""
        exclude = generate_squashfs_exclude_list()
        
        # Runtime data directories
        assert "/data" in exclude
        assert "/var/log" in exclude
        assert "/tmp" in exclude
        
        # Cache files
        assert "__pycache__" in exclude
        assert "*.pyc" in exclude


class TestOverlayMountScript:
    """Tests for overlay mount script generation."""
    
    def test_overlay_script_content(self):
        """Test overlay mount script has required content."""
        script = generate_overlay_mount_script()
        
        # Check for shebang
        assert script.startswith("#!/bin/bash")
        
        # Check for overlay mount commands
        assert "mount -t overlay" in script
        assert "upperdir=" in script
        assert "workdir=" in script


class TestMksquashfsCommand:
    """Tests for mksquashfs command generation."""
    
    def test_default_command(self, tmp_path: Path):
        """Test default mksquashfs command."""
        source = tmp_path / "root"
        output = tmp_path / "root.squashfs"
        
        cmd = generate_mksquashfs_command(source, output)
        
        assert "mksquashfs" in cmd
        assert str(source) in cmd
        assert str(output) in cmd
        assert "-comp" in cmd
        assert "zstd" in cmd
    
    def test_custom_compression(self, tmp_path: Path):
        """Test mksquashfs with custom compression."""
        source = tmp_path / "root"
        output = tmp_path / "root.squashfs"
        config = LiveBootConfig(squashfs_compression="lz4")
        
        cmd = generate_mksquashfs_command(source, output, config)
        
        assert "lz4" in cmd
    
    def test_with_exclude_file(self, tmp_path: Path):
        """Test mksquashfs with exclude file."""
        source = tmp_path / "root"
        output = tmp_path / "root.squashfs"
        exclude = tmp_path / "exclude.txt"
        exclude.write_text("/tmp\n/data\n")
        
        cmd = generate_mksquashfs_command(source, output, exclude_file=exclude)
        
        assert "-ef" in cmd
        assert str(exclude) in cmd


class TestGetSquashfsPackages:
    """Tests for package list generation."""
    
    def test_packages_list(self):
        """Test that required packages are included."""
        packages = get_squashfs_packages()
        
        assert "dracut" in packages
        assert "dracut-live" in packages
        assert "squashfs-tools" in packages
        assert "fuse-overlayfs" in packages


class TestGetAllSquashfsFiles:
    """Tests for getting all SquashFS configuration files."""
    
    def test_all_files_returned(self):
        """Test that all configuration files are returned."""
        files = get_all_squashfs_files()
        
        # Check for key files
        assert "etc/dracut.conf.d/doomsday.conf" in files
        assert "etc/fstab" in files
        assert "etc/doomsday/squashfs-exclude.txt" in files
        assert "usr/local/bin/doomsday-mount-overlays" in files
    
    def test_files_with_custom_config(self):
        """Test files with custom configuration."""
        config = LiveBootConfig(mode=LiveBootMode.PERSISTENT)
        files = get_all_squashfs_files(config)
        
        assert len(files) > 0
        for path, content in files.items():
            assert content is not None
            assert len(content) > 0
