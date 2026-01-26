"""
Logging configuration for Doomsday supervisor.

Provides unified logging for all Doomsday processes with:
- Configurable log levels
- Rich console output with colored process names
- Optional file logging with rotation
- Unified log stream from subprocesses
"""

import asyncio
import logging
import sys
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import TextIO

from rich.console import Console
from rich.logging import RichHandler
from rich.text import Text


class LogLevel(str, Enum):
    """Log levels for Doomsday logging."""
    
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


# Process name to color mapping for visual distinction
PROCESS_COLORS = {
    "doomsday": "bold cyan",
    "supervisor": "bold cyan",
    "ollama": "bold green",
    "kiwix": "bold magenta",
    "api": "bold yellow",
    "tui": "bold blue",
}


@dataclass
class LogConfig:
    """Configuration for Doomsday logging."""
    
    level: LogLevel = LogLevel.INFO
    
    # Console logging
    console_enabled: bool = True
    console_rich: bool = True  # Use Rich for colored output
    
    # File logging
    file_enabled: bool = False
    file_path: Path | None = None
    file_max_bytes: int = 10 * 1024 * 1024  # 10 MB
    file_backup_count: int = 3
    
    # Process-specific files
    separate_process_logs: bool = False
    process_log_dir: Path | None = None


class ProcessLogHandler(logging.Handler):
    """
    Custom log handler that tracks which process emitted each log message.
    
    Used with Rich to color-code log messages by source process.
    """
    
    def __init__(
        self,
        console: Console | None = None,
        level: int = logging.NOTSET,
    ) -> None:
        super().__init__(level)
        self.console = console or Console()
    
    def emit(self, record: logging.LogRecord) -> None:
        """Emit a log record with process name coloring."""
        try:
            # Extract process name from logger name (e.g., "doomsday.supervisor.ollama")
            process_name = self._get_process_name(record.name)
            color = PROCESS_COLORS.get(process_name, "white")
            
            # Format the message
            level_color = {
                logging.DEBUG: "dim",
                logging.INFO: "white",
                logging.WARNING: "yellow",
                logging.ERROR: "red",
                logging.CRITICAL: "bold red",
            }.get(record.levelno, "white")
            
            # Build the log line
            timestamp = datetime.now().strftime("%H:%M:%S")
            
            text = Text()
            text.append(f"{timestamp} ", style="dim")
            text.append(f"[{process_name:>10}] ", style=color)
            text.append(record.getMessage(), style=level_color)
            
            self.console.print(text, highlight=False)
            
        except Exception:
            self.handleError(record)
    
    def _get_process_name(self, logger_name: str) -> str:
        """Extract process name from logger hierarchy."""
        parts = logger_name.split(".")
        
        # Map known logger names to process names
        if "ollama" in parts:
            return "ollama"
        elif "kiwix" in parts:
            return "kiwix"
        elif "api" in parts or "runtime" in parts:
            return "api"
        elif "tui" in parts:
            return "tui"
        elif "launcher" in parts or "supervisor" in parts:
            return "supervisor"
        
        return "doomsday"


class ProcessLogRouter:
    """
    Routes log lines from subprocess output to appropriate loggers.
    
    Each subprocess (ollama, kiwix, etc.) gets its own logger with 
    process-specific formatting.
    """
    
    def __init__(self, config: LogConfig) -> None:
        self.config = config
        self._file_handlers: dict[str, logging.FileHandler] = {}
    
    def get_logger(self, process_name: str) -> logging.Logger:
        """
        Get a logger for a specific process.
        
        Args:
            process_name: Name of the process (e.g., "ollama", "kiwix")
        
        Returns:
            Configured logger for the process
        """
        logger = logging.getLogger(f"doomsday.process.{process_name}")
        
        # Add file handler if configured
        if self.config.separate_process_logs and self.config.process_log_dir:
            if process_name not in self._file_handlers:
                self._setup_process_file_handler(logger, process_name)
        
        return logger
    
    def _setup_process_file_handler(
        self,
        logger: logging.Logger,
        process_name: str,
    ) -> None:
        """Set up a file handler for a specific process."""
        if self.config.process_log_dir is None:
            return
        
        log_dir = self.config.process_log_dir
        log_dir.mkdir(parents=True, exist_ok=True)
        
        log_file = log_dir / f"{process_name}.log"
        
        from logging.handlers import RotatingFileHandler
        
        handler = RotatingFileHandler(
            log_file,
            maxBytes=self.config.file_max_bytes,
            backupCount=self.config.file_backup_count,
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        )
        
        logger.addHandler(handler)
        self._file_handlers[process_name] = handler
    
    async def stream_process_output(
        self,
        process_name: str,
        stream: asyncio.StreamReader,
    ) -> None:
        """
        Stream output from a subprocess to the appropriate logger.
        
        Args:
            process_name: Name of the process
            stream: The stdout/stderr stream from the subprocess
        """
        logger = self.get_logger(process_name)
        
        while True:
            try:
                line = await stream.readline()
                if not line:
                    break
                
                # Decode and strip
                text = line.decode("utf-8", errors="replace").rstrip()
                if text:
                    # Determine log level from content (heuristic)
                    level = self._detect_log_level(text)
                    logger.log(level, text)
                    
            except Exception as e:
                logger.debug(f"Error reading process output: {e}")
                break
    
    def _detect_log_level(self, text: str) -> int:
        """Detect log level from log message content (heuristic)."""
        lower = text.lower()
        
        if "error" in lower or "fatal" in lower or "panic" in lower:
            return logging.ERROR
        elif "warn" in lower:
            return logging.WARNING
        elif "debug" in lower or "trace" in lower:
            return logging.DEBUG
        
        return logging.INFO
    
    def close(self) -> None:
        """Close all file handlers."""
        for handler in self._file_handlers.values():
            handler.close()
        self._file_handlers.clear()


def setup_logging(config: LogConfig | None = None) -> None:
    """
    Set up Doomsday logging configuration.
    
    Should be called once at startup before any logging is done.
    
    Args:
        config: Logging configuration (uses defaults if None)
    """
    if config is None:
        config = LogConfig()
    
    # Get the root doomsday logger
    root_logger = logging.getLogger("doomsday")
    root_logger.setLevel(getattr(logging, config.level.value.upper()))
    
    # Remove any existing handlers
    root_logger.handlers.clear()
    
    # Console handler
    if config.console_enabled:
        if config.console_rich:
            # Use our custom process-aware handler
            console = Console(stderr=True)
            handler = ProcessLogHandler(console)
        else:
            # Plain text handler
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s [%(name)s] %(levelname)s: %(message)s",
                    datefmt="%H:%M:%S",
                )
            )
        
        root_logger.addHandler(handler)
    
    # File handler
    if config.file_enabled and config.file_path:
        from logging.handlers import RotatingFileHandler
        
        config.file_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = RotatingFileHandler(
            config.file_path,
            maxBytes=config.file_max_bytes,
            backupCount=config.file_backup_count,
        )
        file_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(name)s] %(levelname)s: %(message)s"
            )
        )
        
        root_logger.addHandler(file_handler)
    
    # Don't propagate to root logger
    root_logger.propagate = False
    
    # Also configure uvicorn to be quieter
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger within the doomsday namespace.
    
    Args:
        name: Logger name (will be prefixed with "doomsday.")
    
    Returns:
        Configured logger
    """
    if name.startswith("doomsday."):
        return logging.getLogger(name)
    return logging.getLogger(f"doomsday.{name}")
