"""
Tests for the download module.

Tests the DownloadClient, DownloadState, and related functionality.
"""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import tempfile

import pytest
import httpx

from doomsday.download.client import (
    DownloadClient,
    DownloadResult,
    DownloadState,
    DownloadTask,
    ParallelDownloadResults,
)
from doomsday.download.progress import (
    DownloadProgress,
    DownloadSummary,
    format_size,
)


# ============================================================================
# DownloadState Tests
# ============================================================================


class TestDownloadState:
    """Tests for DownloadState dataclass."""
    
    def test_to_dict(self):
        """Test serialization to dictionary."""
        state = DownloadState(
            url="https://example.com/file.zim",
            local_path="/tmp/file.zim",
            total_size=1000000,
            downloaded_size=500000,
        )
        
        data = state.to_dict()
        
        assert data["url"] == "https://example.com/file.zim"
        assert data["local_path"] == "/tmp/file.zim"
        assert data["total_size"] == 1000000
        assert data["downloaded_size"] == 500000
        assert data["completed"] is False
    
    def test_from_dict(self):
        """Test deserialization from dictionary."""
        data = {
            "url": "https://example.com/file.zim",
            "local_path": "/tmp/file.zim",
            "total_size": 1000000,
            "downloaded_size": 1000000,
            "checksum": None,
            "started_at": "2026-01-24T10:00:00",
            "updated_at": "2026-01-24T10:05:00",
            "completed": True,
            "error": None,
        }
        
        state = DownloadState.from_dict(data)
        
        assert state.url == "https://example.com/file.zim"
        assert state.completed is True
        assert state.downloaded_size == 1000000
    
    def test_save_and_load(self, tmp_path: Path):
        """Test saving and loading state from disk."""
        state_path = tmp_path / "state.json"
        
        original = DownloadState(
            url="https://example.com/file.zim",
            local_path=str(tmp_path / "file.zim"),
            total_size=2000000,
            downloaded_size=1000000,
            started_at="2026-01-24T10:00:00",
        )
        
        original.save(state_path)
        
        assert state_path.exists()
        
        loaded = DownloadState.load(state_path)
        
        assert loaded.url == original.url
        assert loaded.total_size == original.total_size
        assert loaded.downloaded_size == original.downloaded_size


# ============================================================================
# DownloadResult Tests
# ============================================================================


class TestDownloadResult:
    """Tests for DownloadResult dataclass."""
    
    def test_successful_result(self):
        """Test a successful download result."""
        result = DownloadResult(
            success=True,
            local_path=Path("/tmp/file.zim"),
            total_size=1000000,
            downloaded_size=1000000,
            resumed=False,
        )
        
        assert result.success is True
        assert result.was_resumed is False
        assert result.error is None
    
    def test_failed_result(self):
        """Test a failed download result."""
        result = DownloadResult(
            success=False,
            local_path=None,
            error="Connection timeout",
        )
        
        assert result.success is False
        assert result.local_path is None
        assert result.error == "Connection timeout"
    
    def test_resumed_result(self):
        """Test a resumed download result."""
        result = DownloadResult(
            success=True,
            local_path=Path("/tmp/file.zim"),
            resumed=True,
        )
        
        assert result.was_resumed is True


# ============================================================================
# DownloadClient Tests
# ============================================================================


