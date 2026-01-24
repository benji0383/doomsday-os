"""
Async download client for Doomsday OS.

Supports:
- Resumable downloads using HTTP Range requests
- Progress tracking with callbacks
- Download state persistence
- Parallel downloads with semaphore control
- BLAKE3 checksum verification
"""

import asyncio
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Callable, Any

import blake3
import httpx

# Type alias for progress callback
ProgressCallback = Callable[[int, int, float], None]  # (downloaded, total, speed)


@dataclass
class DownloadState:
    """
    Persistent state for a download in progress.
    
    Saved to disk to enable resume functionality.
    """
    
    url: str
    local_path: str
    total_size: int = 0
    downloaded_size: int = 0
    checksum: str | None = None
    started_at: str | None = None
    updated_at: str | None = None
    completed: bool = False
    error: str | None = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DownloadState":
        """Create from dictionary."""
        return cls(**data)
    
    def save(self, state_path: Path) -> None:
        """Save state to disk."""
        state_path.write_text(json.dumps(self.to_dict(), indent=2))
    
    @classmethod
    def load(cls, state_path: Path) -> "DownloadState":
        """Load state from disk."""
        data = json.loads(state_path.read_text())
        return cls.from_dict(data)


@dataclass
class DownloadResult:
    """Result of a download operation."""
    
    success: bool
    local_path: Path | None = None
    total_size: int = 0
    downloaded_size: int = 0
    resumed: bool = False
    error: str | None = None
    
    @property
    def was_resumed(self) -> bool:
        """Whether this download was resumed from a previous attempt."""
        return self.resumed


@dataclass
class DownloadTask:
    """
    A download task for parallel downloads.
    
    Attributes:
        url: URL to download from
        output_path: Local path to save the file
        checksum: Optional expected checksum (format: "blake3:...")
        name: Optional human-readable name for progress display
    """
    
    url: str
    output_path: Path
    checksum: str | None = None
    name: str | None = None
    
    def __post_init__(self):
        self.output_path = Path(self.output_path)


@dataclass 
class ParallelDownloadResults:
    """
    Results from a parallel download operation.
    
    Attributes:
        results: Dictionary mapping output paths to DownloadResult
        succeeded: Number of successful downloads
        failed: Number of failed downloads
        skipped: Number of skipped (already completed) downloads
    """
    
    results: dict[Path, DownloadResult] = field(default_factory=dict)
    succeeded: int = 0
    failed: int = 0
    skipped: int = 0
    
    @property
    def total(self) -> int:
        """Total number of downloads."""
        return self.succeeded + self.failed + self.skipped
    
    @property
    def all_successful(self) -> bool:
        """Whether all downloads succeeded or were skipped."""
        return self.failed == 0
    
    def get_errors(self) -> dict[Path, str]:
        """Get all download errors."""
        return {
            path: result.error or "Unknown error"
            for path, result in self.results.items()
            if not result.success and result.error
        }


