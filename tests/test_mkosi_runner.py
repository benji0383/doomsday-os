"""
Tests for the mkosi runner and ISO generation module.
"""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from doomsday.image.mkosi_runner import (
    HybridIsoCreator,
    MkosiOutputFormat,
    MkosiRunResult,
    MkosiRunner,
    generate_iso_creation_script,
    get_iso_info,
)
from doomsday.image.mkosi import MkosiConfig


class TestMkosiOutputFormat:
    """Tests for MkosiOutputFormat enum."""
    
    def test_output_formats_exist(self):
        """Test that all expected output formats exist."""
        assert MkosiOutputFormat.DISK.value == "disk"
        assert MkosiOutputFormat.DIRECTORY.value == "directory"
        assert MkosiOutputFormat.TAR.value == "tar"
        assert MkosiOutputFormat.CPIO.value == "cpio"
        assert MkosiOutputFormat.UKI.value == "uki"
    
    def test_output_format_is_string_enum(self):
        """Test that output formats are string enums."""
        assert isinstance(MkosiOutputFormat.DISK.value, str)


class TestMkosiRunResult:
    """Tests for MkosiRunResult dataclass."""
    
    def test_success_result(self):
        """Test creating a successful result."""
        result = MkosiRunResult(
            success=True,
            output_path=Path("/path/to/image.iso"),
            stdout="Build complete",
            duration_seconds=120.5,
        )
        assert result.success is True
        assert result.output_path == Path("/path/to/image.iso")
        assert result.error is None
        assert result.duration_seconds == 120.5
    
    def test_failure_result(self):
        """Test creating a failed result."""
        result = MkosiRunResult(
            success=False,
            error="Build failed: dependency missing",
            stderr="Error: package not found",
        )
        assert result.success is False
        assert result.error == "Build failed: dependency missing"
        assert "not found" in result.stderr
    
    def test_default_values(self):
        """Test default values for MkosiRunResult."""
        result = MkosiRunResult(success=True)
        assert result.output_path is None
        assert result.error is None
        assert result.stdout == ""
        assert result.stderr == ""
        assert result.duration_seconds == 0.0