class TestDownloadClient:
    """Tests for DownloadClient."""
    
    def test_context_manager_required(self):
        """Test that client requires async context."""
        client = DownloadClient()
        
        with pytest.raises(RuntimeError, match="not initialized"):
            asyncio.run(client._get_remote_size("https://example.com"))
    
    @pytest.mark.asyncio
    async def test_get_state_path(self):
        """Test state file path generation."""
        async with DownloadClient() as client:
            output_path = Path("/tmp/file.zim")
            state_path = client._get_state_path(output_path)
            
            assert state_path == Path("/tmp/file.zim.download_state")
    
    @pytest.mark.asyncio
    async def test_download_creates_directory(self, tmp_path: Path):
        """Test that download creates output directory if needed."""
        async with DownloadClient() as client:
            # Mock the HTTP client
            with patch.object(client, "_client") as mock_client:
                # Setup mock for HEAD request
                mock_head_response = MagicMock()
                mock_head_response.headers = {
                    "content-length": "100",
                    "accept-ranges": "bytes",
                }
                mock_head_response.raise_for_status = MagicMock()
                mock_client.head = AsyncMock(return_value=mock_head_response)
                
                # Setup mock for GET (stream) request - simulate failure for simplicity
                mock_client.stream = MagicMock()
                mock_client.stream.return_value.__aenter__ = AsyncMock(
                    side_effect=httpx.ConnectError("Test error")
                )
                
                output_path = tmp_path / "subdir" / "file.zim"
                
                result = await client.download(
                    url="https://example.com/file.zim",
                    output_path=output_path,
                )
                
                # Directory should be created even if download fails
                assert output_path.parent.exists()
    
    @pytest.mark.asyncio
    async def test_clear_download_state(self, tmp_path: Path):
        """Test clearing download state."""
        async with DownloadClient() as client:
            output_path = tmp_path / "file.zim"
            state_path = client._get_state_path(output_path)
            
            # Create dummy files
            output_path.write_bytes(b"partial content")
            state_path.write_text('{"url": "test"}')
            
            await client.clear_download_state(output_path)
            
            assert not output_path.exists()
            assert not state_path.exists()
    
    @pytest.mark.asyncio
    async def test_get_download_state_nonexistent(self, tmp_path: Path):
        """Test getting state for nonexistent download."""
        async with DownloadClient() as client:
            state = await client.get_download_state(tmp_path / "nonexistent.zim")
            assert state is None
    
    @pytest.mark.asyncio
    async def test_get_download_state_existing(self, tmp_path: Path):
        """Test getting state for existing download."""
        async with DownloadClient() as client:
            output_path = tmp_path / "file.zim"
            state_path = client._get_state_path(output_path)
            
            # Create state file
            state = DownloadState(
                url="https://example.com/file.zim",
                local_path=str(output_path),
                total_size=1000000,
                downloaded_size=500000,
            )
            state.save(state_path)
            
            loaded = await client.get_download_state(output_path)
            
            assert loaded is not None
            assert loaded.url == "https://example.com/file.zim"
            assert loaded.downloaded_size == 500000


# ============================================================================
# Progress Helpers Tests
# ============================================================================


class TestFormatSize:
    """Tests for size formatting."""
    
    def test_bytes(self):
        assert format_size(512) == "512 B"
    
    def test_kilobytes(self):
        assert format_size(1024) == "1.0 KB"
        assert format_size(5120) == "5.0 KB"
    
    def test_megabytes(self):
        assert format_size(1024 * 1024) == "1.0 MB"
        assert format_size(500 * 1024 * 1024) == "500.0 MB"
    
    def test_gigabytes(self):
        assert format_size(1024 * 1024 * 1024) == "1.00 GB"
        assert format_size(2 * 1024 * 1024 * 1024) == "2.00 GB"


# ============================================================================
# DownloadSummary Tests
# ============================================================================


class TestDownloadSummary:
    """Tests for DownloadSummary."""
    
    def test_add_download(self):
        """Test adding downloads to summary."""
        summary = DownloadSummary()
        
        summary.add_download("file1.zim", 1000000, status="pending")
        summary.add_download("file2.zim", 2000000, status="completed")
        
        assert len(summary._downloads) == 2
        assert summary._downloads[0]["name"] == "file1.zim"
        assert summary._downloads[1]["status"] == "completed"
    
    def test_update_status(self):
        """Test updating download status."""
        summary = DownloadSummary()
        summary.add_download("file.zim", 1000000)
        
        summary.update_status("file.zim", "downloading")
        
        assert summary._downloads[0]["status"] == "downloading"
        
        summary.update_status("file.zim", "failed", "Connection error")
        
        assert summary._downloads[0]["status"] == "failed"
        assert summary._downloads[0]["error"] == "Connection error"


# ============================================================================
# DownloadProgress Tests
# ============================================================================


class TestDownloadProgress:
    """Tests for DownloadProgress."""
    
    def test_context_manager(self):
        """Test progress display context manager."""
        with DownloadProgress() as progress:
            assert progress._progress is not None
        
        assert progress._progress is None
    
    def test_add_download(self):
        """Test adding a download task."""
        with DownloadProgress() as progress:
            task_id = progress.add_download("test.zim", 1000000)
            
            assert task_id is not None
            assert "test.zim" in progress._tasks
    
    def test_create_callback(self):
        """Test creating a progress callback."""
        with DownloadProgress() as progress:
            task_id = progress.add_download("test.zim", 1000000)
            callback = progress.create_callback(task_id)
            
            # Callback should be callable
            assert callable(callback)
            
            # Calling it should not raise
            callback(500000, 1000000, 1000000.0)
    
    def test_requires_context(self):
        """Test that operations require context."""
        progress = DownloadProgress()
        
        with pytest.raises(RuntimeError, match="not started"):
            progress.add_download("test.zim", 1000000)


