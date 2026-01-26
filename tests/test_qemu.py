"""Tests for QEMU testing utilities."""

from pathlib import Path

import pytest

from doomsday.image.qemu import (
    QemuConfig,
    generate_create_persistence_disk_script,
    generate_qemu_command,
    generate_qemu_test_script,
    generate_setup_persistence_script,
    get_all_qemu_files,
)


class TestQemuConfig:
    """Tests for QemuConfig dataclass."""
    
    def test_default_config(self):
        """Test default QEMU configuration."""
        config = QemuConfig()
        
        assert config.memory_mb == 4096
        assert config.cpus == 2
        assert config.cpu_model == "host"
        assert config.display == "gtk"
        assert config.boot_mode == "uefi"
        assert config.enable_kvm is True
        assert config.headless is False
    
    def test_custom_config(self):
        """Test custom QEMU configuration."""
        config = QemuConfig(
            memory_mb=8192,
            cpus=4,
            display="none",
            boot_mode="bios",
            enable_kvm=False,
            headless=True,
        )
        
        assert config.memory_mb == 8192
        assert config.cpus == 4
        assert config.display == "none"
        assert config.boot_mode == "bios"
        assert config.enable_kvm is False
        assert config.headless is True
    
    def test_port_forwarding(self):
        """Test port forwarding configuration."""
        config = QemuConfig(
            forward_ports=[
                (8000, 8000),
                (8080, 8080),
            ],
        )
        
        assert config.forward_ports == [(8000, 8000), (8080, 8080)]


class TestGenerateQemuCommand:
    """Tests for QEMU command generation."""
    
    def test_basic_command(self, tmp_path: Path):
        """Test basic QEMU command generation."""
        image = tmp_path / "test.iso"
        cmd = generate_qemu_command(image)
        
        assert "qemu-system-x86_64" in cmd
        assert "-m" in cmd
        assert "4096" in cmd  # Default memory
        assert "-smp" in cmd
        assert "2" in cmd  # Default CPUs
    
    def test_iso_boot(self, tmp_path: Path):
        """Test QEMU command for ISO boot."""
        image = tmp_path / "test.iso"
        cmd = generate_qemu_command(image)
        
        assert "-cdrom" in cmd
        assert str(image) in cmd
        assert "-boot" in cmd
        assert "d" in cmd
    
    def test_disk_boot(self, tmp_path: Path):
        """Test QEMU command for disk image boot."""
        image = tmp_path / "test.img"
        cmd = generate_qemu_command(image)
        
        assert "-drive" in cmd
        # Should have a drive option with virtio
        cmd_str = " ".join(cmd)
        assert "virtio" in cmd_str
        assert str(image) in cmd_str
    
    def test_kvm_enabled(self, tmp_path: Path):
        """Test QEMU command with KVM enabled."""
        image = tmp_path / "test.iso"
        config = QemuConfig(enable_kvm=True)
        cmd = generate_qemu_command(image, config)
        
        assert "-enable-kvm" in cmd
    
    def test_kvm_disabled(self, tmp_path: Path):
        """Test QEMU command with KVM disabled."""
        image = tmp_path / "test.iso"
        config = QemuConfig(enable_kvm=False)
        cmd = generate_qemu_command(image, config)
        
        assert "-enable-kvm" not in cmd
    
    def test_headless_mode(self, tmp_path: Path):
        """Test QEMU command in headless mode."""
        image = tmp_path / "test.iso"
        config = QemuConfig(headless=True)
        cmd = generate_qemu_command(image, config)
        
        assert "-display" in cmd
        assert "none" in cmd
    
    def test_vnc_display(self, tmp_path: Path):
        """Test QEMU command with VNC display."""
        image = tmp_path / "test.iso"
        config = QemuConfig(display="vnc", vnc_port=5901)
        cmd = generate_qemu_command(image, config)
        
        assert "-vnc" in cmd
    
    def test_port_forwarding_in_command(self, tmp_path: Path):
        """Test QEMU command with port forwarding."""
        image = tmp_path / "test.iso"
        config = QemuConfig(
            forward_ports=[
                (8000, 8000),
                (8080, 8080),
            ],
        )
        cmd = generate_qemu_command(image, config)
        
        # Should have netdev with hostfwd
        assert "-netdev" in cmd
        cmd_str = " ".join(cmd)
        assert "hostfwd" in cmd_str
    
    def test_no_network(self, tmp_path: Path):
        """Test QEMU command with network disabled."""
        image = tmp_path / "test.iso"
        config = QemuConfig(enable_network=False)
        cmd = generate_qemu_command(image, config)
        
        assert "-nic" in cmd
        assert "none" in cmd
    
    def test_serial_console(self, tmp_path: Path):
        """Test QEMU command includes serial console."""
        image = tmp_path / "test.iso"
        cmd = generate_qemu_command(image)
        
        assert "-serial" in cmd


