"""
Process management for Doomsday services.

Provides generic process lifecycle management with health checking,
graceful shutdown, and logging integration.
"""

import asyncio
import logging
import signal
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Awaitable

logger = logging.getLogger(__name__)


@dataclass
class ProcessInfo:
    """Information about a managed process."""
    
    name: str
    pid: int
    command: list[str]
    started_at: datetime
    working_dir: Path | None = None
    env: dict[str, str] = field(default_factory=dict)
    
    @property
    def uptime_seconds(self) -> float:
        """Return the process uptime in seconds."""
        return (datetime.now() - self.started_at).total_seconds()


class ProcessManager:
    """
    Manages subprocess lifecycle for Doomsday components.
    
    Features:
    - Start/stop/restart processes by name
    - Health checking with configurable callbacks
    - Graceful shutdown with timeout
    - Process output logging
    """
    
    def __init__(self) -> None:
        self._processes: dict[str, asyncio.subprocess.Process] = {}
        self._process_info: dict[str, ProcessInfo] = {}
        self._health_checks: dict[str, Callable[[], Awaitable[bool]]] = {}
        self._output_tasks: dict[str, asyncio.Task] = {}
        self._shutdown_event = asyncio.Event()
    
    async def start(
        self,
        name: str,
        cmd: list[str],
        env: dict[str, str] | None = None,
        cwd: Path | None = None,
        health_check: Callable[[], Awaitable[bool]] | None = None,
    ) -> ProcessInfo:
        """
        Start a new managed process.
        
        Args:
            name: Unique identifier for the process
            cmd: Command and arguments to run
            env: Additional environment variables (merged with current env)
            cwd: Working directory for the process
            health_check: Optional async function that returns True when healthy
        
        Returns:
            ProcessInfo with details about the started process
        
        Raises:
            ValueError: If a process with this name is already running
        """
        if name in self._processes:
            if self._processes[name].returncode is None:
                raise ValueError(f"Process '{name}' is already running")
            # Previous process has exited, clean up
            await self._cleanup_process(name)
        
        # Build environment
        import os
        full_env = dict(os.environ)
        if env:
            full_env.update(env)
        
        logger.info(f"Starting process '{name}': {' '.join(cmd)}")
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            env=full_env,
            cwd=cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,  # Merge stderr into stdout
        )
        
        self._processes[name] = process
        info = ProcessInfo(
            name=name,
            pid=process.pid,
            command=cmd,
            started_at=datetime.now(),
            working_dir=cwd,
            env=env or {},
        )
        self._process_info[name] = info
        
        if health_check:
            self._health_checks[name] = health_check
        
        # Start output logging task
        self._output_tasks[name] = asyncio.create_task(
            self._log_output(name, process)
        )
        
        logger.info(f"Process '{name}' started with PID {process.pid}")
        return info
    
    async def stop(self, name: str, timeout: float = 5.0) -> bool:
        """
        Stop a managed process gracefully.
        
        Sends SIGTERM, waits for timeout, then SIGKILL if needed.
        
        Args:
            name: Name of the process to stop
            timeout: Seconds to wait for graceful shutdown
        
        Returns:
            True if process stopped gracefully, False if killed
        """
        if name not in self._processes:
            logger.warning(f"Process '{name}' not found")
            return True
        
        process = self._processes[name]
        
        if process.returncode is not None:
            # Already exited
            await self._cleanup_process(name)
            return True
        
        logger.info(f"Stopping process '{name}' (PID {process.pid})")
        
        # Send SIGTERM for graceful shutdown
        process.terminate()
        
        try:
            await asyncio.wait_for(process.wait(), timeout=timeout)
            logger.info(f"Process '{name}' stopped gracefully")
            graceful = True
        except asyncio.TimeoutError:
            logger.warning(f"Process '{name}' didn't stop gracefully, killing")
            process.kill()
            await process.wait()
            graceful = False
        
        await self._cleanup_process(name)
        return graceful
    
    async def stop_all(self, timeout: float = 5.0) -> None:
        """
        Stop all managed processes.
        
        Stops processes in reverse order of how they were started.
        """
        logger.info("Stopping all managed processes")
        self._shutdown_event.set()
        
        # Stop in reverse order
        names = list(self._processes.keys())
        for name in reversed(names):
            await self.stop(name, timeout=timeout)
    
    async def restart(self, name: str, timeout: float = 5.0) -> ProcessInfo | None:
        """
        Restart a managed process.
        
        Returns:
            ProcessInfo if restart successful, None if failed
        """
        if name not in self._process_info:
            logger.error(f"Cannot restart '{name}': no process info available")
            return None
        
        info = self._process_info[name]
        health_check = self._health_checks.get(name)
        
        await self.stop(name, timeout=timeout)
        
        return await self.start(
            name=name,
            cmd=info.command,
            env=info.env if info.env else None,
            cwd=info.working_dir,
            health_check=health_check,
        )
    
    async def health_check(self, name: str) -> bool:
        """
        Check if a process is healthy.
        
        Uses the custom health check if provided, otherwise checks if running.
        """
        if name not in self._processes:
            return False
        
        process = self._processes[name]
        if process.returncode is not None:
            return False
        
        if name in self._health_checks:
            try:
                return await self._health_checks[name]()
            except Exception as e:
                logger.debug(f"Health check for '{name}' failed: {e}")
                return False
        
        # Default: just check if process is running
        return True
    
    async def wait_healthy(
        self,
        name: str,
        timeout: float = 60.0,
        poll_interval: float = 0.5,
    ) -> bool:
        """
        Wait for a process to become healthy.
        
        Args:
            name: Name of the process
            timeout: Maximum seconds to wait
            poll_interval: Seconds between health check attempts
        
        Returns:
            True if healthy within timeout, False otherwise
        """
        start = asyncio.get_event_loop().time()
        
        while asyncio.get_event_loop().time() - start < timeout:
            if self._shutdown_event.is_set():
                return False
            
            if await self.health_check(name):
                return True
            
            await asyncio.sleep(poll_interval)
        
        return False
    
    def get_process(self, name: str) -> ProcessInfo | None:
        """Get information about a managed process."""
        return self._process_info.get(name)
    
    def is_running(self, name: str) -> bool:
        """Check if a process is currently running."""
        if name not in self._processes:
            return False
        return self._processes[name].returncode is None
    
    def list_processes(self) -> list[ProcessInfo]:
        """List all managed processes."""
        return list(self._process_info.values())
    
    async def _cleanup_process(self, name: str) -> None:
        """Clean up resources for a stopped process."""
        if name in self._output_tasks:
            self._output_tasks[name].cancel()
            try:
                await self._output_tasks[name]
            except asyncio.CancelledError:
                pass
            del self._output_tasks[name]
        
        if name in self._processes:
            del self._processes[name]
        
        if name in self._health_checks:
            del self._health_checks[name]
        
        # Keep process_info for potential restart
    
    async def _log_output(
        self,
        name: str,
        process: asyncio.subprocess.Process,
    ) -> None:
        """Log output from a process."""
        if process.stdout is None:
            return
        
        process_logger = logging.getLogger(f"doomsday.process.{name}")
        
        try:
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                
                text = line.decode("utf-8", errors="replace").rstrip()
                if text:
                    process_logger.info(text)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Error reading output from '{name}': {e}")