# ============================================================================
# Checksum Tests
# ============================================================================


class TestChecksumVerification:
    """Tests for BLAKE3 checksum functionality."""
    
    @pytest.mark.asyncio
    async def test_compute_checksum(self, tmp_path: Path):
        """Test computing BLAKE3 checksum of a file."""
        test_file = tmp_path / "test.bin"
        # Known content with known hash
        content = b"Hello, Doomsday OS!"
        test_file.write_bytes(content)
        
        async with DownloadClient() as client:
            checksum = await client.compute_checksum(test_file)
            
            # Verify it's a 64-character hex string (BLAKE3 output)
            assert len(checksum) == 64
            assert all(c in "0123456789abcdef" for c in checksum)
            
            # Verify consistency (same file = same hash)
            checksum2 = await client.compute_checksum(test_file)
            assert checksum == checksum2
    
    @pytest.mark.asyncio
    async def test_compute_checksum_large_file(self, tmp_path: Path):
        """Test computing checksum of a larger file."""
        test_file = tmp_path / "large.bin"
        # Create a 5MB file with repeating pattern
        content = b"Doomsday OS test data chunk. " * 100000
        test_file.write_bytes(content)
        
        async with DownloadClient() as client:
            checksum = await client.compute_checksum(test_file)
            
            assert len(checksum) == 64
    
    @pytest.mark.asyncio
    async def test_compute_checksum_with_progress(self, tmp_path: Path):
        """Test that progress callback is invoked during checksum computation."""
        test_file = tmp_path / "test.bin"
        content = b"X" * (2 * 1024 * 1024)  # 2MB
        test_file.write_bytes(content)
        
        progress_calls = []
        def progress_callback(downloaded: int, total: int, speed: float):
            progress_calls.append((downloaded, total))
        
        async with DownloadClient() as client:
            await client.compute_checksum(test_file, progress_callback)
            
            # Should have at least one progress call
            assert len(progress_calls) > 0
            # Last call should show complete
            assert progress_calls[-1][0] == len(content)
    
    @pytest.mark.asyncio
    async def test_verify_checksum_valid(self, tmp_path: Path):
        """Test verifying a correct checksum."""
        test_file = tmp_path / "test.bin"
        content = b"Test content for checksum"
        test_file.write_bytes(content)
        
        async with DownloadClient() as client:
            # First compute the actual checksum
            actual_checksum = await client.compute_checksum(test_file)
            
            # Verify with blake3: prefix
            is_valid, computed = await client.verify_checksum(
                test_file, f"blake3:{actual_checksum}"
            )
            assert is_valid is True
            assert computed == actual_checksum
            
            # Verify without prefix
            is_valid, computed = await client.verify_checksum(
                test_file, actual_checksum
            )
            assert is_valid is True
    
    @pytest.mark.asyncio
    async def test_verify_checksum_invalid(self, tmp_path: Path):
        """Test detecting an invalid checksum."""
        test_file = tmp_path / "test.bin"
        content = b"Test content"
        test_file.write_bytes(content)
        
        async with DownloadClient() as client:
            # Use a made-up checksum
            fake_checksum = "a" * 64
            
            is_valid, computed = await client.verify_checksum(
                test_file, f"blake3:{fake_checksum}"
            )
            
            assert is_valid is False
            assert computed != fake_checksum
    
    @pytest.mark.asyncio
    async def test_verify_checksum_case_insensitive(self, tmp_path: Path):
        """Test that checksum comparison is case-insensitive."""
        test_file = tmp_path / "test.bin"
        content = b"Case test"
        test_file.write_bytes(content)
        
        async with DownloadClient() as client:
            actual_checksum = await client.compute_checksum(test_file)
            
            # Test uppercase
            is_valid, _ = await client.verify_checksum(
                test_file, actual_checksum.upper()
            )
            assert is_valid is True
            
            # Test mixed case
            is_valid, _ = await client.verify_checksum(
                test_file, actual_checksum.swapcase()
            )
            assert is_valid is True
    
    @pytest.mark.asyncio
    async def test_download_with_valid_checksum(self, tmp_path: Path):
        """Test download with checksum verification passes."""
        import blake3
        
        async with DownloadClient() as client:
            # Create a mock response content
            test_content = b"Download test content for verification"
            expected_checksum = blake3.blake3(test_content).hexdigest()
            
            # Mock the HTTP client
            with patch.object(client, "_client") as mock_client:
                # Setup HEAD response
                mock_head_response = MagicMock()
                mock_head_response.headers = {
                    "content-length": str(len(test_content)),
                    "accept-ranges": "bytes",
                }
                mock_head_response.raise_for_status = MagicMock()
                mock_client.head = AsyncMock(return_value=mock_head_response)
                
                # Setup GET stream response
                mock_get_response = MagicMock()
                mock_get_response.status_code = 200
                mock_get_response.headers = {"content-length": str(len(test_content))}
                mock_get_response.raise_for_status = MagicMock()
                
                async def mock_aiter_bytes(chunk_size):
                    yield test_content
                
                mock_get_response.aiter_bytes = mock_aiter_bytes
                
                mock_stream_context = MagicMock()
                mock_stream_context.__aenter__ = AsyncMock(return_value=mock_get_response)
                mock_stream_context.__aexit__ = AsyncMock(return_value=None)
                mock_client.stream = MagicMock(return_value=mock_stream_context)
                
                output_path = tmp_path / "verified.bin"
                result = await client.download(
                    url="https://example.com/file.bin",
                    output_path=output_path,
                    verify_checksum=f"blake3:{expected_checksum}",
                )
                
                assert result.success is True
                assert result.error is None
    
    @pytest.mark.asyncio
    async def test_download_with_invalid_checksum_fails(self, tmp_path: Path):
        """Test download with wrong checksum verification fails."""
        async with DownloadClient() as client:
            test_content = b"Content that will fail verification"
            wrong_checksum = "a" * 64  # Definitely wrong
            
            with patch.object(client, "_client") as mock_client:
                mock_head_response = MagicMock()
                mock_head_response.headers = {
                    "content-length": str(len(test_content)),
                    "accept-ranges": "bytes",
                }
                mock_head_response.raise_for_status = MagicMock()
                mock_client.head = AsyncMock(return_value=mock_head_response)
                
                mock_get_response = MagicMock()
                mock_get_response.status_code = 200
                mock_get_response.headers = {"content-length": str(len(test_content))}
                mock_get_response.raise_for_status = MagicMock()
                
                async def mock_aiter_bytes(chunk_size):
                    yield test_content
                
                mock_get_response.aiter_bytes = mock_aiter_bytes
                
                mock_stream_context = MagicMock()
                mock_stream_context.__aenter__ = AsyncMock(return_value=mock_get_response)
                mock_stream_context.__aexit__ = AsyncMock(return_value=None)
                mock_client.stream = MagicMock(return_value=mock_stream_context)
                
                output_path = tmp_path / "failed_verify.bin"
                result = await client.download(
                    url="https://example.com/file.bin",
                    output_path=output_path,
                    verify_checksum=f"blake3:{wrong_checksum}",
                )
                
                assert result.success is False
                assert "Checksum mismatch" in result.error


