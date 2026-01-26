"""
Component downloading and verification for Doomsday bundle building.

Handles downloading and verifying:
- python-build-standalone
- Ollama
- kiwix-tools
"""

import asyncio
import logging
import os
import shutil
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx

logger = logging.getLogger(__name__)


@dataclass
class ComponentSpec:
    """Specification for a downloadable component."""
    
    name: str
    version: str
    url: str
    filename: str
    size_bytes: int
    blake3: str
    component_type: Literal["python", "ollama", "kiwix"]
    
    # For archives that need extraction
    extract: bool = False
    extract_path: str | None = None  # Path within archive to use
    
    # For multi-binary packages
    binaries: list[str] | None = None  # List of binaries to extract


# Default component specifications
PYTHON_STANDALONE = ComponentSpec(
    name="Python Standalone",
    version="3.12.8",
    url="https://github.com/indygreg/python-build-standalone/releases/download/20250115/cpython-3.12.8+20250115-x86_64-unknown-linux-gnu-install_only.tar.gz",
    filename="cpython-3.12.8-x86_64-unknown-linux-gnu-install_only.tar.gz",
    size_bytes=65_000_000,  # Approximate
    blake3="",  # TODO: Add actual checksum
    component_type="python",
    extract=True,
    extract_path="python",
)

OLLAMA = ComponentSpec(
    name="Ollama",
    version="0.5.13",
    url="https://github.com/ollama/ollama/releases/download/v0.5.13/ollama-linux-amd64",
    filename="ollama-linux-amd64",
    size_bytes=200_000_000,  # Approximate
    blake3="",  # TODO: Add actual checksum
    component_type="ollama",
    extract=False,
)

KIWIX_TOOLS = ComponentSpec(
    name="Kiwix Tools",
    version="3.8.1",
    url="https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-x86_64-3.8.1.tar.gz",
    filename="kiwix-tools_linux-x86_64-3.8.1.tar.gz",
    size_bytes=15_000_000,  # Approximate
    blake3="",  # TODO: Add actual checksum
    component_type="kiwix",
    extract=True,
    extract_path="kiwix-tools_linux-x86_64-3.8.1",
    binaries=["kiwix-serve", "kiwix-manage"],
)


