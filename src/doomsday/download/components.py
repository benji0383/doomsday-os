"""
Component downloader for Doomsday OS fat binary build.

Downloads external binary components (Python runtime, Ollama, kiwix-tools)
that get bundled into the fat binary.
"""

import asyncio
import platform
import shutil
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import blake3

from doomsday.config.catalog import ComponentEntry, Catalog, load_catalog
from doomsday.download.client import DownloadClient, DownloadResult, ProgressCallback


@dataclass
class ComponentDownloadResult:
    """Result of downloading and extracting a component."""
    
    component_id: str
    success: bool
    download_path: Path | None = None
    extract_path: Path | None = None
    binaries: list[Path] | None = None
    error: str | None = None


def get_current_platform() -> str:
    """
    Get the current platform identifier.
    
    Returns:
        Platform string like "linux-x86_64" or "linux-aarch64"
    """
    machine = platform.machine().lower()
    system = platform.system().lower()
    
    if system != "linux":
        raise RuntimeError(f"Unsupported system: {system}. Only Linux is supported.")
    
    if machine in ("x86_64", "amd64"):
        return "linux-x86_64"
    elif machine in ("aarch64", "arm64"):
        return "linux-aarch64"
    else:
        raise RuntimeError(f"Unsupported architecture: {machine}")