# ============================================================================
# Parallel Download Tests
# ============================================================================


class TestDownloadTask:
    """Tests for DownloadTask dataclass."""
    
    def test_basic_task(self):
        """Test creating a basic download task."""
        from doomsday.download.client import DownloadTask
        
        task = DownloadTask(
            url="https://example.com/file.zim",
            output_path=Path("/tmp/file.zim"),
        )
        
        assert task.url == "https://example.com/file.zim"
        assert task.output_path == Path("/tmp/file.zim")
        assert task.checksum is None
        assert task.name is None
    
    def test_task_with_name_and_checksum(self):
        """Test task with optional fields."""
        from doomsday.download.client import DownloadTask
        
        task = DownloadTask(
            url="https://example.com/file.zim",
            output_path="/tmp/file.zim",  # String should be converted to Path
            checksum="blake3:abc123",
            name="Wikipedia Medicine",
        )
        
        assert task.output_path == Path("/tmp/file.zim")
        assert task.checksum == "blake3:abc123"
        assert task.name == "Wikipedia Medicine"


class TestParallelDownloadResults:
    """Tests for ParallelDownloadResults dataclass."""
    
    def test_empty_results(self):
        """Test empty results."""
        from doomsday.download.client import ParallelDownloadResults
        
        results = ParallelDownloadResults()
        
        assert results.total == 0
        assert results.succeeded == 0
        assert results.failed == 0
        assert results.skipped == 0
        assert results.all_successful is True
    
    def test_mixed_results(self):
        """Test results with mixed outcomes."""
        from doomsday.download.client import ParallelDownloadResults
        
        results = ParallelDownloadResults(
            succeeded=3,
            failed=1,
            skipped=2,
        )
        
        assert results.total == 6
        assert results.all_successful is False
    
    def test_all_successful(self):
        """Test all successful results."""
        from doomsday.download.client import ParallelDownloadResults
        
        results = ParallelDownloadResults(
            succeeded=5,
            failed=0,
            skipped=2,
        )
        
        assert results.all_successful is True
    
    def test_get_errors(self):
        """Test getting errors from results."""
        from doomsday.download.client import ParallelDownloadResults
        
        results = ParallelDownloadResults()
        results.results = {
            Path("/tmp/good.zim"): DownloadResult(success=True, local_path=Path("/tmp/good.zim")),
            Path("/tmp/bad.zim"): DownloadResult(success=False, error="Connection failed"),
            Path("/tmp/other.zim"): DownloadResult(success=False, error="Timeout"),
        }
        
        errors = results.get_errors()
        
        assert len(errors) == 2
        assert Path("/tmp/bad.zim") in errors
        assert errors[Path("/tmp/bad.zim")] == "Connection failed"