class ComponentManager:
    """
    Manages downloading and extracting components for the fat binary.
    """
    
    def __init__(self, cache_dir: Path | None = None) -> None:
        """
        Initialize the component manager.
        
        Args:
            cache_dir: Directory to cache downloaded files
        """
        self.cache_dir = cache_dir or Path.home() / ".cache" / "doomsday" / "downloads"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    async def download_python(
        self,
        output_dir: Path,
        spec: ComponentSpec = PYTHON_STANDALONE,
    ) -> Path:
        """
        Download and extract Python standalone build.
        
        Args:
            output_dir: Directory to extract to
            spec: Python component specification
        
        Returns:
            Path to the extracted Python directory
        """
        archive_path = await self._download_file(spec)
        
        # Extract
        logger.info(f"Extracting Python to {output_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        with tarfile.open(archive_path, "r:gz") as tar:
            tar.extractall(output_dir)
        
        python_dir = output_dir / "python"
        if not python_dir.exists():
            # Some archives extract to a different name
            for item in output_dir.iterdir():
                if item.is_dir() and "python" in item.name.lower():
                    shutil.move(str(item), str(python_dir))
                    break
        
        return python_dir
    
    async def download_ollama(
        self,
        output_dir: Path,
        spec: ComponentSpec = OLLAMA,
    ) -> Path:
        """
        Download Ollama binary.
        
        Args:
            output_dir: Directory to save to
            spec: Ollama component specification
        
        Returns:
            Path to the ollama binary
        """
        downloaded = await self._download_file(spec)
        
        output_dir.mkdir(parents=True, exist_ok=True)
        binary_path = output_dir / "ollama"
        
        shutil.copy2(downloaded, binary_path)
        binary_path.chmod(0o755)
        
        return binary_path
    
    async def download_kiwix(
        self,
        output_dir: Path,
        spec: ComponentSpec = KIWIX_TOOLS,
    ) -> dict[str, Path]:
        """
        Download and extract kiwix-tools.
        
        Args:
            output_dir: Directory to extract binaries to
            spec: Kiwix component specification
        
        Returns:
            Dictionary mapping binary names to paths
        """
        archive_path = await self._download_file(spec)
        
        # Extract to temporary location
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            logger.info(f"Extracting kiwix-tools")
            with tarfile.open(archive_path, "r:gz") as tar:
                tar.extractall(tmpdir)
            
            # Find binaries
            output_dir.mkdir(parents=True, exist_ok=True)
            binaries = {}
            
            extract_path = Path(tmpdir) / spec.extract_path if spec.extract_path else Path(tmpdir)
            
            for binary_name in spec.binaries or []:
                src = extract_path / binary_name
                if src.exists():
                    dst = output_dir / binary_name
                    shutil.copy2(src, dst)
                    dst.chmod(0o755)
                    binaries[binary_name] = dst
                else:
                    logger.warning(f"Binary not found in archive: {binary_name}")
            
            return binaries
    
    async def _download_file(self, spec: ComponentSpec) -> Path:
        """
        Download a file with caching.
        
        Args:
            spec: Component specification
        
        Returns:
            Path to the downloaded (and cached) file
        """
        cached_path = self.cache_dir / spec.filename
        
        if cached_path.exists():
            # Verify checksum if provided
            if spec.blake3:
                actual = await self._calculate_checksum(cached_path)
                if actual == spec.blake3:
                    logger.info(f"Using cached {spec.name}: {cached_path}")
                    return cached_path
                else:
                    logger.warning(f"Cached file checksum mismatch, re-downloading")
                    cached_path.unlink()
            else:
                # No checksum to verify, trust the cache
                logger.info(f"Using cached {spec.name}: {cached_path}")
                return cached_path
        
        # Download
        logger.info(f"Downloading {spec.name} from {spec.url}")
        
        async with httpx.AsyncClient(follow_redirects=True, timeout=300.0) as client:
            async with client.stream("GET", spec.url) as response:
                response.raise_for_status()
                
                total_size = int(response.headers.get("content-length", 0))
                downloaded = 0
                
                with open(cached_path, "wb") as f:
                    async for chunk in response.aiter_bytes(chunk_size=1024 * 1024):
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if total_size:
                            progress = downloaded / total_size * 100
                            logger.debug(f"Download progress: {progress:.1f}%")
        
        logger.info(f"Downloaded {spec.name} to {cached_path}")
        
        # Verify checksum if provided
        if spec.blake3:
            actual = await self._calculate_checksum(cached_path)
            if actual != spec.blake3:
                cached_path.unlink()
                raise ValueError(
                    f"Checksum mismatch for {spec.name}: "
                    f"expected {spec.blake3}, got {actual}"
                )
        
        return cached_path
    
    async def _calculate_checksum(self, path: Path) -> str:
        """Calculate BLAKE3 checksum of a file."""
        proc = await asyncio.create_subprocess_exec(
            "b3sum", "--no-names", str(path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            # b3sum not available, use hashlib
            import hashlib
            try:
                h = hashlib.blake3()  # type: ignore
                with open(path, "rb") as f:
                    while chunk := f.read(1024 * 1024):
                        h.update(chunk)
                return h.hexdigest()
            except AttributeError:
                # Fallback to sha256
                h = hashlib.sha256()
                with open(path, "rb") as f:
                    while chunk := f.read(1024 * 1024):
                        h.update(chunk)
                return f"sha256:{h.hexdigest()}"
        
        return stdout.decode().strip()
    
    async def download_all(
        self,
        output_dir: Path,
    ) -> dict[str, Path]:
        """
        Download all components.
        
        Args:
            output_dir: Base directory for extracted components
        
        Returns:
            Dictionary mapping component names to paths
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        results = {}
        
        # Download Python
        python_dir = await self.download_python(output_dir / "python-standalone")
        results["python"] = python_dir
        
        # Download Ollama
        bin_dir = output_dir / "bin"
        ollama_path = await self.download_ollama(bin_dir)
        results["ollama"] = ollama_path
        
        # Download Kiwix
        kiwix_binaries = await self.download_kiwix(bin_dir)
        results.update(kiwix_binaries)
        
        return results