class ComponentDownloader:
    """
    Downloads and extracts binary components for the fat binary build.
    
    Components include:
    - Python runtime (python-build-standalone)
    - Ollama (LLM server)
    - kiwix-tools (kiwix-serve, kiwix-manage)
    
    Example:
        async with ComponentDownloader(cache_dir=Path("~/.cache/doomsday/downloads")) as downloader:
            result = await downloader.download_component("python")
            if result.success:
                print(f"Python extracted to: {result.extract_path}")
    """
    
    def __init__(
        self,
        cache_dir: Path | None = None,
        catalog: Catalog | None = None,
        platform: str | None = None,
    ):
        """
        Initialize the component downloader.
        
        Args:
            cache_dir: Directory to cache downloads. Defaults to ~/.cache/doomsday/downloads
            catalog: Optional catalog to use. Defaults to loading from data/catalog.toml
            platform: Target platform. Defaults to current platform.
        """
        if cache_dir is None:
            cache_dir = Path.home() / ".cache" / "doomsday" / "downloads"
        self.cache_dir = cache_dir
        self.extract_dir = cache_dir / "extracted"
        
        self.catalog = catalog or load_catalog()
        self.platform = platform or get_current_platform()
        
        self._client: DownloadClient | None = None
    
    async def __aenter__(self) -> "ComponentDownloader":
        """Enter async context."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.extract_dir.mkdir(parents=True, exist_ok=True)
        self._client = DownloadClient()
        await self._client.__aenter__()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit async context."""
        if self._client:
            await self._client.__aexit__(exc_type, exc_val, exc_tb)
            self._client = None
    
    def get_component(self, component_id: str) -> ComponentEntry | None:
        """
        Get a component entry from the catalog.
        
        Args:
            component_id: Component identifier (e.g., "python", "ollama", "kiwix")
            
        Returns:
            ComponentEntry or None if not found for this platform
        """
        return self.catalog.get_component(component_id, self.platform)
    
    def get_all_components(self) -> list[ComponentEntry]:
        """Get all components for the current platform."""
        return self.catalog.get_components_for_platform(self.platform)
    
    def get_download_path(self, component: ComponentEntry) -> Path:
        """Get the download path for a component."""
        return self.cache_dir / component.filename
    
    def get_extract_path(self, component: ComponentEntry) -> Path:
        """Get the extraction path for a component."""
        return self.extract_dir / component.id / component.version
    
    async def is_downloaded(self, component: ComponentEntry) -> bool:
        """
        Check if a component is already downloaded and verified.
        
        Args:
            component: Component entry to check
            
        Returns:
            True if the file exists and checksum matches (if provided)
        """
        download_path = self.get_download_path(component)
        if not download_path.exists():
            return False
        
        # Verify checksum if provided
        if component.blake3:
            computed = await self._compute_checksum(download_path)
            return computed.lower() == component.blake3.lower()
        
        return True
    
    async def is_extracted(self, component: ComponentEntry) -> bool:
        """
        Check if a component is already extracted.
        
        Args:
            component: Component entry to check
            
        Returns:
            True if extraction directory exists with expected binaries
        """
        extract_path = self.get_extract_path(component)
        if not extract_path.exists():
            return False
        
        # Check that expected binaries exist
        for binary_rel in component.binaries:
            binary_path = extract_path / binary_rel
            if not binary_path.exists():
                return False
        
        return True
    
    async def _compute_checksum(self, file_path: Path) -> str:
        """Compute BLAKE3 checksum of a file."""
        def _compute():
            hasher = blake3.blake3()
            with open(file_path, "rb") as f:
                while chunk := f.read(1024 * 1024):
                    hasher.update(chunk)
            return hasher.hexdigest()
        
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _compute)
    
    async def download_component(
        self,
        component_id: str,
        force: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> ComponentDownloadResult:
        """
        Download a component.
        
        Args:
            component_id: Component identifier (e.g., "python", "ollama", "kiwix")
            force: Force re-download even if already cached
            progress_callback: Optional callback for progress updates
            
        Returns:
            ComponentDownloadResult with download status
        """
        if not self._client:
            raise RuntimeError("Downloader not initialized. Use 'async with' context.")
        
        component = self.get_component(component_id)
        if component is None:
            return ComponentDownloadResult(
                component_id=component_id,
                success=False,
                error=f"Component '{component_id}' not found for platform '{self.platform}'",
            )
        
        download_path = self.get_download_path(component)
        
        # Check if already downloaded
        if not force and await self.is_downloaded(component):
            return ComponentDownloadResult(
                component_id=component_id,
                success=True,
                download_path=download_path,
            )
        
        # Download the component
        checksum = f"blake3:{component.blake3}" if component.blake3 else None
        result = await self._client.download(
            url=component.url,
            output_path=download_path,
            progress_callback=progress_callback,
            verify_checksum=checksum,
        )
        
        if not result.success:
            return ComponentDownloadResult(
                component_id=component_id,
                success=False,
                download_path=download_path if download_path.exists() else None,
                error=result.error,
            )
        
        return ComponentDownloadResult(
            component_id=component_id,
            success=True,
            download_path=download_path,
        )
    
    async def extract_component(
        self,
        component_id: str,
        force: bool = False,
    ) -> ComponentDownloadResult:
        """
        Extract a downloaded component.
        
        Args:
            component_id: Component identifier
            force: Force re-extraction even if already extracted
            
        Returns:
            ComponentDownloadResult with extraction status
        """
        component = self.get_component(component_id)
        if component is None:
            return ComponentDownloadResult(
                component_id=component_id,
                success=False,
                error=f"Component '{component_id}' not found for platform '{self.platform}'",
            )
        
        download_path = self.get_download_path(component)
        extract_path = self.get_extract_path(component)
        
        # Check if downloaded
        if not download_path.exists():
            return ComponentDownloadResult(
                component_id=component_id,
                success=False,
                error=f"Component not downloaded: {download_path}",
            )
        
        # Check if already extracted
        if not force and await self.is_extracted(component):
            binaries = [extract_path / b for b in component.binaries]
            return ComponentDownloadResult(
                component_id=component_id,
                success=True,
                download_path=download_path,
                extract_path=extract_path,
                binaries=binaries,
            )
        
        # Clean up old extraction
        if extract_path.exists():
            shutil.rmtree(extract_path)
        extract_path.mkdir(parents=True, exist_ok=True)
        
        # Extract based on type
        try:
            await self._extract_archive(download_path, extract_path, component.extract_type)
        except Exception as e:
            return ComponentDownloadResult(
                component_id=component_id,
                success=False,
                download_path=download_path,
                error=f"Extraction failed: {e}",
            )
        
        # Verify binaries exist
        binaries = []
        for binary_rel in component.binaries:
            binary_path = extract_path / binary_rel
            if not binary_path.exists():
                return ComponentDownloadResult(
                    component_id=component_id,
                    success=False,
                    download_path=download_path,
                    extract_path=extract_path,
                    error=f"Expected binary not found after extraction: {binary_rel}",
                )
            # Make executable
            binary_path.chmod(binary_path.stat().st_mode | 0o111)
            binaries.append(binary_path)
        
        return ComponentDownloadResult(
            component_id=component_id,
            success=True,
            download_path=download_path,
            extract_path=extract_path,
            binaries=binaries,
        )
    
    async def _extract_archive(
        self,
        archive_path: Path,
        extract_path: Path,
        extract_type: str,
    ) -> None:
        """
        Extract an archive file.
        
        Args:
            archive_path: Path to the archive
            extract_path: Directory to extract to
            extract_type: Type of archive (tar.gz, tar.zst, zip, none)
        """
        def _extract():
            if extract_type == "tar.gz":
                with tarfile.open(archive_path, "r:gz") as tf:
                    tf.extractall(extract_path)
            elif extract_type == "tar.zst":
                import zstandard
                
                dctx = zstandard.ZstdDecompressor()
                with open(archive_path, "rb") as f:
                    with dctx.stream_reader(f) as reader:
                        with tarfile.open(fileobj=reader, mode="r|") as tf:
                            tf.extractall(extract_path)
            elif extract_type == "zip":
                import zipfile
                
                with zipfile.ZipFile(archive_path, "r") as zf:
                    zf.extractall(extract_path)
            elif extract_type == "none":
                # Just copy the file as-is
                dest = extract_path / archive_path.name
                shutil.copy2(archive_path, dest)
            else:
                raise ValueError(f"Unsupported extract type: {extract_type}")
        
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, _extract)
    
    async def download_and_extract(
        self,
        component_id: str,
        force_download: bool = False,
        force_extract: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> ComponentDownloadResult:
        """
        Download and extract a component in one step.
        
        Args:
            component_id: Component identifier
            force_download: Force re-download
            force_extract: Force re-extraction
            progress_callback: Optional callback for download progress
            
        Returns:
            ComponentDownloadResult with full status
        """
        # Download
        result = await self.download_component(
            component_id,
            force=force_download,
            progress_callback=progress_callback,
        )
        
        if not result.success:
            return result
        
        # Extract
        return await self.extract_component(
            component_id,
            force=force_extract,
        )
    
    async def download_all_components(
        self,
        force_download: bool = False,
        force_extract: bool = False,
        progress_callback: Callable[[str, int, int, float], None] | None = None,
    ) -> dict[str, ComponentDownloadResult]:
        """
        Download and extract all components for the current platform.
        
        Args:
            force_download: Force re-download of all components
            force_extract: Force re-extraction of all components
            progress_callback: Optional callback for progress updates.
                              Signature: (component_name, downloaded, total, speed)
        
        Returns:
            Dictionary mapping component IDs to their results
        """
        components = self.get_all_components()
        results = {}
        
        for component in components:
            # Create per-component callback
            component_callback: ProgressCallback | None = None
            if progress_callback:
                def make_callback(name: str):
                    def callback(downloaded: int, total: int, speed: float):
                        progress_callback(name, downloaded, total, speed)
                    return callback
                component_callback = make_callback(component.name)
            
            result = await self.download_and_extract(
                component.id,
                force_download=force_download,
                force_extract=force_extract,
                progress_callback=component_callback,
            )
            results[component.id] = result
        
        return results


async def download_components(
    component_ids: list[str] | None = None,
    cache_dir: Path | None = None,
    platform: str | None = None,
    force: bool = False,
    extract: bool = True,
    progress_callback: Callable[[str, int, int, float], None] | None = None,
) -> dict[str, ComponentDownloadResult]:
    """
    Download (and optionally extract) components.
    
    Convenience function that creates a ComponentDownloader context.
    
    Args:
        component_ids: List of component IDs to download. If None, downloads all.
        cache_dir: Directory to cache downloads
        platform: Target platform
        force: Force re-download
        extract: Whether to also extract components
        progress_callback: Optional callback for progress updates
        
    Returns:
        Dictionary mapping component IDs to their results
    """
    async with ComponentDownloader(
        cache_dir=cache_dir,
        platform=platform,
    ) as downloader:
        if component_ids is None:
            return await downloader.download_all_components(
                force_download=force,
                force_extract=force,
                progress_callback=progress_callback,
            )
        
        results = {}
        for component_id in component_ids:
            component = downloader.get_component(component_id)
            if component is None:
                results[component_id] = ComponentDownloadResult(
                    component_id=component_id,
                    success=False,
                    error=f"Component not found: {component_id}",
                )
                continue
            
            component_callback: ProgressCallback | None = None
            if progress_callback:
                def make_callback(name: str):
                    def callback(downloaded: int, total: int, speed: float):
                        progress_callback(name, downloaded, total, speed)
                    return callback
                component_callback = make_callback(component.name)
            
            if extract:
                result = await downloader.download_and_extract(
                    component_id,
                    force_download=force,
                    force_extract=force,
                    progress_callback=component_callback,
                )
            else:
                result = await downloader.download_component(
                    component_id,
                    force=force,
                    progress_callback=component_callback,
                )
            
            results[component_id] = result
        
        return results
