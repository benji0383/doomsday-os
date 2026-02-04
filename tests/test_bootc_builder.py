"""
Unit tests for the bootc-based image builder.

These tests verify the BootcImageBuilder class and related components
without requiring actual container builds.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import subprocess

from doomsday.image.bootc_builder import (
    BootcBuildStage,
    BootcBuildStatus,
    BootcBuildStep,
    BootcBuildProgress,
    BootcBuildResult,
    BootcBuildOptions,
    BootcImageBuilder,
)


class TestBootcBuildStep:
    """Tests for BootcBuildStep dataclass."""

    def test_default_status_is_pending(self):
        """Step should default to PENDING status."""
        step = BootcBuildStep(
            name="test_step",
            description="Test step description",
            stage=BootcBuildStage.VALIDATE,
        )
        assert step.status == BootcBuildStatus.PENDING
        assert step.error is None
        assert step.duration_seconds is None

    def test_step_creation_with_all_fields(self):
        """Step can be created with all fields specified."""
        step = BootcBuildStep(
            name="test_step",
            description="Test description",
            stage=BootcBuildStage.CONTAINER_BUILD,
            status=BootcBuildStatus.RUNNING,
            error="Test error",
            duration_seconds=5.0,
        )
        assert step.name == "test_step"
        assert step.description == "Test description"
        assert step.stage == BootcBuildStage.CONTAINER_BUILD
        assert step.status == BootcBuildStatus.RUNNING
        assert step.error == "Test error"
        assert step.duration_seconds == 5.0


class TestBootcBuildProgress:
    """Tests for BootcBuildProgress dataclass."""

    def test_empty_progress(self):
        """Empty progress should have zero completion."""
        progress = BootcBuildProgress()
        assert progress.steps == []
        assert progress.current_step_index == 0
        assert progress.total_steps == 0
        assert progress.current_step is None
        assert progress.percent_complete == 0.0

    def test_current_step_returns_correct_step(self):
        """current_step should return the step at current_step_index."""
        steps = [
            BootcBuildStep(name="step1", description="Step 1", stage=BootcBuildStage.VALIDATE),
            BootcBuildStep(
                name="step2", description="Step 2", stage=BootcBuildStage.CONTAINER_BUILD
            ),
        ]
        progress = BootcBuildProgress(steps=steps, current_step_index=1, total_steps=2)

        assert progress.current_step == steps[1]
        assert progress.current_step.name == "step2"

    def test_current_step_out_of_bounds(self):
        """current_step should return None when index is out of bounds."""
        steps = [BootcBuildStep(name="step1", description="Step 1", stage=BootcBuildStage.VALIDATE)]

        # Index too high
        progress = BootcBuildProgress(steps=steps, current_step_index=5)
        assert progress.current_step is None

        # Negative index
        progress = BootcBuildProgress(steps=steps, current_step_index=-1)
        assert progress.current_step is None

    def test_percent_complete_with_no_steps(self):
        """percent_complete should be 0 when there are no steps."""
        progress = BootcBuildProgress()
        assert progress.percent_complete == 0.0

    def test_percent_complete_calculation(self):
        """percent_complete should calculate correctly."""
        steps = [
            BootcBuildStep(
                name="step1",
                description="Step 1",
                stage=BootcBuildStage.VALIDATE,
                status=BootcBuildStatus.COMPLETED,
            ),
            BootcBuildStep(
                name="step2",
                description="Step 2",
                stage=BootcBuildStage.CONTAINER_BUILD,
                status=BootcBuildStatus.COMPLETED,
            ),
            BootcBuildStep(
                name="step3",
                description="Step 3",
                stage=BootcBuildStage.IMAGE_BUILD,
                status=BootcBuildStatus.PENDING,
            ),
        ]
        progress = BootcBuildProgress(steps=steps, total_steps=3)

        # 2 out of 3 completed = 66.67%
        assert progress.percent_complete == pytest.approx(66.67, rel=0.01)


class TestBootcBuildResult:
    """Tests for BootcBuildResult dataclass."""

    def test_successful_result(self):
        """Successful result should have success=True."""
        result = BootcBuildResult(
            success=True,
            output_path=Path("/output/doomsday.iso"),
            container_image="doomsday-os:latest",
            duration_seconds=120.5,
            image_size_bytes=1024 * 1024 * 1024,  # 1GB
        )
        assert result.success is True
        assert result.error is None
        assert result.output_path == Path("/output/doomsday.iso")
        assert result.container_image == "doomsday-os:latest"
        assert result.duration_seconds == 120.5
        assert result.image_size_bytes == 1073741824

    def test_failed_result(self):
        """Failed result should have success=False and error message."""
        result = BootcBuildResult(
            success=False,
            error="Container build failed",
            duration_seconds=30.0,
        )
        assert result.success is False
        assert result.error == "Container build failed"
        assert result.output_path is None
        assert result.duration_seconds == 30.0


class TestBootcBuildOptions:
    """Tests for BootcBuildOptions model."""

    def test_default_options(self):
        """Options should have sensible defaults."""
        options = BootcBuildOptions(
            fat_binary=Path("./dist/doomsday"),
            data_pack=Path("./dist/doomsday-data.tar.zst"),
        )

        assert options.output_path == Path("doomsday.iso")
        assert options.output_type == "iso"
        assert options.container_tag == "doomsday-os:latest"
        assert options.bootc_builder_image == "quay.io/centos-bootc/bootc-image-builder:latest"
        assert options.containerfile == Path("Containerfile.doomsday")
        assert options.keep_container is False
        assert options.config_file is None
        assert options.cache_dir is None

    def test_custom_options(self):
        """Options can be fully customized."""
        options = BootcBuildOptions(
            fat_binary=Path("/custom/doomsday"),
            data_pack=Path("/custom/data.tar.zst"),
            output_path=Path("/output/custom.iso"),
            output_type="qcow2",
            container_tag="custom:latest",
            bootc_builder_image="custom/builder:latest",
            containerfile=Path("Customfile"),
            config_file=Path("/config/bootc.toml"),
            cache_dir=Path("/cache"),
            keep_container=True,
        )

        assert options.fat_binary == Path("/custom/doomsday")
        assert options.data_pack == Path("/custom/data.tar.zst")
        assert options.output_path == Path("/output/custom.iso")
        assert options.output_type == "qcow2"
        assert options.container_tag == "custom:latest"
        assert options.bootc_builder_image == "custom/builder:latest"
        assert options.containerfile == Path("Customfile")
        assert options.config_file == Path("/config/bootc.toml")
        assert options.cache_dir == Path("/cache")
        assert options.keep_container is True

    def test_output_type_validation(self):
        """Output type should be one of the supported types."""
        # Valid types
        for output_type in ["iso", "qcow2", "raw", "vmdk", "ami"]:
            options = BootcBuildOptions(
                fat_binary=Path("./dist/doomsday"),
                data_pack=Path("./dist/doomsday-data.tar.zst"),
                output_type=output_type,
            )
            assert options.output_type == output_type


class TestBootcImageBuilderInitialization:
    """Tests for BootcImageBuilder initialization."""

    def test_builder_initialization(self):
        """Builder should initialize with options."""
        options = BootcBuildOptions(
            fat_binary=Path("./dist/doomsday"),
            data_pack=Path("./dist/doomsday-data.tar.zst"),
        )
        builder = BootcImageBuilder(options)

        assert builder.options == options
        assert builder.progress.steps == []
        assert builder._progress_callback is None

    def test_set_progress_callback(self):
        """Progress callback should be settable."""
        options = BootcBuildOptions(
            fat_binary=Path("./dist/doomsday"),
            data_pack=Path("./dist/doomsday-data.tar.zst"),
        )
        builder = BootcImageBuilder(options)

        callback = Mock()
        builder.set_progress_callback(callback)

        assert builder._progress_callback == callback


class TestBootcImageBuilderValidation:
    """Tests for input validation step."""

    @pytest.fixture
    def builder(self, tmp_path):
        """Create a builder with temporary paths."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("fake binary")
        fat_binary.chmod(0o755)

        data_pack = tmp_path / "doomsday-data.tar.zst"
        data_pack.write_text("fake data")

        containerfile = tmp_path / "Containerfile.doomsday"
        containerfile.write_text("FROM test")

        options = BootcBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            containerfile=containerfile,
        )
        return BootcImageBuilder(options)

    @pytest.mark.asyncio
    async def test_validate_inputs_success(self, builder):
        """Validation should pass when all inputs exist."""
        # Should not raise
        await builder._step_validate_inputs()

    @pytest.mark.asyncio
    async def test_validate_inputs_missing_fat_binary(self, tmp_path):
        """Validation should fail when fat binary is missing."""
        options = BootcBuildOptions(
            fat_binary=tmp_path / "nonexistent",
            data_pack=tmp_path / "data.tar.zst",
        )
        builder = BootcImageBuilder(options)

        with pytest.raises(FileNotFoundError) as exc_info:
            await builder._step_validate_inputs()

        assert "Fat binary not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_validate_inputs_missing_data_pack(self, tmp_path):
        """Validation should fail when data pack is missing."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("binary")
        fat_binary.chmod(0o755)

        options = BootcBuildOptions(
            fat_binary=fat_binary,
            data_pack=tmp_path / "nonexistent.tar.zst",
        )
        builder = BootcImageBuilder(options)

        with pytest.raises(FileNotFoundError) as exc_info:
            await builder._step_validate_inputs()

        assert "Data pack not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_validate_inputs_not_executable(self, tmp_path):
        """Validation should fail when fat binary is not executable."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("binary")
        # Not executable (no chmod)

        data_pack = tmp_path / "data.tar.zst"
        data_pack.write_text("data")

        options = BootcBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
        )
        builder = BootcImageBuilder(options)

        with pytest.raises(ValueError) as exc_info:
            await builder._step_validate_inputs()

        assert "not executable" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_validate_inputs_missing_containerfile(self, tmp_path):
        """Validation should fail when Containerfile is missing."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("binary")
        fat_binary.chmod(0o755)

        data_pack = tmp_path / "data.tar.zst"
        data_pack.write_text("data")

        options = BootcBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            containerfile=tmp_path / "nonexistent",
        )
        builder = BootcImageBuilder(options)

        with pytest.raises(FileNotFoundError) as exc_info:
            await builder._step_validate_inputs()

        assert "Containerfile not found" in str(exc_info.value)


class TestBootcImageBuilderDependencies:
    """Tests for dependency checking step."""

    @pytest.fixture
    def builder(self):
        """Create a basic builder."""
        options = BootcBuildOptions(
            fat_binary=Path("./dist/doomsday"),
            data_pack=Path("./dist/doomsday-data.tar.zst"),
        )
        return BootcImageBuilder(options)

    @pytest.mark.asyncio
    async def test_check_dependencies_success(self, builder):
        """Should pass when podman is available."""
        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/podman"

            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=0, stdout="version 4.0", stderr="")

                # Should not raise
                await builder._step_check_dependencies()

    @pytest.mark.asyncio
    async def test_check_dependencies_missing_podman(self, builder):
        """Should fail when podman is not installed."""
        with patch("shutil.which") as mock_which:
            mock_which.return_value = None

            with pytest.raises(RuntimeError) as exc_info:
                await builder._step_check_dependencies()

            assert "Missing required tools: podman" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_check_dependencies_podman_not_running(self, builder):
        """Should fail when podman is not running."""
        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/podman"

            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(
                    returncode=1, stdout="", stderr="Cannot connect to Podman"
                )

                with pytest.raises(RuntimeError) as exc_info:
                    await builder._step_check_dependencies()

                assert "Podman is not running" in str(exc_info.value)


class TestBootcImageBuilderContainerBuild:
    """Tests for container build step."""

    @pytest.fixture
    def builder(self, tmp_path):
        """Create a builder with temporary paths."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("binary")
        fat_binary.chmod(0o755)

        data_pack = tmp_path / "doomsday-data.tar.zst"
        data_pack.write_text("data")

        containerfile = tmp_path / "Containerfile.doomsday"
        containerfile.write_text("FROM test")

        options = BootcBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            containerfile=containerfile,
            container_tag="test:latest",
        )
        return BootcImageBuilder(options)

    @pytest.mark.asyncio
    async def test_build_container_success(self, builder):
        """Should build container successfully."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="Success", stderr="")

            # Should not raise
            await builder._step_build_container()

            # Verify podman build was called
            mock_run.assert_called_once()
            call_args = mock_run.call_args[0][0]
            assert call_args[0] == "podman"
            assert call_args[1] == "build"
            assert "-t" in call_args
            assert "test:latest" in call_args

    @pytest.mark.asyncio
    async def test_build_container_failure(self, builder):
        """Should raise error when container build fails."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                returncode=1, stdout="", stderr="Container build failed: no space left"
            )

            with pytest.raises(RuntimeError) as exc_info:
                await builder._step_build_container()

            assert "Container build failed" in str(exc_info.value)