class SignalHandler:
    """
    Handle Unix signals for graceful shutdown.
    """
    
    def __init__(self, process_manager: ProcessManager) -> None:
        self._process_manager = process_manager
        self._shutdown_requested = False
        self._original_handlers: dict[signal.Signals, signal.Handlers] = {}
    
    def install(self) -> None:
        """Install signal handlers for SIGTERM and SIGINT."""
        loop = asyncio.get_event_loop()
        
        for sig in (signal.SIGTERM, signal.SIGINT):
            self._original_handlers[sig] = signal.getsignal(sig)
            loop.add_signal_handler(sig, self._handle_signal, sig)
        
        logger.debug("Signal handlers installed")
    
    def uninstall(self) -> None:
        """Restore original signal handlers."""
        loop = asyncio.get_event_loop()
        
        for sig, handler in self._original_handlers.items():
            loop.remove_signal_handler(sig)
            signal.signal(sig, handler)
        
        self._original_handlers.clear()
        logger.debug("Signal handlers uninstalled")
    
    def _handle_signal(self, sig: signal.Signals) -> None:
        """Handle a shutdown signal."""
        if self._shutdown_requested:
            logger.warning("Shutdown already in progress, forcing exit")
            raise SystemExit(1)
        
        self._shutdown_requested = True
        sig_name = signal.Signals(sig).name
        logger.info(f"Received {sig_name}, initiating graceful shutdown")
        
        # Schedule the shutdown
        asyncio.create_task(self._shutdown())
    
    async def _shutdown(self) -> None:
        """Perform graceful shutdown."""
        await self._process_manager.stop_all()
