"""
Tests for the Doomsday Supervisor module.
"""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from doomsday.supervisor.process import ProcessManager, ProcessInfo, SignalHandler
from doomsday.supervisor.ollama import OllamaManager
from doomsday.supervisor.kiwix import KiwixServerManager
from doomsday.supervisor.launcher import Supervisor, SupervisorConfig


class TestProcessManager:
    """Tests for ProcessManager."""
    
    @pytest.fixture
    def process_manager(self):
        return ProcessManager()
    
    @pytest.mark.asyncio
    async def test_start_simple_process(self, process_manager):
        """Test starting a simple process."""
        info = await process_manager.start(
            name="test",
            cmd=["sleep", "10"],
        )
        
        assert info.name == "test"
        assert info.pid > 0
        assert info.command == ["sleep", "10"]
        assert process_manager.is_running("test")
        
        # Clean up
        await process_manager.stop("test")
    
    @pytest.mark.asyncio
    async def test_stop_process(self, process_manager):
        """Test stopping a process gracefully."""
        await process_manager.start(
            name="test",
            cmd=["sleep", "60"],
        )
        
        assert process_manager.is_running("test")
        
        graceful = await process_manager.stop("test", timeout=2.0)
        
        assert graceful
        assert not process_manager.is_running("test")
    
    @pytest.mark.asyncio
    async def test_start_duplicate_raises(self, process_manager):
        """Test that starting a duplicate process raises an error."""
        await process_manager.start(
            name="test",
            cmd=["sleep", "10"],
        )
        
        with pytest.raises(ValueError, match="already running"):
            await process_manager.start(
                name="test",
                cmd=["sleep", "10"],
            )
        
        # Clean up
        await process_manager.stop("test")
    
    @pytest.mark.asyncio
    async def test_health_check_running(self, process_manager):
        """Test health check for a running process."""
        await process_manager.start(
            name="test",
            cmd=["sleep", "10"],
        )
        
        assert await process_manager.health_check("test")
        
        await process_manager.stop("test")
    
    @pytest.mark.asyncio
    async def test_health_check_not_running(self, process_manager):
        """Test health check for a non-existent process."""
        assert not await process_manager.health_check("nonexistent")
    
    @pytest.mark.asyncio
    async def test_custom_health_check(self, process_manager):
        """Test custom health check callback."""
        health_called = False
        
        async def custom_health():
            nonlocal health_called
            health_called = True
            return True
        
        await process_manager.start(
            name="test",
            cmd=["sleep", "10"],
            health_check=custom_health,
        )
        
        result = await process_manager.health_check("test")
        
        assert health_called
        assert result
        
        await process_manager.stop("test")
    
    @pytest.mark.asyncio
    async def test_wait_healthy_succeeds(self, process_manager):
        """Test waiting for a process to become healthy."""
        await process_manager.start(
            name="test",
            cmd=["sleep", "10"],
        )
        
        # Should succeed immediately since process is running
        result = await process_manager.wait_healthy("test", timeout=2.0)
        
        assert result
        
        await process_manager.stop("test")
    
    @pytest.mark.asyncio
    async def test_stop_all(self, process_manager):
        """Test stopping all processes."""
        await process_manager.start(name="test1", cmd=["sleep", "60"])
        await process_manager.start(name="test2", cmd=["sleep", "60"])
        
        assert process_manager.is_running("test1")
        assert process_manager.is_running("test2")
        
        await process_manager.stop_all()
        
        assert not process_manager.is_running("test1")
        assert not process_manager.is_running("test2")
    
    @pytest.mark.asyncio
    async def test_list_processes(self, process_manager):
        """Test listing all processes."""
        await process_manager.start(name="test1", cmd=["sleep", "10"])
        await process_manager.start(name="test2", cmd=["sleep", "10"])
        
        processes = process_manager.list_processes()
        
        assert len(processes) == 2
        names = {p.name for p in processes}
        assert names == {"test1", "test2"}
        
        await process_manager.stop_all()
    
    @pytest.mark.asyncio
    async def test_get_process(self, process_manager):
        """Test getting process info."""
        await process_manager.start(name="test", cmd=["sleep", "10"])
        
        info = process_manager.get_process("test")
        
        assert info is not None
        assert info.name == "test"
        assert info.command == ["sleep", "10"]
        
        # Non-existent process
        assert process_manager.get_process("nonexistent") is None
        
        await process_manager.stop("test")
    
    @pytest.mark.asyncio
    async def test_restart_process(self, process_manager):
        """Test restarting a process."""
        original = await process_manager.start(name="test", cmd=["sleep", "60"])
        original_pid = original.pid
        
        new_info = await process_manager.restart("test")
        
        assert new_info is not None
        assert new_info.pid != original_pid
        assert process_manager.is_running("test")
        
        await process_manager.stop("test")


