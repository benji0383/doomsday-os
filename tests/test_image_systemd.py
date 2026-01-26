"""Tests for the systemd service generators."""

import pytest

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


class TestOllamaService:
    """Tests for Ollama service generation."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_ollama_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_description(self):
        """Test that description is present."""
        service = generate_ollama_service()
        
        assert "Description=Ollama" in service
    
    def test_exec_start(self):
        """Test that ExecStart is defined."""
        service = generate_ollama_service()
        
        # Ollama binary is bundled to /usr/local/bin (not /usr/bin)
        assert "ExecStart=/usr/local/bin/ollama serve" in service
    
    def test_environment_variables(self):
        """Test that required environment variables are set."""
        service = generate_ollama_service()
        
        assert "OLLAMA_HOST=" in service
        assert "OLLAMA_MODELS=" in service
    
    def test_security_hardening(self):
        """Test that security options are present."""
        service = generate_ollama_service()
        
        assert "NoNewPrivileges=yes" in service
        assert "PrivateTmp=yes" in service
        assert "ProtectSystem=strict" in service


class TestKiwixService:
    """Tests for Kiwix service generation."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_kiwix_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_port_configuration(self):
        """Test that port 8080 is configured."""
        service = generate_kiwix_service()
        
        assert "--port=8080" in service or "8080" in service
    
    def test_library_path(self):
        """Test that library path is configured."""
        service = generate_kiwix_service()
        
        assert "/data/zim" in service


class TestAgentRuntimeService:
    """Tests for Agent Runtime service generation."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_agent_runtime_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_dependencies(self):
        """Test that dependencies are specified."""
        service = generate_agent_runtime_service()
        
        assert "After=" in service
        assert "ollama.service" in service
        assert "kiwix.service" in service
    
    def test_exec_start(self):
        """Test that ExecStart runs doomsday serve."""
        service = generate_agent_runtime_service()
        
        assert "doomsday serve" in service or "python -m doomsday serve" in service
    
    def test_environment_variables(self):
        """Test that environment variables are configured."""
        service = generate_agent_runtime_service()
        
        assert "DOOMSDAY_OLLAMA_HOST" in service or "OLLAMA" in service
        assert "DOOMSDAY_KIWIX_URL" in service or "KIWIX" in service


class TestDoomsdayTuiService:
    """Tests for TUI service generation."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_doomsday_tui_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_tty_configuration(self):
        """Test that TTY is configured."""
        service = generate_doomsday_tui_service()
        
        assert "TTYPath=" in service or "tty" in service.lower()
    
    def test_depends_on_runtime(self):
        """Test that it depends on the agent runtime."""
        service = generate_doomsday_tui_service()
        
        assert "agent-runtime.service" in service
    
    def test_mode_condition(self):
        """Test that TUI mode condition is present."""
        service = generate_doomsday_tui_service()
        
        assert "ConditionPathExists" in service
        assert "mode-tui" in service


class TestDoomsdayGuiService:
    """Tests for GUI service generation."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_doomsday_gui_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_mode_condition(self):
        """Test that GUI mode condition is present."""
        service = generate_doomsday_gui_service()
        
        assert "ConditionPathExists" in service
        assert "mode-gui" in service


class TestWaitForServicesScript:
    """Tests for the wait-for-services script."""
    
    def test_is_bash_script(self):
        """Test that it's a bash script."""
        script = generate_wait_for_services_script()
        
        assert script.startswith("#!/bin/bash")
    
    def test_waits_for_ollama(self):
        """Test that it waits for Ollama."""
        script = generate_wait_for_services_script()
        
        assert "ollama" in script.lower() or "11434" in script
    
    def test_waits_for_kiwix(self):
        """Test that it waits for Kiwix."""
        script = generate_wait_for_services_script()
        
        assert "kiwix" in script.lower() or "8080" in script
    
    def test_has_timeout(self):
        """Test that there's a timeout."""
        script = generate_wait_for_services_script()
        
        assert "timeout" in script.lower() or "TIMEOUT" in script


class TestFirstBootService:
    """Tests for first-boot service generation."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_first_boot_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_oneshot_type(self):
        """Test that it's a oneshot service."""
        service = generate_first_boot_service()
        
        assert "Type=oneshot" in service
    
    def test_condition_not_initialized(self):
        """Test that it only runs on first boot."""
        service = generate_first_boot_service()
        
        assert "ConditionPathExists=!" in service
        assert ".initialized" in service


class TestFirstBootScript:
    """Tests for first-boot script generation."""
    
    def test_is_bash_script(self):
        """Test that it's a bash script."""
        script = generate_first_boot_script()
        
        assert script.startswith("#!/bin/bash")
    
    def test_creates_users(self):
        """Test that it creates required users."""
        script = generate_first_boot_script()
        
        assert "ollama" in script
        assert "kiwix" in script
        assert "doomsday" in script
    
    def test_creates_directories(self):
        """Test that it creates data directories."""
        script = generate_first_boot_script()
        
        assert "/data/models" in script
        assert "/data/zim" in script
        assert "/data/conversations" in script
    
    def test_marks_initialized(self):
        """Test that it marks the system as initialized."""
        script = generate_first_boot_script()
        
        assert ".initialized" in script
    
    def test_data_partition_handling(self):
        """Test that it handles missing /data partition gracefully."""
        script = generate_first_boot_script()
        
        # Should check if /data is mounted
        assert "mountpoint" in script
        # Should use rootfs /data fallback when partition is missing
        # (ZIM files are already in /data from the build, so no tmpfs needed)
        assert "mkdir -p /data" in script


class TestZramService:
    """Tests for zram service generation."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_zram_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_oneshot_type(self):
        """Test that it's a oneshot service."""
        service = generate_zram_service()
        
        assert "Type=oneshot" in service


class TestZramScript:
    """Tests for zram setup script."""
    
    def test_is_bash_script(self):
        """Test that it's a bash script."""
        script = generate_zram_script()
        
        assert script.startswith("#!/bin/bash")
    
    def test_loads_zram_module(self):
        """Test that it loads the zram module."""
        script = generate_zram_script()
        
        assert "modprobe zram" in script
    
    def test_sets_compression(self):
        """Test that it configures compression."""
        script = generate_zram_script()
        
        assert "comp_algorithm" in script
    
    def test_enables_swap(self):
        """Test that it enables swap."""
        script = generate_zram_script()
        
        assert "swapon" in script
