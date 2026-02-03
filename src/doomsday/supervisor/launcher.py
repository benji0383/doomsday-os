"""
Main supervisor for Doomsday services.

Coordinates all Doomsday processes: Ollama, Kiwix, and the FastAPI runtime.
"""

import asyncio
import json
import logging
import os
import sys
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path

from doomsday.supervisor.process import ProcessManager, SignalHandler
from doomsday.supervisor.ollama import OllamaManager
from doomsday.supervisor.kiwix import KiwixServerManager
from doomsday.supervisor.logging import LogConfig, LogLevel, setup_logging

logger = logging.getLogger(__name__)


@dataclass
class SupervisorConfig:
    """Configuration for the Doomsday supervisor."""

    # Data directory containing models/ and zim/
    data_dir: Path

    # Binary paths (can be auto-detected from DOOMSDAY_ROOT)
    ollama_binary: Path | None = None
    kiwix_serve_binary: Path | None = None
    kiwix_manage_binary: Path | None = None
    tui_binary: Path | None = None

    # Server ports
    api_port: int = 8000
    ollama_port: int = 11434
    kiwix_port: int = 8080

    # Server hosts
    api_host: str = "127.0.0.1"
    ollama_host: str = "127.0.0.1"
    kiwix_host: str = "127.0.0.1"

    # UI mode
    web_mode: bool = False
    headless: bool = False  # API only, no UI

    # Startup options
    skip_ollama: bool = False
    skip_kiwix: bool = False

    # Logging options
    log_level: LogLevel = LogLevel.INFO
    log_config: LogConfig | None = None
    log_file: Path | None = None

    def __post_init__(self) -> None:
        """Auto-detect binary paths if not specified."""
        doomsday_root = os.environ.get("DOOMSDAY_ROOT")

        if doomsday_root:
            # Running from fat binary - use embedded binaries
            root = Path(doomsday_root)
            bin_dir = root / "bin"

            if self.ollama_binary is None:
                self.ollama_binary = bin_dir / "ollama"

            if self.kiwix_serve_binary is None:
                self.kiwix_serve_binary = bin_dir / "kiwix-serve"

            if self.kiwix_manage_binary is None:
                self.kiwix_manage_binary = bin_dir / "kiwix-manage"

            if self.tui_binary is None:
                self.tui_binary = bin_dir / "doomsday-tui"
        else:
            # Running in development mode - auto-detect from component cache
            self._detect_from_component_cache()

        # Set up default log config if not provided
        if self.log_config is None:
            self.log_config = LogConfig(level=self.log_level)

    def _detect_from_component_cache(self) -> None:
        """
        Auto-detect binary paths from the component download cache.

        This is used in development mode when not running from the fat binary.
        Components are downloaded by `doomsday download-components` to
        ~/.cache/doomsday/downloads/extracted/
        """
        import platform as plat

        cache_dir = Path.home() / ".cache" / "doomsday" / "downloads" / "extracted"
        if not cache_dir.exists():
            return

        # Determine platform suffix for kiwix
        machine = plat.machine().lower()
        if machine in ("x86_64", "amd64"):
            kiwix_arch = "x86_64"
        elif machine in ("aarch64", "arm64"):
            kiwix_arch = "aarch64"
        else:
            kiwix_arch = machine

        # Find Ollama binary (search for any version)
        if self.ollama_binary is None:
            ollama_dir = cache_dir / "ollama"
            if ollama_dir.exists():
                for version_dir in sorted(ollama_dir.iterdir(), reverse=True):
                    ollama_bin = version_dir / "bin" / "ollama"
                    if ollama_bin.exists():
                        self.ollama_binary = ollama_bin
                        break

        # Find Kiwix binaries (search for any version)
        if self.kiwix_serve_binary is None or self.kiwix_manage_binary is None:
            kiwix_dir = cache_dir / "kiwix"
            if kiwix_dir.exists():
                for version_dir in sorted(kiwix_dir.iterdir(), reverse=True):
                    # Look for the kiwix-tools subdirectory
                    for subdir in version_dir.iterdir():
                        if subdir.is_dir() and subdir.name.startswith("kiwix-tools"):
                            serve_bin = subdir / "kiwix-serve"
                            manage_bin = subdir / "kiwix-manage"
                            if serve_bin.exists() and self.kiwix_serve_binary is None:
                                self.kiwix_serve_binary = serve_bin
                            if manage_bin.exists() and self.kiwix_manage_binary is None:
                                self.kiwix_manage_binary = manage_bin
                            if self.kiwix_serve_binary and self.kiwix_manage_binary:
                                break
                    if self.kiwix_serve_binary and self.kiwix_manage_binary:
                        break

        # Find TUI binary
        # First check the component cache, then fall back to local development build
        if self.tui_binary is None:
            tui_dir = cache_dir / "tui"
            if tui_dir.exists():
                for version_dir in sorted(tui_dir.iterdir(), reverse=True):
                    tui_bin = version_dir / "doomsday-tui"
                    if tui_bin.exists():
                        self.tui_binary = tui_bin
                        break

            # Fall back to local development build
            if self.tui_binary is None:
                # Check relative to current file (src/doomsday/supervisor/launcher.py)
                # Go up to project root and look in tui/target/release/
                project_root = Path(__file__).parent.parent.parent.parent
                local_tui = project_root / "tui" / "target" / "release" / "doomsday-tui"
                if local_tui.exists():
                    self.tui_binary = local_tui


