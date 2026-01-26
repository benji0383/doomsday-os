"""
Fat binary builder for Doomsday.

Creates the self-extracting fat binary by:
1. Downloading/collecting all components
2. Creating a staging directory with proper layout
3. Creating a compressed tar archive
4. Assembling the final binary (launcher + archive + trailer)
"""

import asyncio
import logging
import os
import shutil
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from doomsday.bundle.manifest import (
    BundleManifest,
    PythonComponent,
    BinaryComponent,
    WebUIComponent,
    AgentComponent,
)

logger = logging.getLogger(__name__)


# Archive marker used by the launcher to find embedded content
ARCHIVE_MARKER = b"__DOOMSDAY_ARCHIVE__"


class BundleBuilder:
    """
    Builds the Doomsday fat binary.
    
    The fat binary structure:
    ┌─────────────────────────────────────────┐
    │  Rust launcher stub (~1MB)              │
    ├─────────────────────────────────────────┤
    │  Embedded archive (zstd compressed)     │
    │  ├── python/                            │
    │  ├── bin/                               │
    │  ├── app/doomsday/                      │
    │  ├── webui/                             │
    │  └── agents/                            │
    ├─────────────────────────────────────────┤
    │  Trailer (32 bytes)                     │
    │  ├── archive_offset (8 bytes, u64 LE)  │
    │  ├── archive_size (8 bytes, u64 LE)    │
    │  └── marker (16 bytes)                 │
    └─────────────────────────────────────────┘
    """
    
    def __init__(
        self,
        output_dir: Path,
        cache_dir: Path | None = None,
        version: str = "0.1.0",
    ) -> None:
        """
        Initialize the bundle builder.
        
        Args:
            output_dir: Directory for output files (fat binary, intermediate files)
            cache_dir: Directory for caching downloaded components
            version: Version string for the bundle
        """
        self.output_dir = output_dir
        self.cache_dir = cache_dir or Path.home() / ".cache" / "doomsday" / "downloads"
        self.version = version
        
        # Paths set during build
        self._staging_dir: Path | None = None
        self._manifest: BundleManifest | None = None
        
        # Progress callback
        self._progress_callback: Callable[[str, float], None] | None = None
    
    def set_progress_callback(
        self,
        callback: Callable[[str, float], None]
    ) -> None:
        """
        Set a callback for progress updates.
        
        Args:
            callback: Function(stage: str, progress: float) where progress is 0.0-1.0
        """
        self._progress_callback = callback
    
    def _report_progress(self, stage: str, progress: float) -> None:
        """Report progress to callback if set."""
        if self._progress_callback:
            self._progress_callback(stage, progress)
        logger.info(f"[{progress*100:.0f}%] {stage}")
    
    async def build(
        self,
        python_dir: Path | None = None,
        ollama_binary: Path | None = None,
        kiwix_serve_binary: Path | None = None,
        kiwix_manage_binary: Path | None = None,
        tui_binary: Path | None = None,
        webui_dir: Path | None = None,
        agents_dir: Path | None = None,
        launcher_binary: Path | None = None,
        skip_webui: bool = False,
        skip_tui: bool = False,
    ) -> Path:
        """
        Build the fat binary.
        
        Args:
            python_dir: Path to python-build-standalone extracted directory
            ollama_binary: Path to ollama binary
            kiwix_serve_binary: Path to kiwix-serve binary
            kiwix_manage_binary: Path to kiwix-manage binary
            tui_binary: Path to doomsday-tui binary
            webui_dir: Path to built webui directory
            agents_dir: Path to agents configuration directory
            launcher_binary: Path to pre-built launcher (or will build from source)
            skip_webui: Skip bundling web UI
            skip_tui: Skip bundling TUI
        
        Returns:
            Path to the created fat binary
        """
        self._report_progress("Initializing build", 0.0)
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Create temporary staging directory
        with tempfile.TemporaryDirectory(prefix="doomsday-build-") as tmpdir:
            self._staging_dir = Path(tmpdir) / "staging"
            self._staging_dir.mkdir()
            
            self._manifest = BundleManifest(
                version=self.version,
                created=datetime.now(timezone.utc),
            )
            
            # Stage components
            self._report_progress("Staging Python runtime", 0.1)
            if python_dir:
                await self._stage_python(python_dir)
            
            self._report_progress("Staging binaries", 0.3)
            await self._stage_binaries(
                ollama=ollama_binary,
                kiwix_serve=kiwix_serve_binary,
                kiwix_manage=kiwix_manage_binary,
                tui=tui_binary if not skip_tui else None,
            )
            
            self._report_progress("Staging application code", 0.5)
            await self._stage_app()
            
            if not skip_webui and webui_dir:
                self._report_progress("Staging Web UI", 0.6)
                await self._stage_webui(webui_dir)
            
            self._report_progress("Staging agents", 0.7)
            await self._stage_agents(agents_dir)
            
            # Write manifest
            self._report_progress("Writing manifest", 0.75)
            manifest_path = self._staging_dir / "manifest.json"
            self._manifest.save(manifest_path)
            
            # Create archive
            self._report_progress("Creating archive", 0.8)
            archive_path = await self._create_archive()
            
            # Assemble final binary
            self._report_progress("Assembling fat binary", 0.9)
            output_path = await self._assemble_binary(archive_path, launcher_binary)
            
            self._report_progress("Build complete", 1.0)
            logger.info(f"Fat binary created: {output_path}")
            
            return output_path
    
    async def _stage_python(self, python_dir: Path) -> None:
        """Stage the Python runtime."""
        dest = self._staging_dir / "python"
        logger.info(f"Staging Python from {python_dir}")
        
        # Copy Python installation
        shutil.copytree(python_dir, dest, symlinks=True)
        
        # Install pip packages into site-packages
        await self._install_pip_packages(dest)
        
        # Calculate size and checksum
        size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
        checksum = await self._calculate_dir_checksum(dest)
        
        # Determine Python version from the binary
        python_bin = dest / "bin" / "python3"
        if python_bin.exists():
            result = subprocess.run(
                [str(python_bin), "--version"],
                capture_output=True,
                text=True,
            )
            version = result.stdout.strip().split()[-1]  # "Python 3.12.8" -> "3.12.8"
        else:
            version = "unknown"
        
        self._manifest.python = PythonComponent(
            name="Python Standalone",
            version=version,
            python_version=version,
            path="python",
            size_bytes=size,
            blake3=checksum,
            installed_packages=self._get_installed_packages(),
        )
    
    async def _install_pip_packages(self, python_dir: Path) -> None:
        """Install required pip packages into the Python environment."""
        python_bin = python_dir / "bin" / "python3"
        
        packages = [
            "fastapi",
            "uvicorn",
            "httpx",
            "pydantic",
            "rich",
            "aiosqlite",
            "ollama",
            "tomli",
            "typer",
            "pyyaml",
        ]
        
        logger.info(f"Installing pip packages: {', '.join(packages)}")
        
        # Use pip to install packages
        proc = await asyncio.create_subprocess_exec(
            str(python_bin), "-m", "pip", "install",
            "--quiet",
            "--disable-pip-version-check",
            *packages,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to install pip packages: {stderr.decode()}")
    
    def _get_installed_packages(self) -> list[str]:
        """Get list of packages that should be installed."""
        return [
            "fastapi",
            "uvicorn",
            "httpx",
            "pydantic",
            "rich",
            "aiosqlite",
            "ollama",
            "tomli",
            "typer",
            "pyyaml",
        ]
    
    async def _stage_binaries(
        self,
        ollama: Path | None,
        kiwix_serve: Path | None,
        kiwix_manage: Path | None,
        tui: Path | None,
    ) -> None:
        """Stage native binaries."""
        bin_dir = self._staging_dir / "bin"
        bin_dir.mkdir()
        
        binaries = [
            (ollama, "ollama", "ollama"),
            (kiwix_serve, "kiwix-serve", "kiwix-serve"),
            (kiwix_manage, "kiwix-manage", "kiwix-manage"),
            (tui, "doomsday-tui", "tui"),
        ]
        
        for src, name, binary_type in binaries:
            if src is None:
                logger.warning(f"Skipping {name}: not provided")
                continue
            
            if not src.exists():
                logger.warning(f"Skipping {name}: {src} does not exist")
                continue
            
            dest = bin_dir / name
            logger.info(f"Staging {name} from {src}")
            shutil.copy2(src, dest)
            
            # Ensure executable
            dest.chmod(0o755)
            
            # Get version if possible
            version = await self._get_binary_version(dest, binary_type)
            
            # Calculate checksum
            checksum = await self._calculate_file_checksum(dest)
            
            self._manifest.binaries.append(BinaryComponent(
                name=name,
                version=version,
                binary_name=name,
                binary_type=binary_type,
                path=f"bin/{name}",
                size_bytes=dest.stat().st_size,
                blake3=checksum,
            ))
    
    async def _get_binary_version(self, binary: Path, binary_type: str) -> str:
        """Try to get version from a binary."""
        try:
            if binary_type == "ollama":
                proc = await asyncio.create_subprocess_exec(
                    str(binary), "--version",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await proc.communicate()
                # "ollama version 0.5.0" -> "0.5.0"
                return stdout.decode().strip().split()[-1]
            
            elif binary_type in ("kiwix-serve", "kiwix-manage"):
                proc = await asyncio.create_subprocess_exec(
                    str(binary), "--version",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await proc.communicate()
                # Parse version from output
                for line in stdout.decode().split("\n"):
                    if "kiwix" in line.lower():
                        parts = line.split()
                        for part in parts:
                            if part[0].isdigit():
                                return part
                return "unknown"
            
            elif binary_type == "tui":
                proc = await asyncio.create_subprocess_exec(
                    str(binary), "--version",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await proc.communicate()
                return stdout.decode().strip().split()[-1]
        
        except Exception as e:
            logger.debug(f"Could not get version for {binary_type}: {e}")
        
        return "unknown"
    
    async def _stage_app(self) -> None:
        """Stage the Doomsday Python application source."""
        app_dir = self._staging_dir / "app"
        app_dir.mkdir()
        
        # Find source directory
        src_dir = Path(__file__).parent.parent  # src/doomsday
        dest = app_dir / "doomsday"
        
        logger.info(f"Staging app from {src_dir}")
        
        # Copy source, excluding __pycache__ and .pyc files
        shutil.copytree(
            src_dir,
            dest,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
        
        # Calculate size and checksum
        size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
        checksum = await self._calculate_dir_checksum(dest)
        
        self._manifest.app_path = "app/doomsday"
        self._manifest.app_size_bytes = size
        self._manifest.app_blake3 = checksum
    
    async def _stage_webui(self, webui_dir: Path) -> None:
        """Stage the Web UI static files."""
        dest = self._staging_dir / "webui"
        
        # Look for build output
        build_dir = webui_dir / "build"
        if not build_dir.exists():
            build_dir = webui_dir  # Maybe already pointing to build dir
        
        if not build_dir.exists():
            logger.warning(f"Web UI directory not found: {webui_dir}")
            return
        
        logger.info(f"Staging Web UI from {build_dir}")
        shutil.copytree(build_dir, dest)
        
        # Calculate size and checksum
        size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
        checksum = await self._calculate_dir_checksum(dest)
        
        self._manifest.webui = WebUIComponent(
            name="Doomsday Web UI",
            version=self.version,
            path="webui",
            size_bytes=size,
            blake3=checksum,
        )
    
    async def _stage_agents(self, agents_dir: Path | None = None) -> None:
        """Stage agent configuration files."""
        dest = self._staging_dir / "agents"
        dest.mkdir()
        
        # Copy built-in agents from package
        builtin_agents = Path(__file__).parent.parent / "agents" / "builtin"
        if builtin_agents.exists():
            logger.info(f"Staging built-in agents from {builtin_agents}")
            for item in builtin_agents.iterdir():
                if item.is_dir():
                    shutil.copytree(item, dest / item.name)
        
        # Copy additional agents if provided
        if agents_dir and agents_dir.exists():
            logger.info(f"Staging additional agents from {agents_dir}")
            for item in agents_dir.iterdir():
                dest_item = dest / item.name
                if item.is_dir() and not dest_item.exists():
                    shutil.copytree(item, dest_item)
        
        # Get agent IDs
        agent_ids = [d.name for d in dest.iterdir() if d.is_dir()]
        
        if agent_ids:
            size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
            checksum = await self._calculate_dir_checksum(dest)
            
            self._manifest.agents = AgentComponent(
                name="Doomsday Agents",
                version=self.version,
                path="agents",
                size_bytes=size,
                blake3=checksum,
                agent_ids=agent_ids,
            )
    
    async def _create_archive(self) -> Path:
        """Create compressed tar archive of staging directory."""
        archive_path = self.output_dir / f"doomsday-{self.version}.tar.zst"
        
        logger.info(f"Creating archive: {archive_path}")
        
        # First create tar
        tar_path = self.output_dir / f"doomsday-{self.version}.tar"
        
        with tarfile.open(tar_path, "w") as tar:
            for item in self._staging_dir.iterdir():
                tar.add(item, arcname=item.name)
        
        # Compress with zstd
        proc = await asyncio.create_subprocess_exec(
            "zstd",
            "-19",  # High compression level
            "--rm",  # Remove input file
            "-f",   # Force overwrite
            str(tar_path),
            "-o", str(archive_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to compress archive: {stderr.decode()}")
        
        # Calculate total sizes
        self._manifest.compressed_size_bytes = archive_path.stat().st_size
        self._manifest.archive_blake3 = await self._calculate_file_checksum(archive_path)
        
        # Update total size (sum of all component sizes)
        total = self._manifest.app_size_bytes
        if self._manifest.python:
            total += self._manifest.python.size_bytes
        for binary in self._manifest.binaries:
            total += binary.size_bytes
        if self._manifest.webui:
            total += self._manifest.webui.size_bytes
        if self._manifest.agents:
            total += self._manifest.agents.size_bytes
        
        self._manifest.total_size_bytes = total
        
        return archive_path
    
    async def _assemble_binary(
        self,
        archive_path: Path,
        launcher_binary: Path | None,
    ) -> Path:
        """Assemble the final fat binary."""
        output_path = self.output_dir / "doomsday"
        
        if launcher_binary is None:
            # Build launcher from source
            launcher_binary = await self._build_launcher()
        
        if not launcher_binary.exists():
            raise FileNotFoundError(f"Launcher binary not found: {launcher_binary}")
        
        logger.info(f"Assembling fat binary: {output_path}")
        
        # Read components
        launcher_data = launcher_binary.read_bytes()
        archive_data = archive_path.read_bytes()
        
        # Calculate offsets
        archive_offset = len(launcher_data)
        archive_size = len(archive_data)
        
        # Create trailer (32 bytes)
        # Format: offset (8 bytes LE) + size (8 bytes LE) + marker (16 bytes)
        trailer = (
            archive_offset.to_bytes(8, "little") +
            archive_size.to_bytes(8, "little") +
            ARCHIVE_MARKER
        )
        
        # Write final binary
        with open(output_path, "wb") as f:
            f.write(launcher_data)
            f.write(archive_data)
            f.write(trailer)
        
        # Make executable
        output_path.chmod(0o755)
        
        logger.info(
            f"Fat binary created: {output_path} "
            f"({output_path.stat().st_size / 1024 / 1024:.1f} MB)"
        )
        
        return output_path
    
    async def _build_launcher(self) -> Path:
        """Build the Rust launcher from source."""
        launcher_dir = Path(__file__).parent.parent.parent.parent / "launcher"
        
        if not launcher_dir.exists():
            raise FileNotFoundError(
                f"Launcher source not found at {launcher_dir}. "
                "Either provide a pre-built launcher or create the launcher/ directory."
            )
        
        logger.info(f"Building launcher from {launcher_dir}")
        
        proc = await asyncio.create_subprocess_exec(
            "cargo", "build", "--release",
            cwd=launcher_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to build launcher: {stderr.decode()}")
        
        # The binary is named "doomsday" (as defined in [[bin]] in Cargo.toml)
        return launcher_dir / "target" / "release" / "doomsday"
    
    async def _calculate_file_checksum(self, path: Path) -> str:
        """Calculate BLAKE3 or SHA256 checksum of a file."""
        import hashlib
        
        # Try BLAKE3 first (Python 3.11+ or with blake3 package)
        try:
            h = hashlib.blake3()  # type: ignore
            with open(path, "rb") as f:
                while chunk := f.read(1024 * 1024):
                    h.update(chunk)
            return h.hexdigest()
        except (AttributeError, TypeError):
            pass
        
        # Fallback to SHA256
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(1024 * 1024):
                h.update(chunk)
        return f"sha256:{h.hexdigest()}"
    
    async def _calculate_dir_checksum(self, path: Path) -> str:
        """Calculate checksum of a directory (by hashing all file checksums)."""
        import hashlib
        
        checksums = []
        for file in sorted(path.rglob("*")):
            if file.is_file():
                checksum = await self._calculate_file_checksum(file)
                rel_path = file.relative_to(path)
                checksums.append(f"{checksum}  {rel_path}")
        
        combined = "\n".join(checksums)
        
        try:
            h = hashlib.blake3()  # type: ignore
            h.update(combined.encode())
            return h.hexdigest()
        except AttributeError:
            h = hashlib.sha256()
            h.update(combined.encode())
            return f"sha256:{h.hexdigest()}"