class TestGenerateQemuTestScript:
    """Tests for QEMU test script generation."""
    
    def test_script_is_bash(self, tmp_path: Path):
        """Test that generated script is a bash script."""
        image = tmp_path / "test.iso"
        script = generate_qemu_test_script(image)
        
        assert script.startswith("#!/bin/bash")
    
    def test_script_contains_image_path(self, tmp_path: Path):
        """Test that script contains the image path."""
        image = tmp_path / "test.iso"
        script = generate_qemu_test_script(image)
        
        assert str(image) in script
    
    def test_script_has_kvm_check(self, tmp_path: Path):
        """Test that script checks for KVM availability."""
        image = tmp_path / "test.iso"
        script = generate_qemu_test_script(image)
        
        assert "/dev/kvm" in script
    
    def test_script_has_headless_option(self, tmp_path: Path):
        """Test that script supports headless mode."""
        image = tmp_path / "test.iso"
        script = generate_qemu_test_script(image)
        
        assert "--headless" in script
    
    def test_script_is_offline_by_default(self, tmp_path: Path):
        """Test that script runs offline by default (air-gapped)."""
        image = tmp_path / "test.iso"
        script = generate_qemu_test_script(image)
        
        # Should document offline/air-gapped operation
        assert "offline" in script.lower() or "air-gapped" in script.lower()
        # Should NOT have port forwarding by default
        assert "hostfwd" not in script


class TestGenerateSetupPersistenceScript:
    """Tests for persistence setup script generation."""
    
    def test_script_is_bash(self):
        """Test that generated script is a bash script."""
        script = generate_setup_persistence_script()
        
        assert script.startswith("#!/bin/bash")
    
    def test_script_creates_label(self):
        """Test that script creates the correct label."""
        script = generate_setup_persistence_script()
        
        assert "DOOMSDAY_DATA" in script
    
    def test_script_creates_directories(self):
        """Test that script creates required directories."""
        script = generate_setup_persistence_script()
        
        assert "mkdir" in script
        assert "zim" in script
        assert "models" in script
        assert "conversations" in script
    
    def test_script_has_safety_prompt(self):
        """Test that script has a safety confirmation."""
        script = generate_setup_persistence_script()
        
        assert "WARNING" in script
        assert "Are you sure" in script


class TestGenerateCreatePersistenceDiskScript:
    """Tests for create persistence disk script."""
    
    def test_script_is_bash(self):
        """Test that generated script is a bash script."""
        script = generate_create_persistence_disk_script()
        
        assert script.startswith("#!/bin/bash")
    
    def test_script_uses_qcow2(self):
        """Test that script creates qcow2 disk."""
        script = generate_create_persistence_disk_script()
        
        assert "qcow2" in script
        assert "qemu-img" in script


class TestGetAllQemuFiles:
    """Tests for getting all QEMU files."""
    
    def test_returns_test_script(self, tmp_path: Path):
        """Test that test script is returned."""
        image = tmp_path / "test.iso"
        files = get_all_qemu_files(image)
        
        assert "test-qemu.sh" in files
    
    def test_returns_persistence_script(self, tmp_path: Path):
        """Test that persistence script is returned."""
        image = tmp_path / "test.iso"
        files = get_all_qemu_files(image)
        
        assert "usr/local/bin/doomsday-setup-persistence" in files