class TestMkosiRunner:
    """Tests for MkosiRunner class."""
    
    def test_runner_initialization(self, tmp_path):
        """Test creating a MkosiRunner."""
        config = MkosiConfig()
        runner = MkosiRunner(
            build_dir=tmp_path,
            config=config,
        )
        assert runner.build_dir == tmp_path
        assert runner.config == config
        assert runner.progress_callback is None
    
    def test_runner_with_progress_callback(self, tmp_path):
        """Test runner with progress callback."""
        config = MkosiConfig()
        callback = MagicMock()
        runner = MkosiRunner(
            build_dir=tmp_path,
            config=config,
            progress_callback=callback,
        )
        runner._notify("test message")
        callback.assert_called_once_with("test message")
    
    def test_check_mkosi_available_found(self, tmp_path):
        """Test checking for mkosi when it's available."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                returncode=0,
                stdout="mkosi 22",
            )
            available, version = runner.check_mkosi_available()
            assert available is True
            assert "mkosi" in version
    
    def test_check_mkosi_available_not_found(self, tmp_path):
        """Test checking for mkosi when it's not installed."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = FileNotFoundError()
            available, error = runner.check_mkosi_available()
            assert available is False
            assert "not found" in error
    
    def test_check_mkosi_available_error(self, tmp_path):
        """Test checking for mkosi when command fails."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                returncode=1,
                stderr="unknown command",
            )
            available, error = runner.check_mkosi_available()
            assert available is False
    
    def test_check_required_tools(self, tmp_path):
        """Test checking for required tools."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        with patch("shutil.which") as mock_which:
            mock_which.side_effect = lambda cmd: f"/usr/bin/{cmd}" if cmd == "mkosi" else None
            tools = runner.check_required_tools()
            assert tools["mkosi"] is True
            assert tools["xorriso"] is False
    
    def test_build_mkosi_command_default(self, tmp_path):
        """Test building default mkosi command."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        cmd = runner._build_mkosi_command(MkosiOutputFormat.DISK)
        
        assert "mkosi" in cmd
        assert "--force" in cmd
        assert "--directory" in cmd
        assert str(tmp_path) in cmd
        assert "build" in cmd
    
    def test_build_mkosi_command_tar(self, tmp_path):
        """Test building mkosi command for TAR output."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        cmd = runner._build_mkosi_command(MkosiOutputFormat.TAR)
        
        assert "--format" in cmd
        assert "tar" in cmd
    
    def test_find_output_file_tar(self, tmp_path):
        """Test finding TAR output file."""
        config = MkosiConfig(image_id="test")
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        # Create output directory and file
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        tar_file = output_dir / "test.tar.zst"
        tar_file.touch()
        
        result = runner._find_output_file(MkosiOutputFormat.TAR)
        assert result == tar_file
    
    def test_find_output_file_disk(self, tmp_path):
        """Test finding disk output file."""
        config = MkosiConfig(image_id="test")
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        raw_file = output_dir / "test.raw"
        raw_file.touch()
        
        result = runner._find_output_file(MkosiOutputFormat.DISK)
        assert result == raw_file
    
    def test_find_output_file_not_found(self, tmp_path):
        """Test when output file doesn't exist."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        result = runner._find_output_file(MkosiOutputFormat.DISK)
        assert result is None


class TestHybridIsoCreator:
    """Tests for HybridIsoCreator class."""
    
    def test_creator_initialization(self, tmp_path):
        """Test creating a HybridIsoCreator."""
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "output.iso"
        
        creator = HybridIsoCreator(
            source_image=source,
            output_path=output,
            volume_label="TEST",
        )
        
        assert creator.source_image == source
        assert creator.output_path == output
        assert creator.volume_label == "TEST"
    
    def test_creator_default_volume_label(self, tmp_path):
        """Test default volume label."""
        creator = HybridIsoCreator(
            source_image=tmp_path,
            output_path=tmp_path / "test.iso",
        )
        assert creator.volume_label == "DOOMSDAY"
    
    def test_check_xorriso_available(self, tmp_path):
        """Test checking for xorriso."""
        creator = HybridIsoCreator(
            source_image=tmp_path,
            output_path=tmp_path / "test.iso",
        )
        
        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/xorriso"
            assert creator.check_xorriso_available() is True
            
            mock_which.return_value = None
            assert creator.check_xorriso_available() is False
    
    def test_build_xorriso_command_basic(self, tmp_path):
        """Test building basic xorriso command."""
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "output.iso"
        
        creator = HybridIsoCreator(
            source_image=source,
            output_path=output,
            volume_label="TESTLABEL",
        )
        
        cmd = creator._build_xorriso_command(None, None)
        
        assert "xorriso" in cmd
        assert "-as" in cmd
        assert "mkisofs" in cmd
        assert "-o" in cmd
        assert str(output) in cmd
        assert "-V" in cmd
        assert "TESTLABEL" in cmd
        assert "-J" in cmd  # Joliet
        assert "-r" in cmd  # Rock Ridge
        assert str(source) in cmd
    
    def test_build_xorriso_command_truncates_long_label(self, tmp_path):
        """Test that volume label is truncated to 32 characters."""
        source = tmp_path / "source"
        source.mkdir()
        
        long_label = "A" * 50
        creator = HybridIsoCreator(
            source_image=source,
            output_path=tmp_path / "output.iso",
            volume_label=long_label,
        )
        
        cmd = creator._build_xorriso_command(None, None)
        
        # Find the -V flag and its value
        v_index = cmd.index("-V")
        label_in_cmd = cmd[v_index + 1]
        assert len(label_in_cmd) == 32


class TestGenerateIsoCreationScript:
    """Tests for generate_iso_creation_script function."""
    
    def test_generates_valid_script(self, tmp_path):
        """Test that a valid shell script is generated."""
        source_dir = tmp_path / "source"
        output_path = tmp_path / "doomsday.iso"
        
        script = generate_iso_creation_script(
            source_dir=source_dir,
            output_path=output_path,
            volume_label="DOOMSDAY",
        )
        
        assert script.startswith("#!/bin/bash")
        assert "mksquashfs" in script
        assert "xorriso" in script
        assert "DOOMSDAY" in script
        assert str(source_dir) in script
        assert str(output_path) in script
    
    def test_script_contains_cleanup(self, tmp_path):
        """Test that script contains cleanup trap."""
        script = generate_iso_creation_script(
            source_dir=tmp_path,
            output_path=tmp_path / "test.iso",
        )
        
        assert "trap" in script
        assert "rm -rf" in script
    
    def test_script_has_error_handling(self, tmp_path):
        """Test that script has error handling."""
        script = generate_iso_creation_script(
            source_dir=tmp_path,
            output_path=tmp_path / "test.iso",
        )
        
        assert "set -e" in script


class TestGetIsoInfo:
    """Tests for get_iso_info function."""
    
    def test_nonexistent_iso(self, tmp_path):
        """Test getting info for non-existent ISO."""
        iso_path = tmp_path / "nonexistent.iso"
        info = get_iso_info(iso_path)
        
        assert info["exists"] is False
        assert info["path"] == str(iso_path)
        assert info["size_bytes"] == 0
    
    def test_existing_iso(self, tmp_path):
        """Test getting info for existing ISO."""
        iso_path = tmp_path / "test.iso"
        iso_path.write_bytes(b"\x00" * 1024 * 1024)  # 1 MB
        
        info = get_iso_info(iso_path)
        
        assert info["exists"] is True
        assert info["size_bytes"] == 1024 * 1024
        assert "1.0 MB" in info["size_human"]
    
    def test_human_readable_sizes(self, tmp_path):
        """Test human-readable size formatting."""
        # Test KB
        kb_iso = tmp_path / "kb.iso"
        kb_iso.write_bytes(b"\x00" * 1024)
        info = get_iso_info(kb_iso)
        assert "KB" in info["size_human"]
        
        # Test small file (bytes)
        b_iso = tmp_path / "b.iso"
        b_iso.write_bytes(b"\x00" * 100)
        info = get_iso_info(b_iso)
        assert "B" in info["size_human"]


class TestMkosiRunnerAsync:
    """Async tests for MkosiRunner."""
    
    @pytest.mark.asyncio
    async def test_build_mkosi_not_available(self, tmp_path):
        """Test build when mkosi is not available."""
        config = MkosiConfig()
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        with patch.object(runner, "check_mkosi_available", return_value=(False, "not found")):
            result = await runner.build()
            
            assert result.success is False
            assert "not available" in result.error
    
    @pytest.mark.asyncio
    async def test_build_success(self, tmp_path):
        """Test successful build."""
        config = MkosiConfig(image_id="test")
        runner = MkosiRunner(build_dir=tmp_path, config=config)
        
        # Create output directory
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        iso_file = output_dir / "test.raw"
        iso_file.touch()
        
        with patch.object(runner, "check_mkosi_available", return_value=(True, "mkosi 22")):
            with patch("asyncio.create_subprocess_exec") as mock_exec:
                mock_process = AsyncMock()
                mock_process.returncode = 0
                mock_process.stdout.readline = AsyncMock(side_effect=[b"", b""])
                mock_process.stderr.readline = AsyncMock(side_effect=[b"", b""])
                mock_process.wait = AsyncMock()
                mock_exec.return_value = mock_process
                
                result = await runner.build()
                
                assert result.success is True
                assert result.output_path == iso_file


class TestHybridIsoCreatorAsync:
    """Async tests for HybridIsoCreator."""
    
    @pytest.mark.asyncio
    async def test_create_iso_xorriso_not_available(self, tmp_path):
        """Test ISO creation when xorriso is not available."""
        source = tmp_path / "source"
        source.mkdir()
        
        creator = HybridIsoCreator(
            source_image=source,
            output_path=tmp_path / "test.iso",
        )
        
        with patch.object(creator, "check_xorriso_available", return_value=False):
            result = await creator.create_iso_with_xorriso()
            
            assert result.success is False
            assert "xorriso not found" in result.error
    
    @pytest.mark.asyncio
    async def test_create_iso_success(self, tmp_path):
        """Test successful ISO creation."""
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "test.iso"
        
        creator = HybridIsoCreator(
            source_image=source,
            output_path=output,
        )
        
        with patch.object(creator, "check_xorriso_available", return_value=True):
            with patch("asyncio.create_subprocess_exec") as mock_exec:
                mock_process = AsyncMock()
                mock_process.returncode = 0
                mock_process.communicate = AsyncMock(return_value=(b"Success", b""))
                mock_exec.return_value = mock_process
                
                # Create the output file (simulating xorriso success)
                output.touch()
                
                result = await creator.create_iso_with_xorriso()
                
                assert result.success is True
                assert result.output_path == output
