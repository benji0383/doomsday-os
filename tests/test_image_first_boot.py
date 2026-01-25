"""Tests for the first-boot TUI module."""

import pytest

from doomsday.image.first_boot import (
    generate_boot_mode_selector_script,
    generate_boot_mode_service,
    generate_console_getty_override,
    generate_first_boot_tui_script,
    generate_first_boot_tui_service,
    get_all_first_boot_files,
)


class TestFirstBootTuiScript:
    """Tests for the first-boot TUI script."""
    
    def test_is_bash_script(self):
        """Test that it's a bash script."""
        script = generate_first_boot_tui_script()
        
        assert script.startswith("#!/bin/bash")
    
    def test_has_banner(self):
        """Test that it displays the Doomsday banner."""
        script = generate_first_boot_tui_script()
        
        assert "DOOMSDAY" in script.upper() or "doomsday" in script.lower()
        assert "print_banner" in script
    
    def test_waits_for_ollama(self):
        """Test that it waits for Ollama service."""
        script = generate_first_boot_tui_script()
        
        assert "ollama" in script.lower() or "11434" in script
    
    def test_waits_for_kiwix(self):
        """Test that it waits for Kiwix service."""
        script = generate_first_boot_tui_script()
        
        assert "kiwix" in script.lower() or "8080" in script
    
    def test_waits_for_agent_runtime(self):
        """Test that it waits for the agent runtime."""
        script = generate_first_boot_tui_script()
        
        assert "agent" in script.lower() or "8000" in script
    
    def test_has_status_functions(self):
        """Test that it has status indicator functions."""
        script = generate_first_boot_tui_script()
        
        assert "status_ok" in script
        assert "status_fail" in script
        assert "status_working" in script
    
    def test_checks_health_endpoint(self):
        """Test that it checks the health endpoint."""
        script = generate_first_boot_tui_script()
        
        assert "/api/health" in script
    
    def test_has_colors(self):
        """Test that it uses terminal colors."""
        script = generate_first_boot_tui_script()
        
        assert "GREEN" in script
        assert "RED" in script
        assert "YELLOW" in script


class TestFirstBootTuiService:
    """Tests for the first-boot TUI service."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_first_boot_tui_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_is_oneshot(self):
        """Test that it's a oneshot service."""
        service = generate_first_boot_tui_service()
        
        assert "Type=oneshot" in service
    
    def test_runs_on_tty(self):
        """Test that it runs on TTY."""
        service = generate_first_boot_tui_service()
        
        assert "TTY" in service
        assert "tty1" in service
    
    def test_condition_first_boot(self):
        """Test that it only runs on first boot."""
        service = generate_first_boot_tui_service()
        
        assert "ConditionPathExists=!" in service
        assert "first-boot-complete" in service
    
    def test_creates_marker_on_complete(self):
        """Test that it creates the first-boot-complete marker."""
        service = generate_first_boot_tui_service()
        
        assert "touch" in service
        assert "first-boot-complete" in service
    
    def test_runs_before_main_tui(self):
        """Test that it runs before the main TUI."""
        service = generate_first_boot_tui_service()
        
        assert "Before=" in service


class TestBootModeSelector:
    """Tests for boot mode selector script."""
    
    def test_is_bash_script(self):
        """Test that it's a bash script."""
        script = generate_boot_mode_selector_script()
        
        assert script.startswith("#!/bin/bash")
    
    def test_checks_cmdline(self):
        """Test that it checks kernel command line."""
        script = generate_boot_mode_selector_script()
        
        assert "/proc/cmdline" in script
    
    def test_handles_gui_mode(self):
        """Test that it handles GUI mode selection."""
        script = generate_boot_mode_selector_script()
        
        assert "mode=gui" in script or "mode-gui" in script
    
    def test_handles_tui_mode(self):
        """Test that it handles TUI mode selection."""
        script = generate_boot_mode_selector_script()
        
        assert "mode=tui" in script or "mode-tui" in script
    
    def test_defaults_to_tui(self):
        """Test that TUI is the default mode."""
        script = generate_boot_mode_selector_script()
        
        # Check that there's a default case that sets TUI mode
        assert "mode-tui" in script
        # Look for "default" or "else" suggesting fallback
        assert "else" in script.lower() or "default" in script.lower()


class TestBootModeService:
    """Tests for boot mode service."""
    
    def test_basic_structure(self):
        """Test that the service has basic systemd structure."""
        service = generate_boot_mode_service()
        
        assert "[Unit]" in service
        assert "[Service]" in service
        assert "[Install]" in service
    
    def test_is_oneshot(self):
        """Test that it's a oneshot service."""
        service = generate_boot_mode_service()
        
        assert "Type=oneshot" in service
    
    def test_runs_early(self):
        """Test that it runs early in boot."""
        service = generate_boot_mode_service()
        
        # Should run before other services
        assert "Before=" in service


class TestConsoleGettyOverride:
    """Tests for console getty override."""
    
    def test_is_service_override(self):
        """Test that it's a valid systemd override."""
        override = generate_console_getty_override()
        
        assert "[Service]" in override
    
    def test_configures_autologin(self):
        """Test that it configures autologin."""
        override = generate_console_getty_override()
        
        assert "autologin" in override.lower()
    
    def test_uses_agetty(self):
        """Test that it uses agetty."""
        override = generate_console_getty_override()
        
        assert "agetty" in override


class TestGetAllFirstBootFiles:
    """Tests for the get_all_first_boot_files function."""
    
    def test_returns_dict(self):
        """Test that it returns a dictionary."""
        files = get_all_first_boot_files()
        
        assert isinstance(files, dict)
    
    def test_has_scripts(self):
        """Test that scripts are included."""
        files = get_all_first_boot_files()
        
        script_paths = [p for p in files.keys() if p.startswith("usr/local/bin/")]
        assert len(script_paths) >= 2
    
    def test_has_services(self):
        """Test that services are included."""
        files = get_all_first_boot_files()
        
        service_paths = [p for p in files.keys() if ".service" in p]
        assert len(service_paths) >= 2
    
    def test_has_getty_override(self):
        """Test that getty override is included."""
        files = get_all_first_boot_files()
        
        has_override = any("getty" in p.lower() for p in files.keys())
        assert has_override
    
    def test_all_paths_relative(self):
        """Test that all paths are relative (no leading slash)."""
        files = get_all_first_boot_files()
        
        for path in files.keys():
            assert not path.startswith("/"), f"Path should be relative: {path}"
    
    def test_scripts_are_not_empty(self):
        """Test that scripts have content."""
        files = get_all_first_boot_files()
        
        for path, content in files.items():
            if path.startswith("usr/local/bin/"):
                assert len(content) > 0, f"Script {path} is empty"
    
    def test_services_have_unit_sections(self):
        """Test that services have [Unit] sections."""
        files = get_all_first_boot_files()
        
        for path, content in files.items():
            # Check only full service files, not drop-in overrides
            if path.endswith(".service") and content:
                assert "[Unit]" in content, f"Service {path} missing [Unit] section"