class DownloadClient:
    """
    Async HTTP download client with resume support.
    
    Features:
    - Resumable downloads using HTTP Range headers
    - Progress callbacks for UI integration
    - State persistence for crash recovery
    - Configurable chunk size and timeouts
    
    Example:
        async with DownloadClient() as client:
            result = await client.download(
                url="https://example.com/file.zim",
                output_path=Path("downloads/file.zim"),
                progress_callback=my_progress_handler,
            )
    """
    
    DEFAULT_CHUNK_SIZE = 1024 * 1024  # 1 MB
    DEFAULT_TIMEOUT = 30.0
    STATE_SUFFIX = ".download_state"
    
    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ):
        """
        Initialize the download client.
        
        Args:
            chunk_size: Size of chunks to download at a time (default 1MB)
            timeout: HTTP request timeout in seconds
            max_retries: Maximum number of retries on transient failures
            retry_delay: Base delay between retries (doubles each retry)
        """
        self.chunk_size = chunk_size
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._client: httpx.AsyncClient | None = None
    
    async def __aenter__(self) -> "DownloadClient":
        """Enter async context, creating HTTP client."""
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout, connect=10.0),
            follow_redirects=True,
            limits=httpx.Limits(
                max_keepalive_connections=5,
                max_connections=10,
            ),
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit async context, closing HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    def _get_state_path(self, output_path: Path) -> Path:
        """Get the state file path for a download."""
        return output_path.with_suffix(output_path.suffix + self.STATE_SUFFIX)
    
    async def _get_remote_size(self, url: str) -> int:
        """
        Get the size of a remote file using HEAD request.
        
        Returns 0 if Content-Length is not available.
        """
        if not self._client:
            raise RuntimeError("Client not initialized. Use 'async with' context.")
        
        try:
            response = await self._client.head(url)
            response.raise_for_status()
            content_length = response.headers.get("content-length")
            return int(content_length) if content_length else 0
        except (httpx.HTTPError, ValueError):
            return 0
    
    async def _supports_resume(self, url: str) -> bool:
        """Check if the server supports range requests."""
        if not self._client:
            raise RuntimeError("Client not initialized. Use 'async with' context.")
        
        try:
            response = await self._client.head(url)
            accept_ranges = response.headers.get("accept-ranges", "").lower()
            return accept_ranges == "bytes"
        except httpx.HTTPError:
            return False
    
    async def download(
        self,
        url: str,
        output_path: Path,
        progress_callback: ProgressCallback | None = None,
        verify_checksum: str | None = None,
    ) -> DownloadResult:
        """
        Download a file with resume support.
        
        Args:
            url: URL to download from
            output_path: Local path to save the file
            progress_callback: Optional callback for progress updates
                              (downloaded_bytes, total_bytes, speed_bytes_per_sec)
            verify_checksum: Optional expected checksum (format: "blake3:...")
        
        Returns:
            DownloadResult with success status and metadata
        """
        if not self._client:
            raise RuntimeError("Client not initialized. Use 'async with' context.")
        
        output_path = Path(output_path)
        state_path = self._get_state_path(output_path)
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Check for existing state (resume)
        state: DownloadState | None = None
        resumed = False
        
        if state_path.exists():
            try:
                state = DownloadState.load(state_path)
                if state.completed:
                    # Already completed
                    return DownloadResult(
                        success=True,
                        local_path=output_path,
                        total_size=state.total_size,
                        downloaded_size=state.downloaded_size,
                        resumed=True,
                    )
                resumed = True
            except (json.JSONDecodeError, KeyError):
                state = None
        
        # Get remote file size
        total_size = await self._get_remote_size(url)
        supports_resume = await self._supports_resume(url)
        
        # Initialize or update state
        if state is None:
            state = DownloadState(
                url=url,
                local_path=str(output_path),
                total_size=total_size,
                downloaded_size=0,
                checksum=verify_checksum,
                started_at=datetime.now().isoformat(),
            )
        else:
            state.total_size = total_size or state.total_size
        
        # Determine start position
        start_byte = 0
        if resumed and output_path.exists() and supports_resume:
            start_byte = output_path.stat().st_size
            state.downloaded_size = start_byte
        elif output_path.exists() and not resumed:
            # Start fresh
            output_path.unlink()
        
        # Build request headers
        headers = {}
        if start_byte > 0:
            headers["Range"] = f"bytes={start_byte}-"
        
        # Download with retries
        retry_count = 0
        last_error: str | None = None
        
        while retry_count <= self.max_retries:
            try:
                result = await self._download_with_progress(
                    url=url,
                    output_path=output_path,
                    state=state,
                    state_path=state_path,
                    headers=headers,
                    start_byte=start_byte,
                    progress_callback=progress_callback,
                )
                
                # Verify checksum if provided
                if verify_checksum:
                    is_valid, computed = await self.verify_checksum(
                        output_path, verify_checksum
                    )
                    if not is_valid:
                        # Checksum mismatch - clean up and report error
                        state.error = f"Checksum mismatch: expected {verify_checksum}, got blake3:{computed}"
                        state.completed = False
                        state.updated_at = datetime.now().isoformat()
                        state.save(state_path)
                        return DownloadResult(
                            success=False,
                            local_path=output_path,
                            total_size=state.total_size,
                            downloaded_size=state.downloaded_size,
                            resumed=resumed,
                            error=state.error,
                        )
                
                return DownloadResult(
                    success=True,
                    local_path=output_path,
                    total_size=state.total_size,
                    downloaded_size=state.downloaded_size,
                    resumed=resumed,
                )
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.NetworkError) as e:
                last_error = str(e)
                retry_count += 1
                if retry_count <= self.max_retries:
                    delay = self.retry_delay * (2 ** (retry_count - 1))
                    await asyncio.sleep(delay)
                    # Update start position for retry
                    if output_path.exists():
                        start_byte = output_path.stat().st_size
                        state.downloaded_size = start_byte
                        headers["Range"] = f"bytes={start_byte}-"
            except httpx.HTTPStatusError as e:
                last_error = f"HTTP {e.response.status_code}: {e.response.reason_phrase}"
                break
            except Exception as e:
                last_error = str(e)
                break
        
        # Update state with error
        state.error = last_error
        state.updated_at = datetime.now().isoformat()
        state.save(state_path)
        
        return DownloadResult(
            success=False,
            local_path=output_path if output_path.exists() else None,
            total_size=state.total_size,
            downloaded_size=state.downloaded_size,
            resumed=resumed,
            error=last_error,
        )
    
    async def _download_with_progress(
        self,
        url: str,
        output_path: Path,
        state: DownloadState,
        state_path: Path,
        headers: dict[str, str],
        start_byte: int,
        progress_callback: ProgressCallback | None,
    ) -> None:
        """
        Internal method to perform the actual download with progress tracking.
        """
        if not self._client:
            raise RuntimeError("Client not initialized.")
        
        # Open file in append mode if resuming, else write mode
        mode = "ab" if start_byte > 0 else "wb"
        
        async with self._client.stream("GET", url, headers=headers) as response:
            response.raise_for_status()
            
            # Handle 206 Partial Content for resumed downloads
            if response.status_code == 206:
                # Server accepted our range request
                pass
            elif response.status_code == 200 and start_byte > 0:
                # Server doesn't support range, start over
                start_byte = 0
                state.downloaded_size = 0
                mode = "wb"
            
            # Get total size from Content-Range or Content-Length
            if "content-range" in response.headers:
                # Format: "bytes start-end/total"
                content_range = response.headers["content-range"]
                state.total_size = int(content_range.split("/")[1])
            elif "content-length" in response.headers:
                content_length = int(response.headers["content-length"])
                if start_byte > 0:
                    state.total_size = start_byte + content_length
                else:
                    state.total_size = content_length
            
            # Track download speed
            last_time = asyncio.get_event_loop().time()
            last_bytes = state.downloaded_size
            speed = 0.0
            
            with open(output_path, mode) as f:
                async for chunk in response.aiter_bytes(self.chunk_size):
                    f.write(chunk)
                    state.downloaded_size += len(chunk)
                    
                    # Calculate speed
                    current_time = asyncio.get_event_loop().time()
                    time_diff = current_time - last_time
                    if time_diff >= 0.5:  # Update speed every 0.5 seconds
                        bytes_diff = state.downloaded_size - last_bytes
                        speed = bytes_diff / time_diff
                        last_time = current_time
                        last_bytes = state.downloaded_size
                    
                    # Invoke progress callback
                    if progress_callback:
                        progress_callback(
                            state.downloaded_size,
                            state.total_size,
                            speed,
                        )
                    
                    # Save state periodically (every 10MB)
                    if state.downloaded_size % (10 * 1024 * 1024) < self.chunk_size:
                        state.updated_at = datetime.now().isoformat()
                        state.save(state_path)
        
        # Mark as completed
        state.completed = True
        state.updated_at = datetime.now().isoformat()
        state.save(state_path)
    
    async def get_download_state(self, output_path: Path) -> DownloadState | None:
        """
        Get the state of a download.
        
        Args:
            output_path: The target file path
            
        Returns:
            DownloadState if state file exists, None otherwise
        """
        state_path = self._get_state_path(output_path)
        if state_path.exists():
            try:
                return DownloadState.load(state_path)
            except (json.JSONDecodeError, KeyError):
                return None
        return None
    
    async def clear_download_state(self, output_path: Path) -> None:
        """
        Clear the state file for a download.
        
        Useful for forcing a fresh download.
        """
        state_path = self._get_state_path(output_path)
        if state_path.exists():
            state_path.unlink()
        # Also remove partial file
        if output_path.exists():
            output_path.unlink()

    async def compute_checksum(
        self,
        file_path: Path,
        progress_callback: ProgressCallback | None = None,
    ) -> str:
        """
        Compute the BLAKE3 checksum of a file.
        
        Args:
            file_path: Path to the file to hash
            progress_callback: Optional callback for progress updates
                              (bytes_processed, total_bytes, speed)
        
        Returns:
            Hex-encoded BLAKE3 hash string
        """
        import time
        
        hasher = blake3.blake3()
        file_size = file_path.stat().st_size
        processed = 0
        last_time = time.monotonic()
        last_bytes = 0
        speed = 0.0
        
        # Run file I/O in executor to avoid blocking
        def _compute():
            nonlocal processed, last_time, last_bytes, speed
            with open(file_path, "rb") as f:
                while True:
                    chunk = f.read(self.chunk_size)
                    if not chunk:
                        break
                    hasher.update(chunk)
                    processed += len(chunk)
                    
                    # Calculate speed and invoke callback
                    if progress_callback:
                        current_time = time.monotonic()
                        time_diff = current_time - last_time
                        if time_diff >= 0.5:
                            bytes_diff = processed - last_bytes
                            speed = bytes_diff / time_diff
                            last_time = current_time
                            last_bytes = processed
                        progress_callback(processed, file_size, speed)
            
            return hasher.hexdigest()
        
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _compute)

    async def verify_checksum(
        self,
        file_path: Path,
        expected_checksum: str,
        progress_callback: ProgressCallback | None = None,
    ) -> tuple[bool, str]:
        """
        Verify a file's BLAKE3 checksum.
        
        Args:
            file_path: Path to the file to verify
            expected_checksum: Expected checksum in format "blake3:hexhash" or just "hexhash"
            progress_callback: Optional callback for progress updates
        
        Returns:
            Tuple of (is_valid, computed_checksum)
        """
        # Parse expected checksum
        if expected_checksum.startswith("blake3:"):
            expected_hash = expected_checksum[7:]
        else:
            expected_hash = expected_checksum
        
        # Compute actual checksum
        computed_hash = await self.compute_checksum(file_path, progress_callback)
        
        # Compare
        is_valid = computed_hash.lower() == expected_hash.lower()
        return is_valid, computed_hash

    async def download_parallel(
        self,
        tasks: list[DownloadTask],
        max_concurrent: int = 3,
        progress_callback: Callable[[str, int, int, float], None] | None = None,
        skip_completed: bool = True,
    ) -> ParallelDownloadResults:
        """
        Download multiple files in parallel with semaphore control.
        
        Downloads are limited to max_concurrent simultaneous connections
        to avoid overwhelming the network or server.
        
        Args:
            tasks: List of DownloadTask objects to download
            max_concurrent: Maximum number of concurrent downloads (default 3)
            progress_callback: Optional callback for per-file progress updates.
                              Signature: (name_or_path, downloaded, total, speed)
            skip_completed: Whether to skip files that are already downloaded
        
        Returns:
            ParallelDownloadResults with results for each task
            
        Example:
            tasks = [
                DownloadTask(
                    url="https://example.com/file1.zim",
                    output_path=Path("downloads/file1.zim"),
                    name="Wikipedia Medicine",
                ),
                DownloadTask(
                    url="https://example.com/file2.zim", 
                    output_path=Path("downloads/file2.zim"),
                    name="WikiHow",
                ),
            ]
            async with DownloadClient() as client:
                results = await client.download_parallel(tasks, max_concurrent=2)
        """
        if not self._client:
            raise RuntimeError("Client not initialized. Use 'async with' context.")
        
        semaphore = asyncio.Semaphore(max_concurrent)
        results = ParallelDownloadResults()
        
        async def download_with_semaphore(task: DownloadTask) -> tuple[Path, DownloadResult]:
            """Download a single task with semaphore control."""
            display_name = task.name or str(task.output_path.name)
            
            # Check if already completed
            if skip_completed:
                state = await self.get_download_state(task.output_path)
                if state and state.completed and task.output_path.exists():
                    return task.output_path, DownloadResult(
                        success=True,
                        local_path=task.output_path,
                        total_size=state.total_size,
                        downloaded_size=state.downloaded_size,
                        resumed=True,
                    )
            
            async with semaphore:
                # Create per-task progress callback that includes the task name
                task_callback: ProgressCallback | None = None
                if progress_callback:
                    def task_callback(downloaded: int, total: int, speed: float):
                        progress_callback(display_name, downloaded, total, speed)
                
                result = await self.download(
                    url=task.url,
                    output_path=task.output_path,
                    progress_callback=task_callback,
                    verify_checksum=task.checksum,
                )
                
                return task.output_path, result
        
        # Create tasks for all downloads
        download_coroutines = [
            download_with_semaphore(task) for task in tasks
        ]
        
        # Run all downloads concurrently (semaphore limits actual concurrency)
        completed = await asyncio.gather(*download_coroutines, return_exceptions=True)
        
        # Process results
        for item in completed:
            if isinstance(item, Exception):
                # Handle exception - need to find which task it was
                # This is a fallback; ideally exceptions are caught in download()
                results.failed += 1
            else:
                path, result = item
                results.results[path] = result
                
                if result.success:
                    if result.resumed and skip_completed:
                        # Was already completed before this run
                        state = await self.get_download_state(path)
                        if state and state.completed:
                            results.skipped += 1
                        else:
                            results.succeeded += 1
                    else:
                        results.succeeded += 1
                else:
                    results.failed += 1
        
        return results