class TestBootcImageBuilderImageBuild:
    """Tests for bootc image build step."""

    @pytest.fixture
    def builder(self, tmp_path):
        """Create a builder with temporary paths."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("binary")
        fat_binary.chmod(0o755)

        data_pack = tmp_path / "doomsday-data.tar.zst"
        data_pack.write_text("data")

        output_dir = tmp_path / "output"
        output_dir.mkdir()

        options = BootcBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            output_path=output_dir / "doomsday.iso",
            container_tag="test:latest",
        )
        return BootcImageBuilder(options)

    @pytest.mark.asyncio
    async def test_build_bootable_image_success(self, builder, tmp_path):
        """Should build bootable image successfully."""
        # Create expected output file
        output_file = tmp_path / "output" / "bootiso" / "test.iso"
        output_file.parent.mkdir(parents=True)
        output_file.write_text("fake iso")

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="Success", stderr="")

            with patch.object(Path, "glob", return_value=[output_file]):
                # Should not raise
                await builder._step_build_bootable_image()

    @pytest.mark.asyncio
    async def test_build_bootable_image_failure(self, builder):
        """Should raise error when bootc build fails."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                returncode=1, stdout="", stderr="bootc-image-builder failed"
            )

            with pytest.raises(RuntimeError) as exc_info:
                await builder._step_build_bootable_image()

            assert "Bootc image build failed" in str(exc_info.value)


