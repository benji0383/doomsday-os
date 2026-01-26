"""
Tests for the Doomsday supervisor logging module.
"""

import asyncio
import logging
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from doomsday.supervisor.logging import (
    LogConfig,
    LogLevel,
    ProcessLogHandler,
    ProcessLogRouter,
    setup_logging,
    get_logger,
    PROCESS_COLORS,
)


class TestLogConfig:
    """Tests for LogConfig."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = LogConfig()
        
        assert config.level == LogLevel.INFO
        assert config.console_enabled is True
        assert config.console_rich is True
        assert config.file_enabled is False
        assert config.file_path is None
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = LogConfig(
            level=LogLevel.DEBUG,
            console_rich=False,
            file_enabled=True,
            file_path=Path("/tmp/test.log"),
        )
        
        assert config.level == LogLevel.DEBUG
        assert config.console_rich is False
        assert config.file_enabled is True
        assert config.file_path == Path("/tmp/test.log")


class TestLogLevel:
    """Tests for LogLevel enum."""
    
    def test_all_levels(self):
        """Test all log levels exist."""
        assert LogLevel.DEBUG.value == "debug"
        assert LogLevel.INFO.value == "info"
        assert LogLevel.WARNING.value == "warning"
        assert LogLevel.ERROR.value == "error"
    
    def test_from_string(self):
        """Test creating LogLevel from string."""
        assert LogLevel("debug") == LogLevel.DEBUG
        assert LogLevel("info") == LogLevel.INFO


class TestProcessLogHandler:
    """Tests for ProcessLogHandler."""
    
    def test_process_name_extraction(self):
        """Test extracting process names from logger names."""
        handler = ProcessLogHandler()
        
        assert handler._get_process_name("doomsday.supervisor.ollama") == "ollama"
        assert handler._get_process_name("doomsday.supervisor.kiwix") == "kiwix"
        assert handler._get_process_name("doomsday.runtime.api") == "api"
        assert handler._get_process_name("doomsday.supervisor.launcher") == "supervisor"
        assert handler._get_process_name("doomsday.something.else") == "doomsday"
    
    def test_process_colors_defined(self):
        """Test that process colors are defined."""
        assert "ollama" in PROCESS_COLORS
        assert "kiwix" in PROCESS_COLORS
        assert "api" in PROCESS_COLORS
        assert "supervisor" in PROCESS_COLORS


class TestProcessLogRouter:
    """Tests for ProcessLogRouter."""
    
    def test_get_logger(self):
        """Test getting a logger for a process."""
        config = LogConfig()
        router = ProcessLogRouter(config)
        
        logger = router.get_logger("test")
        
        assert logger.name == "doomsday.process.test"
    
    def test_log_level_detection(self):
        """Test automatic log level detection from message content."""
        config = LogConfig()
        router = ProcessLogRouter(config)
        
        assert router._detect_log_level("Some error occurred") == logging.ERROR
        assert router._detect_log_level("FATAL: crash") == logging.ERROR
        assert router._detect_log_level("Warning: low memory") == logging.WARNING
        assert router._detect_log_level("Debug trace info") == logging.DEBUG
        assert router._detect_log_level("Normal message") == logging.INFO
    
    def test_separate_log_files(self):
        """Test separate log file creation for processes."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = LogConfig(
                separate_process_logs=True,
                process_log_dir=Path(tmpdir),
            )
            router = ProcessLogRouter(config)
            
            logger = router.get_logger("test_process")
            logger.info("Test message")
            
            # Verify log file was created
            log_file = Path(tmpdir) / "test_process.log"
            assert log_file.exists()
            
            router.close()
    
    @pytest.mark.asyncio
    async def test_stream_process_output(self):
        """Test streaming output from a process."""
        config = LogConfig()
        router = ProcessLogRouter(config)
        
        # Create a mock stream with test lines
        lines = [
            b"INFO: Server starting\n",
            b"Warning: Low memory\n",
            b"ERROR: Connection failed\n",
            b"",  # End of stream
        ]
        
        class MockStream:
            def __init__(self, lines):
                self.lines = iter(lines)
            
            async def readline(self):
                try:
                    return next(self.lines)
                except StopIteration:
                    return b""
        
        stream = MockStream(lines)
        
        with patch.object(router, 'get_logger') as mock_get_logger:
            mock_logger = MagicMock()
            mock_get_logger.return_value = mock_logger
            
            await router.stream_process_output("test", stream)
            
            # Verify logger was called
            assert mock_logger.log.call_count == 3


class TestSetupLogging:
    """Tests for setup_logging function."""
    
    def test_setup_default(self):
        """Test setting up logging with defaults."""
        setup_logging()
        
        logger = logging.getLogger("doomsday")
        assert logger.level == logging.INFO
    
    def test_setup_debug_level(self):
        """Test setting up logging with debug level."""
        config = LogConfig(level=LogLevel.DEBUG)
        setup_logging(config)
        
        logger = logging.getLogger("doomsday")
        assert logger.level == logging.DEBUG
    
    def test_setup_with_file(self):
        """Test setting up logging with file output."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".log") as f:
            config = LogConfig(
                file_enabled=True,
                file_path=Path(f.name),
            )
            setup_logging(config)
            
            logger = logging.getLogger("doomsday")
            logger.info("Test message")
            
            # Read log file and verify
            with open(f.name) as log_file:
                content = log_file.read()
                assert "Test message" in content
            
            # Cleanup
            Path(f.name).unlink()


class TestGetLogger:
    """Tests for get_logger function."""
    
    def test_get_logger_with_prefix(self):
        """Test getting a logger adds doomsday prefix."""
        logger = get_logger("test")
        assert logger.name == "doomsday.test"
    
    def test_get_logger_already_prefixed(self):
        """Test getting a logger that already has the prefix."""
        logger = get_logger("doomsday.test")
        assert logger.name == "doomsday.test"