class TestParallelDownloads:
    """Tests for parallel download functionality."""
    
    @pytest.mark.asyncio
    async def test_parallel_download_single_file(self, tmp_path: Path):
        """Test parallel download with a single file."""
        from doomsday.download.client import DownloadTask
        
        async with DownloadClient() as client:
            test_content = b"Test file content"
            
            with patch.object(client, "_client") as mock_client:
                mock_head_response = MagicMock()
                mock_head_response.headers = {
                    "content-length": str(len(test_content)),
                    "accept-ranges": "bytes",
                }
                mock_head_response.raise_for_status = MagicMock()
                mock_client.head = AsyncMock(return_value=mock_head_response)
                
                mock_get_response = MagicMock()
                mock_get_response.status_code = 200
                mock_get_response.headers = {"content-length": str(len(test_content))}
                mock_get_response.raise_for_status = MagicMock()
                
                async def mock_aiter_bytes(chunk_size):
                    yield test_content
                
                mock_get_response.aiter_bytes = mock_aiter_bytes
                
                mock_stream_context = MagicMock()
                mock_stream_context.__aenter__ = AsyncMock(return_value=mock_get_response)
                mock_stream_context.__aexit__ = AsyncMock(return_value=None)
                mock_client.stream = MagicMock(return_value=mock_stream_context)
                
                tasks = [
                    DownloadTask(
                        url="https://example.com/file.zim",
                        output_path=tmp_path / "file.zim",
                        name="Test File",
                    ),
                ]
                
                results = await client.download_parallel(tasks)
                
                assert results.total == 1
                assert results.succeeded == 1
                assert results.failed == 0
                assert results.all_successful is True
    
    @pytest.mark.asyncio
    async def test_parallel_download_multiple_files(self, tmp_path: Path):
        """Test parallel download with multiple files."""
        from doomsday.download.client import DownloadTask
        
        async with DownloadClient() as client:
            test_content = b"Test file content"
            
            with patch.object(client, "_client") as mock_client:
                mock_head_response = MagicMock()
                mock_head_response.headers = {
                    "content-length": str(len(test_content)),
                    "accept-ranges": "bytes",
                }
                mock_head_response.raise_for_status = MagicMock()
                mock_client.head = AsyncMock(return_value=mock_head_response)
                
                mock_get_response = MagicMock()
                mock_get_response.status_code = 200
                mock_get_response.headers = {"content-length": str(len(test_content))}
                mock_get_response.raise_for_status = MagicMock()
                
                async def mock_aiter_bytes(chunk_size):
                    yield test_content
                
                mock_get_response.aiter_bytes = mock_aiter_bytes
                
                mock_stream_context = MagicMock()
                mock_stream_context.__aenter__ = AsyncMock(return_value=mock_get_response)
                mock_stream_context.__aexit__ = AsyncMock(return_value=None)
                mock_client.stream = MagicMock(return_value=mock_stream_context)
                
                tasks = [
                    DownloadTask(
                        url="https://example.com/file1.zim",
                        output_path=tmp_path / "file1.zim",
                        name="File 1",
                    ),
                    DownloadTask(
                        url="https://example.com/file2.zim",
                        output_path=tmp_path / "file2.zim",
                        name="File 2",
                    ),
                    DownloadTask(
                        url="https://example.com/file3.zim",
                        output_path=tmp_path / "file3.zim",
                        name="File 3",
                    ),
                ]
                
                results = await client.download_parallel(tasks, max_concurrent=2)
                
                assert results.total == 3
                assert results.succeeded == 3
                assert results.failed == 0
    
    @pytest.mark.asyncio
    async def test_parallel_download_skip_completed(self, tmp_path: Path):
        """Test that parallel download skips already completed files."""
        from doomsday.download.client import DownloadTask
        
        # Create a completed download state
        output_path = tmp_path / "completed.zim"
        output_path.write_bytes(b"Completed file content")
        state = DownloadState(
            url="https://example.com/completed.zim",
            local_path=str(output_path),
            total_size=22,
            downloaded_size=22,
            completed=True,
        )
        state_path = output_path.with_suffix(output_path.suffix + ".download_state")
        state.save(state_path)
        
        async with DownloadClient() as client:
            with patch.object(client, "_client") as mock_client:
                # HEAD should not be called for completed files
                mock_client.head = AsyncMock()
                mock_client.stream = MagicMock()
                
                tasks = [
                    DownloadTask(
                        url="https://example.com/completed.zim",
                        output_path=output_path,
                        name="Completed File",
                    ),
                ]
                
                results = await client.download_parallel(tasks, skip_completed=True)
                
                assert results.total == 1
                assert results.skipped == 1
                assert results.succeeded == 0
                # HEAD should not have been called since file is complete
                # (technically download() isn't called at all)
    
    @pytest.mark.asyncio 
    async def test_parallel_download_with_progress_callback(self, tmp_path: Path):
        """Test parallel download invokes progress callback."""
        from doomsday.download.client import DownloadTask
        
        async with DownloadClient() as client:
            test_content = b"X" * 1024  # 1KB
            
            with patch.object(client, "_client") as mock_client:
                mock_head_response = MagicMock()
                mock_head_response.headers = {
                    "content-length": str(len(test_content)),
                    "accept-ranges": "bytes",
                }
                mock_head_response.raise_for_status = MagicMock()
                mock_client.head = AsyncMock(return_value=mock_head_response)
                
                mock_get_response = MagicMock()
                mock_get_response.status_code = 200
                mock_get_response.headers = {"content-length": str(len(test_content))}
                mock_get_response.raise_for_status = MagicMock()
                
                async def mock_aiter_bytes(chunk_size):
                    # Yield in two chunks
                    yield test_content[:512]
                    yield test_content[512:]
                
                mock_get_response.aiter_bytes = mock_aiter_bytes
                
                mock_stream_context = MagicMock()
                mock_stream_context.__aenter__ = AsyncMock(return_value=mock_get_response)
                mock_stream_context.__aexit__ = AsyncMock(return_value=None)
                mock_client.stream = MagicMock(return_value=mock_stream_context)
                
                progress_calls = []
                def progress_callback(name: str, downloaded: int, total: int, speed: float):
                    progress_calls.append((name, downloaded, total))
                
                tasks = [
                    DownloadTask(
                        url="https://example.com/file.zim",
                        output_path=tmp_path / "file.zim",
                        name="Test File",
                    ),
                ]
                
                results = await client.download_parallel(
                    tasks,
                    progress_callback=progress_callback,
                )
                
                # Progress callback should have been called
                assert len(progress_calls) > 0
                # All calls should have the correct name
                assert all(call[0] == "Test File" for call in progress_calls)
    
    @pytest.mark.asyncio
    async def test_parallel_download_respects_concurrency_limit(self, tmp_path: Path):
        """Test that semaphore limits concurrent downloads."""
        from doomsday.download.client import DownloadTask
        
        async with DownloadClient() as client:
            # Track concurrent downloads
            concurrent_count = 0
            max_concurrent_observed = 0
            
            original_download = client.download
            
            async def tracked_download(*args, **kwargs):
                nonlocal concurrent_count, max_concurrent_observed
                concurrent_count += 1
                max_concurrent_observed = max(max_concurrent_observed, concurrent_count)
                try:
                    # Simulate some work
                    await asyncio.sleep(0.05)
                    return DownloadResult(success=True)
                finally:
                    concurrent_count -= 1
            
            with patch.object(client, "download", side_effect=tracked_download):
                tasks = [
                    DownloadTask(
                        url=f"https://example.com/file{i}.zim",
                        output_path=tmp_path / f"file{i}.zim",
                    )
                    for i in range(6)
                ]
                
                results = await client.download_parallel(
                    tasks,
                    max_concurrent=2,
                    skip_completed=False,
                )
                
                # Max concurrent should not exceed the limit
                assert max_concurrent_observed <= 2
                assert results.total == 6