class TestBootcImageBuilderFullBuild:
    """Integration tests for the full build process."""

    @pytest.fixture
    def builder(self, tmp_path):
        """Create a builder with all necessary files."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("binary")
        fat_binary.chmod(0o755)

        data_pack = tmp_path / "doomsday-data.tar.zst"
        data_pack.write_text("data")

        containerfile = tmp_path / "Containerfile.doomsday"
        containerfile.write_text("FROM test")

        output_dir = tmp_path / "output"
        output_dir.mkdir()

        options = BootcBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            containerfile=containerfile,
            output_path=output_dir / "doomsday.iso",
            container_tag="test:latest",
        )
        return BootcImageBuilder(options)

    @pytest.mark.asyncio
    async def test_full_build_success(self, builder, tmp_path):
        """Full build should succeed with mocked dependencies."""
        # Create expected output file
        output_file = tmp_path / "output" / "doomsday.iso"
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text("fake iso content")

        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/podman"

            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=0, stdout="Success", stderr="")

                result = await builder.build()

                assert result.success is True
                assert result.error is None
                assert result.container_image == "test:latest"
                assert result.duration_seconds > 0

    @pytest.mark.asyncio
    async def test_full_build_failure(self, builder):
        """Full build should handle failures gracefully."""
        with patch("shutil.which") as mock_which:
            mock_which.return_value = None  # Missing podman

            result = await builder.build()

            assert result.success is False
            assert result.error is not None
            assert "Missing required tools" in result.error

    @pytest.mark.asyncio
    async def test_progress_callback_called(self, builder, tmp_path):
        """Progress callback should be called during build."""
        callback = Mock()
        builder.set_progress_callback(callback)

        # Create expected output file
        output_file = tmp_path / "output" / "doomsday.iso"
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text("fake iso content")

        with patch("shutil.which") as mock_which:
            mock_which.return_value = "/usr/bin/podman"

            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=0, stdout="Success", stderr="")

                await builder.build()

                # Callback should have been called multiple times
                assert callback.call_count > 0

                # Verify progress objects were passed
                for call in callback.call_args_list:
                    progress = call[0][0]
                    assert isinstance(progress, BootcBuildProgress)


class TestBootcImageBuilderCleanup:
    """Tests for cleanup functionality."""

    def test_cleanup_removes_container(self):
        """Cleanup should remove container when keep_container is False."""
        options = BootcBuildOptions(
            fat_binary=Path("./dist/doomsday"),
            data_pack=Path("./dist/doomsday-data.tar.zst"),
            container_tag="test:latest",
            keep_container=False,
        )
        builder = BootcImageBuilder(options)

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)

            builder.cleanup()

            mock_run.assert_called_once()
            call_args = mock_run.call_args[0][0]
            assert call_args == ["podman", "rmi", "test:latest"]

    def test_cleanup_keeps_container_when_requested(self):
        """Cleanup should not remove container when keep_container is True."""
        options = BootcBuildOptions(
            fat_binary=Path("./dist/doomsday"),
            data_pack=Path("./dist/doomsday-data.tar.zst"),
            container_tag="test:latest",
            keep_container=True,
        )
        builder = BootcImageBuilder(options)

        with patch("subprocess.run") as mock_run:
            builder.cleanup()

            # Should not call podman rmi
            mock_run.assert_not_called()


class TestBootcEnums:
    """Tests for enum classes."""

    def test_build_stages(self):
        """Build stages should have expected values."""
        assert BootcBuildStage.VALIDATE == "validate"
        assert BootcBuildStage.CONTAINER_BUILD == "container_build"
        assert BootcBuildStage.IMAGE_BUILD == "image_build"

    def test_build_statuses(self):
        """Build statuses should have expected values."""
        assert BootcBuildStatus.PENDING == "pending"
        assert BootcBuildStatus.RUNNING == "running"
        assert BootcBuildStatus.COMPLETED == "completed"
        assert BootcBuildStatus.FAILED == "failed"
        assert BootcBuildStatus.SKIPPED == "skipped"
