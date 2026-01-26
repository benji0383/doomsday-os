"""
Ollama model downloader.

Supports two modes:
1. Using Ollama daemon via ollama-python (if running)
2. Direct download from registry (fallback, no daemon required)

Models are stored in Ollama-compatible format so they can be used
by the Ollama daemon later.
"""

import asyncio
import json
import shutil
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx

# Progress callback type: (downloaded_bytes, total_bytes, speed_bps)
ProgressCallback = Callable[[int, int, float], None]

OLLAMA_REGISTRY = "https://registry.ollama.ai"


@dataclass
class OllamaModelInfo:
    """Information about an Ollama model."""
    
    name: str  # e.g., "qwen3:1.7b"
    digest: str  # Manifest digest
    total_size: int  # Total size in bytes
    layers: list[dict]  # Layer information


@dataclass 
class OllamaDownloadResult:
    """Result of an Ollama model download."""
    
    success: bool
    model_name: str
    model_path: Path | None = None
    total_size: int = 0
    error: str | None = None
    used_daemon: bool = False  # True if downloaded via Ollama daemon


class OllamaDownloader:
    """
    Downloads Ollama models either via daemon or direct registry access.
    
    The Ollama registry uses a Docker-like structure:
    - GET /v2/library/{model}/manifests/{tag} -> manifest JSON
    - GET /v2/library/{model}/blobs/{digest} -> blob data
    
    Models are stored in ~/.ollama/models/ with this structure:
    - manifests/registry.ollama.ai/library/{model}/{tag}
    - blobs/sha256-{hash}
    """
    
    def __init__(
        self,
        models_dir: Path | None = None,
        timeout: float = 30.0,
    ):
        """
        Initialize downloader.
        
        Args:
            models_dir: Where to store models. Defaults to ~/.ollama/models
            timeout: HTTP timeout for requests
        """
        if models_dir is None:
            # Use standard Ollama location
            models_dir = Path.home() / ".ollama" / "models"
        
        self.models_dir = models_dir
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None
    
    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout, read=300.0),  # Long read timeout for large files
            follow_redirects=True,
        )
        return self
    
    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()
            self._client = None
    
    def _parse_model_name(self, model: str) -> tuple[str, str]:
        """Parse model name into (name, tag)."""
        if ":" in model:
            name, tag = model.split(":", 1)
        else:
            name, tag = model, "latest"
        return name, tag
    
    async def get_model_info(self, model: str) -> OllamaModelInfo:
        """
        Get model information from the registry.
        
        Args:
            model: Model name (e.g., "qwen3:1.7b")
            
        Returns:
            OllamaModelInfo with size and layer information
        """
        if not self._client:
            raise RuntimeError("Downloader not initialized. Use 'async with'.")
        
        name, tag = self._parse_model_name(model)
        manifest_url = f"{OLLAMA_REGISTRY}/v2/library/{name}/manifests/{tag}"
        
        resp = await self._client.get(manifest_url)
        resp.raise_for_status()
        
        manifest = resp.json()
        
        # Calculate total size from layers
        total_size = sum(layer.get("size", 0) for layer in manifest.get("layers", []))
        
        # Include config size
        config = manifest.get("config", {})
        total_size += config.get("size", 0)
        
        return OllamaModelInfo(
            name=model,
            digest=resp.headers.get("docker-content-digest", ""),
            total_size=total_size,
            layers=manifest.get("layers", []),
        )
    
    async def is_daemon_running(self) -> bool:
        """Check if Ollama daemon is running."""
        if not self._client:
            raise RuntimeError("Downloader not initialized. Use 'async with'.")
        
        try:
            resp = await self._client.get("http://localhost:11434/api/tags")
            return resp.status_code == 200
        except (httpx.ConnectError, httpx.ConnectTimeout):
            return False
    
    async def pull_via_daemon(
        self,
        model: str,
        progress_callback: ProgressCallback | None = None,
    ) -> OllamaDownloadResult:
        """
        Pull model using Ollama daemon.
        
        Args:
            model: Model name (e.g., "qwen3:1.7b")
            progress_callback: Optional progress callback
            
        Returns:
            OllamaDownloadResult
        """
        try:
            import ollama
        except ImportError:
            return OllamaDownloadResult(
                success=False,
                model_name=model,
                error="ollama package not installed",
            )
        
        try:
            total_size = 0
            downloaded = 0
            
            # ollama.pull streams progress
            for progress in ollama.pull(model, stream=True):
                status = progress.get("status", "")
                
                if "total" in progress:
                    total_size = progress["total"]
                if "completed" in progress:
                    downloaded = progress["completed"]
                
                if progress_callback and total_size > 0:
                    # Estimate speed (not provided by ollama)
                    progress_callback(downloaded, total_size, 0)
            
            return OllamaDownloadResult(
                success=True,
                model_name=model,
                model_path=self.models_dir,
                total_size=total_size,
                used_daemon=True,
            )
            
        except Exception as e:
            return OllamaDownloadResult(
                success=False,
                model_name=model,
                error=str(e),
            )
    
    async def download_direct(
        self,
        model: str,
        progress_callback: ProgressCallback | None = None,
    ) -> OllamaDownloadResult:
        """
        Download model directly from registry (no daemon required).
        
        Downloads blobs and creates manifest structure compatible with Ollama.
        
        Args:
            model: Model name (e.g., "qwen3:1.7b")
            progress_callback: Optional progress callback
            
        Returns:
            OllamaDownloadResult
        """
        if not self._client:
            raise RuntimeError("Downloader not initialized. Use 'async with'.")
        
        name, tag = self._parse_model_name(model)
        
        try:
            # Get manifest
            manifest_url = f"{OLLAMA_REGISTRY}/v2/library/{name}/manifests/{tag}"
            resp = await self._client.get(manifest_url)
            resp.raise_for_status()
            
            manifest = resp.json()
            manifest_digest = resp.headers.get("docker-content-digest", "")
            
            # Create directory structure
            blobs_dir = self.models_dir / "blobs"
            manifest_dir = self.models_dir / "manifests" / "registry.ollama.ai" / "library" / name
            
            blobs_dir.mkdir(parents=True, exist_ok=True)
            manifest_dir.mkdir(parents=True, exist_ok=True)
            
            # Calculate total size for progress
            all_blobs = []
            
            # Config blob
            config = manifest.get("config", {})
            if config:
                all_blobs.append(config)
            
            # Layer blobs
            all_blobs.extend(manifest.get("layers", []))
            
            total_size = sum(blob.get("size", 0) for blob in all_blobs)
            downloaded_total = 0
            
            # Download each blob
            for blob in all_blobs:
                digest = blob["digest"]  # sha256:...
                size = blob.get("size", 0)
                
                # Convert digest to filename (sha256:abc -> sha256-abc)
                blob_filename = digest.replace(":", "-")
                blob_path = blobs_dir / blob_filename
                
                # Skip if already exists and correct size
                if blob_path.exists() and blob_path.stat().st_size == size:
                    downloaded_total += size
                    if progress_callback:
                        progress_callback(downloaded_total, total_size, 0)
                    continue
                
                # Download blob
                blob_url = f"{OLLAMA_REGISTRY}/v2/library/{name}/blobs/{digest}"
                
                await self._download_blob(
                    url=blob_url,
                    output_path=blob_path,
                    expected_size=size,
                    progress_callback=lambda d, t, s: progress_callback(
                        downloaded_total + d, total_size, s
                    ) if progress_callback else None,
                )
                
                downloaded_total += size
            
            # Write manifest file
            manifest_path = manifest_dir / tag
            manifest_path.write_text(json.dumps(manifest, indent=2))
            
            return OllamaDownloadResult(
                success=True,
                model_name=model,
                model_path=self.models_dir,
                total_size=total_size,
                used_daemon=False,
            )
            
        except httpx.HTTPStatusError as e:
            return OllamaDownloadResult(
                success=False,
                model_name=model,
                error=f"HTTP {e.response.status_code}: {e.response.text[:200]}",
            )
        except Exception as e:
            return OllamaDownloadResult(
                success=False,
                model_name=model,
                error=str(e),
            )
    
    async def _download_blob(
        self,
        url: str,
        output_path: Path,
        expected_size: int,
        progress_callback: ProgressCallback | None = None,
    ) -> None:
        """Download a single blob with progress tracking."""
        if not self._client:
            raise RuntimeError("Downloader not initialized.")
        
        # Use temp file for atomic writes
        temp_path = output_path.with_suffix(".tmp")
        
        try:
            async with self._client.stream("GET", url) as resp:
                resp.raise_for_status()
                
                downloaded = 0
                last_report = 0
                start_time = asyncio.get_event_loop().time()
                
                with open(temp_path, "wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=1024 * 1024):  # 1MB chunks
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        # Report progress every 1MB
                        if progress_callback and downloaded - last_report >= 1024 * 1024:
                            elapsed = asyncio.get_event_loop().time() - start_time
                            speed = downloaded / elapsed if elapsed > 0 else 0
                            progress_callback(downloaded, expected_size, speed)
                            last_report = downloaded
            
            # Atomic move
            shutil.move(str(temp_path), str(output_path))
            
        finally:
            # Clean up temp file if it exists
            if temp_path.exists():
                temp_path.unlink()
    
    async def download(
        self,
        model: str,
        progress_callback: ProgressCallback | None = None,
        prefer_daemon: bool = True,
    ) -> OllamaDownloadResult:
        """
        Download a model, trying daemon first then falling back to direct.
        
        Args:
            model: Model name (e.g., "qwen3:1.7b")
            progress_callback: Optional progress callback
            prefer_daemon: If True, try daemon first
            
        Returns:
            OllamaDownloadResult
        """
        if prefer_daemon:
            # Try daemon first
            if await self.is_daemon_running():
                result = await self.pull_via_daemon(model, progress_callback)
                if result.success:
                    return result
        
        # Fall back to direct download
        return await self.download_direct(model, progress_callback)
    
    async def model_exists(self, model: str) -> bool:
        """
        Check if a model is already downloaded.
        
        Args:
            model: Model name (e.g., "qwen3:1.7b")
            
        Returns:
            True if model manifest and all blobs exist
        """
        name, tag = self._parse_model_name(model)
        
        manifest_path = (
            self.models_dir / "manifests" / "registry.ollama.ai" / "library" / name / tag
        )
        
        if not manifest_path.exists():
            return False
        
        try:
            manifest = json.loads(manifest_path.read_text())
        except (json.JSONDecodeError, OSError):
            return False
        
        # Check all blobs exist
        blobs_dir = self.models_dir / "blobs"
        
        # Config blob
        config = manifest.get("config", {})
        if config:
            digest = config["digest"].replace(":", "-")
            if not (blobs_dir / digest).exists():
                return False
        
        # Layer blobs
        for layer in manifest.get("layers", []):
            digest = layer["digest"].replace(":", "-")
            if not (blobs_dir / digest).exists():
                return False
        
        return True


# Ollama binary download URL for Linux x86_64
# Using GitHub releases which provides a .tar.zst archive
OLLAMA_BINARY_URL = "https://github.com/ollama/ollama/releases/download/v0.15.1/ollama-linux-amd64.tar.zst"


def check_ollama_installed() -> bool:
    """Check if Ollama CLI is installed."""
    return shutil.which("ollama") is not None


async def download_ollama_binary(
    output_path: Path,
    progress_callback: ProgressCallback | None = None,
) -> bool:
    """
    Download the Ollama binary for Linux x86_64.
    
    Downloads the tar.zst archive and extracts the binary.
    
    Args:
        output_path: Where to save the binary (e.g., downloads/ollama)
        progress_callback: Optional callback for progress updates
        
    Returns:
        True if download succeeded
    """
    import subprocess
    import tempfile
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=httpx.Timeout(30.0, read=600.0),  # Long timeout for large file
    ) as client:
        # First get the file size
        head_resp = await client.head(OLLAMA_BINARY_URL)
        total_size = int(head_resp.headers.get("content-length", 0))
        
        # Download to a temp file
        with tempfile.NamedTemporaryFile(suffix=".tar.zst", delete=False) as temp_file:
            temp_path = Path(temp_file.name)
            
            try:
                # Download with streaming
                async with client.stream("GET", OLLAMA_BINARY_URL) as response:
                    response.raise_for_status()
                    
                    downloaded = 0
                    async for chunk in response.aiter_bytes(chunk_size=1024 * 1024):
                        temp_file.write(chunk)
                        downloaded += len(chunk)
                        if progress_callback:
                            progress_callback(downloaded, total_size, 0)
                
                temp_file.flush()
                
                # Extract the archive using tar with zstd
                # The archive contains bin/ollama
                extract_dir = output_path.parent / "_ollama_extract"
                extract_dir.mkdir(parents=True, exist_ok=True)
                
                try:
                    subprocess.run(
                        ["tar", "-xf", str(temp_path), "-C", str(extract_dir)],
                        check=True,
                        capture_output=True,
                    )
                    
                    # Find and move the ollama binary
                    ollama_bin = extract_dir / "bin" / "ollama"
                    if ollama_bin.exists():
                        shutil.move(str(ollama_bin), str(output_path))
                        output_path.chmod(0o755)
                    else:
                        # Maybe it's directly in the archive
                        for f in extract_dir.rglob("ollama"):
                            if f.is_file():
                                shutil.move(str(f), str(output_path))
                                output_path.chmod(0o755)
                                break
                        else:
                            raise FileNotFoundError("ollama binary not found in archive")
                    
                finally:
                    # Clean up extract directory
                    shutil.rmtree(extract_dir, ignore_errors=True)
                
                return True
                
            finally:
                # Clean up temp file
                temp_path.unlink(missing_ok=True)


async def start_ollama_daemon() -> bool:
    """
    Try to start Ollama daemon.
    
    Returns:
        True if daemon started successfully
    """
    if not check_ollama_installed():
        return False
    
    # Check if already running
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get("http://localhost:11434/api/tags")
            if resp.status_code == 200:
                return True  # Already running
    except (httpx.ConnectError, httpx.ConnectTimeout):
        pass
    
    # Try to start
    try:
        proc = await asyncio.create_subprocess_exec(
            "ollama", "serve",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        
        # Wait a bit for it to start
        await asyncio.sleep(2)
        
        # Verify it's running
        async with httpx.AsyncClient(timeout=5.0) as client:
            for _ in range(5):
                try:
                    resp = await client.get("http://localhost:11434/api/tags")
                    if resp.status_code == 200:
                        return True
                except (httpx.ConnectError, httpx.ConnectTimeout):
                    await asyncio.sleep(1)
        
        return False
        
    except Exception:
        return False