class Supervisor:
    """
    Main supervisor that coordinates all Doomsday services.

    Manages the lifecycle of:
    - Ollama LLM server
    - Kiwix knowledge server
    - FastAPI agent runtime
    - TUI or Web UI
    """

    def __init__(self, config: SupervisorConfig) -> None:
        """
        Initialize the supervisor.

        Args:
            config: Supervisor configuration
        """
        self.config = config
        self.process_manager = ProcessManager()
        self.signal_handler = SignalHandler(self.process_manager)

        # Set up logging
        if config.log_config:
            setup_logging(config.log_config)

        # Service managers
        self._ollama: OllamaManager | None = None
        self._kiwix: KiwixServerManager | None = None

        # State
        self._running = False
        self._api_task: asyncio.Task | None = None

    @property
    def is_running(self) -> bool:
        """Check if the supervisor is running."""
        return self._running

    async def start(self) -> None:
        """
        Start all Doomsday services.

        Order:
        1. Validate data directory
        2. Start Kiwix server
        3. Start Ollama server
        4. Wait for services to be healthy
        5. Start FastAPI server
        6. Launch UI (TUI or web browser)
        """
        logger.info("Starting Doomsday supervisor")

        # Install signal handlers
        self.signal_handler.install()

        try:
            # Validate data directory
            await self._validate_data_dir()

            # Start services
            if not self.config.skip_kiwix:
                await self._start_kiwix()

            if not self.config.skip_ollama:
                await self._start_ollama()

            # Wait for services to be healthy
            await self._wait_for_services()

            # Start API server
            await self._start_api()

            # Launch UI
            if not self.config.headless:
                await self._launch_ui()

            self._running = True
            logger.info("Doomsday supervisor started successfully")

            # Keep running until shutdown
            await self._run_until_shutdown()

        except Exception as e:
            logger.error(f"Failed to start supervisor: {e}")
            await self.shutdown()
            raise

    async def shutdown(self) -> None:
        """Gracefully shut down all services."""
        logger.info("Shutting down Doomsday supervisor")
        self._running = False

        # Cancel API task
        if self._api_task and not self._api_task.done():
            self._api_task.cancel()
            try:
                await self._api_task
            except asyncio.CancelledError:
                pass

        # Stop all processes
        await self.process_manager.stop_all()

        # Uninstall signal handlers
        self.signal_handler.uninstall()

        logger.info("Doomsday supervisor shutdown complete")

    async def _validate_data_dir(self) -> None:
        """Validate the data directory structure."""
        data_dir = self.config.data_dir

        if not data_dir.exists():
            raise FileNotFoundError(f"Data directory not found: {data_dir}")

        # Check for required subdirectories
        models_dir = data_dir / "models"
        zim_dir = data_dir / "zim"

        if not self.config.skip_ollama and not models_dir.exists():
            logger.warning(f"Models directory not found: {models_dir}")
            # Create it - Ollama can function without pre-loaded models
            models_dir.mkdir(parents=True, exist_ok=True)

        if not self.config.skip_kiwix and not zim_dir.exists():
            raise FileNotFoundError(
                f"ZIM directory not found: {zim_dir}. "
                "Please add ZIM files to enable knowledge search."
            )

        logger.info(f"Data directory validated: {data_dir}")

    def _get_models_from_manifest(self) -> tuple[str | None, list[str]]:
        """
        Read the manifest.json from the data directory to get model info.

        Returns:
            A tuple of (default_model_id, list_of_all_model_ids).
            If manifest doesn't exist or has no models, returns (None, []).
        """
        manifest_path = self.config.data_dir / "manifest.json"

        # Use absolute path to avoid working directory issues
        manifest_path = manifest_path.resolve()

        logger.info(f"Looking for manifest at: {manifest_path}")
        logger.info(f"Data directory: {self.config.data_dir.resolve()}")

        if not manifest_path.exists():
            logger.warning(f"No manifest.json found at {manifest_path}")
            logger.warning(
                f"Directory contents: {list(self.config.data_dir.iterdir()) if self.config.data_dir.exists() else 'DIR NOT FOUND'}"
            )
            return None, []

        try:
            manifest_text = manifest_path.read_text()
            logger.debug(f"Manifest content length: {len(manifest_text)} bytes")

            manifest_data = json.loads(manifest_text)
            models = manifest_data.get("models", [])

            logger.info(f"Manifest parsed, found {len(models)} model entries")

            if not models:
                logger.warning("Manifest exists but has no models")
                return None, []

            # Get all model IDs
            model_ids = [m.get("id") for m in models if m.get("id")]

            # Find the default model
            default_model = None
            for model in models:
                if model.get("default", False):
                    default_model = model.get("id")
                    logger.info(f"Found default model in manifest: {default_model}")
                    break

            # If no explicit default, use the first model
            if not default_model and model_ids:
                default_model = model_ids[0]
                logger.info(f"No default flag set, using first model: {default_model}")

            logger.info(f"Found {len(model_ids)} models in manifest, default: {default_model}")
            return default_model, model_ids

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse manifest JSON: {e}")
            return None, []
        except Exception as e:
            logger.error(f"Failed to read manifest: {e}", exc_info=True)
            return None, []

    async def _start_kiwix(self) -> None:
        """Start the Kiwix server."""
        if self.config.kiwix_serve_binary is None:
            raise ValueError("kiwix-serve binary path not configured")

        if self.config.kiwix_manage_binary is None:
            raise ValueError("kiwix-manage binary path not configured")

        self._kiwix = KiwixServerManager(
            serve_binary=self.config.kiwix_serve_binary,
            manage_binary=self.config.kiwix_manage_binary,
            zim_dir=self.config.data_dir / "zim",
            process_manager=self.process_manager,
            host=self.config.kiwix_host,
            port=self.config.kiwix_port,
        )

        await self._kiwix.start()
        logger.info(f"Kiwix server starting on port {self.config.kiwix_port}")

    async def _start_ollama(self) -> None:
        """Start the Ollama server."""
        if self.config.ollama_binary is None:
            raise ValueError("Ollama binary path not configured")

        self._ollama = OllamaManager(
            binary=self.config.ollama_binary,
            models_dir=self.config.data_dir / "models",
            process_manager=self.process_manager,
            host=self.config.ollama_host,
            port=self.config.ollama_port,
        )

        await self._ollama.start()
        logger.info(f"Ollama server starting on port {self.config.ollama_port}")

    async def _wait_for_services(self) -> None:
        """Wait for all services to become healthy."""
        logger.info("Waiting for services to become healthy...")

        tasks = []

        if self._kiwix:
            tasks.append(("Kiwix", self._kiwix.wait_ready(timeout=30.0)))

        if self._ollama:
            tasks.append(("Ollama", self._ollama.wait_ready(timeout=60.0)))

        for name, task in tasks:
            ready = await task
            if not ready:
                raise RuntimeError(f"{name} server failed to start")
            logger.info(f"{name} server is ready")

    async def _start_api(self) -> None:
        """Start the FastAPI server."""
        logger.info(f"Starting API server on port {self.config.api_port}")

        import os
        import uvicorn

        # Set environment variables for the runtime
        os.environ["OLLAMA_HOST"] = f"http://{self.config.ollama_host}:{self.config.ollama_port}"
        os.environ["KIWIX_URL"] = f"http://{self.config.kiwix_host}:{self.config.kiwix_port}"

        # Read manifest to get model info
        logger.info("Reading model info from manifest...")
        default_model, available_models = self._get_models_from_manifest()

        if default_model:
            os.environ["OLLAMA_MODEL"] = default_model
            logger.info(f"Set OLLAMA_MODEL={default_model}")
        else:
            logger.warning(
                "No default model found in manifest - API will auto-discover from Ollama"
            )

        if available_models:
            os.environ["AVAILABLE_MODELS"] = ",".join(available_models)
            logger.info(f"Set AVAILABLE_MODELS={','.join(available_models)}")
        else:
            logger.warning("No models found in manifest - API will auto-discover from Ollama")

        # Configure uvicorn
        config = uvicorn.Config(
            "doomsday.runtime.api:app",
            host=self.config.api_host,
            port=self.config.api_port,
            log_level="info",
            access_log=False,  # Reduce noise
        )

        server = uvicorn.Server(config)

        # Run server in background
        self._api_task = asyncio.create_task(server.serve())

        # Wait briefly to ensure it starts
        await asyncio.sleep(0.5)

        logger.info(f"API server running at http://{self.config.api_host}:{self.config.api_port}")

    async def _launch_ui(self) -> None:
        """Launch the user interface (TUI or web browser)."""
        if self.config.web_mode:
            await self._launch_web_ui()
        elif sys.stdout.isatty():
            await self._launch_tui()
        else:
            logger.info("No TTY detected and web mode not enabled. Running headless.")

    async def _launch_web_ui(self) -> None:
        """Open the web UI in a browser."""
        url = f"http://{self.config.api_host}:{self.config.api_port}"
        logger.info(f"Opening web UI at {url}")

        # Try to open browser
        try:
            webbrowser.open(url)
        except Exception as e:
            logger.warning(f"Could not open browser: {e}")
            logger.info(f"Please open {url} in your browser")

    async def _launch_tui(self) -> None:
        """Launch the TUI client."""
        if self.config.tui_binary is None:
            logger.warning("TUI binary not configured, skipping TUI launch")
            return

        if not self.config.tui_binary.exists():
            logger.warning(f"TUI binary not found: {self.config.tui_binary}")
            return

        api_url = f"http://{self.config.api_host}:{self.config.api_port}"

        await self.process_manager.start(
            name="tui",
            cmd=[
                str(self.config.tui_binary),
                "--api-url",
                api_url,
            ],
        )

        logger.info("TUI launched")

    async def _run_until_shutdown(self) -> None:
        """Run until a shutdown signal is received."""
        try:
            # Wait for processes to exit
            while self._running:
                # Check if any critical processes have died
                if not self.config.skip_ollama and not self.process_manager.is_running("ollama"):
                    logger.error("Ollama process died unexpectedly")
                    break

                if not self.config.skip_kiwix and not self.process_manager.is_running("kiwix"):
                    logger.error("Kiwix process died unexpectedly")
                    break

                await asyncio.sleep(1.0)

        except asyncio.CancelledError:
            logger.info("Supervisor cancelled")

        finally:
            await self.shutdown()


async def run_supervisor(
    data_dir: Path,
    web: bool = False,
    headless: bool = False,
    api_port: int = 8000,
    ollama_binary: Path | None = None,
    kiwix_serve_binary: Path | None = None,
    kiwix_manage_binary: Path | None = None,
) -> None:
    """
    Convenience function to run the supervisor.

    Args:
        data_dir: Path to the data directory
        web: Whether to launch web UI instead of TUI
        headless: Whether to run without any UI
        api_port: Port for the API server
        ollama_binary: Path to ollama binary (auto-detected if None)
        kiwix_serve_binary: Path to kiwix-serve (auto-detected if None)
        kiwix_manage_binary: Path to kiwix-manage (auto-detected if None)
    """
    config = SupervisorConfig(
        data_dir=data_dir,
        web_mode=web,
        headless=headless,
        api_port=api_port,
        ollama_binary=ollama_binary,
        kiwix_serve_binary=kiwix_serve_binary,
        kiwix_manage_binary=kiwix_manage_binary,
    )

    supervisor = Supervisor(config)
    await supervisor.start()