class TestOllamaManager:
    """Tests for OllamaManager."""
    
    @pytest.fixture
    def mock_process_manager(self):
        pm = MagicMock(spec=ProcessManager)
        pm.start = AsyncMock()
        pm.stop = AsyncMock()
        pm.wait_healthy = AsyncMock(return_value=True)
        pm.is_running = MagicMock(return_value=True)
        return pm
    
    @pytest.fixture
    def ollama_manager(self, mock_process_manager, tmp_path):
        # Create dummy binary
        binary = tmp_path / "ollama"
        binary.touch()
        models_dir = tmp_path / "models"
        models_dir.mkdir()
        
        return OllamaManager(
            binary=binary,
            models_dir=models_dir,
            process_manager=mock_process_manager,
        )
    
    def test_base_url(self, ollama_manager):
        """Test base URL property."""
        assert ollama_manager.base_url == "http://127.0.0.1:11434"
    
    def test_api_url(self, ollama_manager):
        """Test API URL property."""
        assert ollama_manager.api_url == "http://127.0.0.1:11434/api"
    
    @pytest.mark.asyncio
    async def test_start_creates_models_dir(self, ollama_manager, tmp_path):
        """Test that start creates models dir if missing."""
        # Remove the models dir
        import shutil
        shutil.rmtree(ollama_manager.models_dir)
        
        await ollama_manager.start()
        
        assert ollama_manager.models_dir.exists()
    
    @pytest.mark.asyncio
    async def test_start_calls_process_manager(self, ollama_manager, mock_process_manager):
        """Test that start calls process manager."""
        await ollama_manager.start()
        
        mock_process_manager.start.assert_called_once()
        call_args = mock_process_manager.start.call_args
        assert call_args.kwargs["name"] == "ollama"
        assert "serve" in call_args.kwargs["cmd"]
    
    @pytest.mark.asyncio
    async def test_wait_ready_delegates(self, ollama_manager, mock_process_manager):
        """Test that wait_ready delegates to process manager."""
        result = await ollama_manager.wait_ready(timeout=30.0)
        
        assert result
        mock_process_manager.wait_healthy.assert_called_once_with("ollama", timeout=30.0)


class TestKiwixServerManager:
    """Tests for KiwixServerManager."""
    
    @pytest.fixture
    def mock_process_manager(self):
        pm = MagicMock(spec=ProcessManager)
        pm.start = AsyncMock()
        pm.stop = AsyncMock()
        pm.wait_healthy = AsyncMock(return_value=True)
        pm.is_running = MagicMock(return_value=True)
        return pm
    
    @pytest.fixture
    def kiwix_manager(self, mock_process_manager, tmp_path):
        # Create dummy binaries
        serve_binary = tmp_path / "kiwix-serve"
        serve_binary.touch()
        manage_binary = tmp_path / "kiwix-manage"
        manage_binary.touch()
        
        zim_dir = tmp_path / "zim"
        zim_dir.mkdir()
        
        # Create a dummy ZIM file
        (zim_dir / "test.zim").touch()
        
        return KiwixServerManager(
            serve_binary=serve_binary,
            manage_binary=manage_binary,
            zim_dir=zim_dir,
            process_manager=mock_process_manager,
        )
    
    def test_base_url(self, kiwix_manager):
        """Test base URL property."""
        assert kiwix_manager.base_url == "http://127.0.0.1:8080"
    
    @pytest.mark.asyncio
    async def test_list_zim_files(self, kiwix_manager):
        """Test listing ZIM files."""
        files = await kiwix_manager.list_zim_files()
        
        assert len(files) == 1
        assert files[0].name == "test.zim"
    
    @pytest.mark.asyncio
    async def test_list_zim_files_empty_dir(self, tmp_path, mock_process_manager):
        """Test listing ZIM files in non-existent directory."""
        manager = KiwixServerManager(
            serve_binary=tmp_path / "kiwix-serve",
            manage_binary=tmp_path / "kiwix-manage",
            zim_dir=tmp_path / "nonexistent",
            process_manager=mock_process_manager,
        )
        
        files = await manager.list_zim_files()
        
        assert len(files) == 0