# ============================================================================
# OllamaDownloader Tests
# ============================================================================


class TestOllamaDownloader:
    """Tests for OllamaDownloader."""
    
    def test_parse_model_name_with_tag(self):
        """Test parsing model name with explicit tag."""
        from doomsday.download.ollama import OllamaDownloader
        
        downloader = OllamaDownloader()
        name, tag = downloader._parse_model_name("qwen3:1.7b")
        
        assert name == "qwen3"
        assert tag == "1.7b"
    
    def test_parse_model_name_without_tag(self):
        """Test parsing model name without tag defaults to 'latest'."""
        from doomsday.download.ollama import OllamaDownloader
        
        downloader = OllamaDownloader()
        name, tag = downloader._parse_model_name("llama3")
        
        assert name == "llama3"
        assert tag == "latest"
    
    def test_check_ollama_installed(self):
        """Test checking if ollama CLI is installed."""
        from doomsday.download.ollama import check_ollama_installed
        
        # This should return True or False without raising
        result = check_ollama_installed()
        assert isinstance(result, bool)
    
    @pytest.mark.asyncio
    async def test_get_model_info_from_registry(self):
        """Test fetching model info from Ollama registry."""
        from doomsday.download.ollama import OllamaDownloader
        
        async with OllamaDownloader() as downloader:
            info = await downloader.get_model_info("qwen3:1.7b")
            
            assert info.name == "qwen3:1.7b"
            assert info.total_size > 0
            assert len(info.layers) > 0
            
            # Should have model weights layer
            layer_types = [l["mediaType"] for l in info.layers]
            assert any("model" in t for t in layer_types)
    
    @pytest.mark.asyncio
    async def test_model_exists_false_for_nonexistent(self, tmp_path: Path):
        """Test model_exists returns False for non-existent model."""
        from doomsday.download.ollama import OllamaDownloader
        
        # Use custom models dir that doesn't have anything
        downloader = OllamaDownloader(models_dir=tmp_path / "models")
        
        result = await downloader.model_exists("nonexistent:model")
        assert result is False
    
    @pytest.mark.asyncio
    async def test_is_daemon_running(self):
        """Test checking daemon status."""
        from doomsday.download.ollama import OllamaDownloader
        
        async with OllamaDownloader() as downloader:
            result = await downloader.is_daemon_running()
            # Should return bool without raising
            assert isinstance(result, bool)
    
    @pytest.mark.asyncio
    async def test_download_direct_creates_manifest_structure(self, tmp_path: Path):
        """Test that direct download creates correct directory structure."""
        from doomsday.download.ollama import OllamaDownloader
        
        models_dir = tmp_path / "models"
        
        async with OllamaDownloader(models_dir=models_dir) as downloader:
            # Mock the blob download to avoid actual large download
            async def mock_download_blob(url, output_path, expected_size, progress_callback=None):
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(b"mock data")
            
            with patch.object(downloader, "_download_blob", side_effect=mock_download_blob):
                result = await downloader.download_direct("qwen3:1.7b")
            
            # Check structure was created
            manifest_dir = models_dir / "manifests" / "registry.ollama.ai" / "library" / "qwen3"
            blobs_dir = models_dir / "blobs"
            
            assert manifest_dir.exists()
            assert blobs_dir.exists()
            assert (manifest_dir / "1.7b").exists()