class TestSupervisorConfig:
    """Tests for SupervisorConfig."""
    
    def test_default_values(self, tmp_path):
        """Test default configuration values."""
        config = SupervisorConfig(data_dir=tmp_path)
        
        assert config.api_port == 8000
        assert config.ollama_port == 11434
        assert config.kiwix_port == 8080
        assert not config.web_mode
        assert not config.headless
    
    def test_auto_detect_binaries(self, tmp_path, monkeypatch):
        """Test auto-detection of binary paths from DOOMSDAY_ROOT."""
        root = tmp_path / "doomsday"
        bin_dir = root / "bin"
        bin_dir.mkdir(parents=True)
        
        monkeypatch.setenv("DOOMSDAY_ROOT", str(root))
        
        config = SupervisorConfig(data_dir=tmp_path / "data")
        
        assert config.ollama_binary == bin_dir / "ollama"
        assert config.kiwix_serve_binary == bin_dir / "kiwix-serve"
        assert config.kiwix_manage_binary == bin_dir / "kiwix-manage"
        assert config.tui_binary == bin_dir / "doomsday-tui"


class TestSupervisor:
    """Tests for Supervisor."""
    
    @pytest.fixture
    def config(self, tmp_path):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "models").mkdir()
        (data_dir / "zim").mkdir()
        
        return SupervisorConfig(
            data_dir=data_dir,
            skip_ollama=True,  # Skip for testing
            skip_kiwix=True,   # Skip for testing
            headless=True,     # Don't start UI
        )
    
    @pytest.fixture
    def supervisor(self, config):
        return Supervisor(config)
    
    def test_is_running_initially_false(self, supervisor):
        """Test that supervisor is not running initially."""
        assert not supervisor.is_running
    
    @pytest.mark.asyncio
    async def test_validate_data_dir_missing(self, tmp_path):
        """Test validation fails for missing data directory."""
        config = SupervisorConfig(
            data_dir=tmp_path / "nonexistent",
            skip_ollama=True,
            skip_kiwix=True,
            headless=True,
        )
        supervisor = Supervisor(config)
        
        with pytest.raises(FileNotFoundError, match="Data directory not found"):
            await supervisor._validate_data_dir()
    
    @pytest.mark.asyncio
    async def test_validate_data_dir_missing_zim(self, tmp_path):
        """Test validation fails when ZIM directory is missing and kiwix not skipped."""
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        
        config = SupervisorConfig(
            data_dir=data_dir,
            skip_ollama=True,
            skip_kiwix=False,  # Not skipped
            headless=True,
        )
        supervisor = Supervisor(config)
        
        with pytest.raises(FileNotFoundError, match="ZIM directory not found"):
            await supervisor._validate_data_dir()
    
    @pytest.mark.asyncio
    async def test_validate_data_dir_creates_models(self, tmp_path):
        """Test validation creates models directory if missing."""
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "zim").mkdir()  # ZIM dir exists
        
        config = SupervisorConfig(
            data_dir=data_dir,
            skip_ollama=False,  # Not skipped
            skip_kiwix=True,
            headless=True,
        )
        supervisor = Supervisor(config)
        
        await supervisor._validate_data_dir()
        
        assert (data_dir / "models").exists()
