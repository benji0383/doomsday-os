"""Tests for the simplified ISO builder module."""

import tempfile
from pathlib import Path

import pytest

from doomsday.image.iso_builder import (
    ISOBuildOptions,
    ISOBuildProgress,
    ISOBuildResult,
    ISOBuildStage,
    ISOBuildStatus,
    ISOBuildStep,
    ISOBuilder,
    generate_autologin_service,
    generate_mkosi_conf,
    generate_mkosi_postinst,
)


# --- Test autologin service generation ---


class TestGenerateAutologinService:
    """Tests for the autologin service that runs boot.sh."""

    def test_service_runs_boot_script(self):
        """Service should run boot.sh with doomsday folder."""
        service = generate_autologin_service()
        assert "/opt/doomsday/boot.sh /opt/doomsday" in service

    def test_service_is_simple_type(self):
        """Service should be Type=simple."""
        service = generate_autologin_service()
        assert "Type=simple" in service

    def test_service_has_tty(self):
        """Service should use tty1."""
        service = generate_autologin_service()
        assert "TTYPath=/dev/tty1" in service

    def test_service_restarts(self):
        """Service should restart on failure."""
        service = generate_autologin_service()
        assert "Restart=always" in service

    def test_service_has_term_env(self):
        """Service should set TERM environment variable."""
        service = generate_autologin_service()
        assert "TERM=xterm-256color" in service

    def test_service_has_home_env(self):
        """Service should set HOME environment variable."""
        service = generate_autologin_service()
        assert "HOME=/root" in service


# --- Test mkosi configuration ---


class TestGenerateMkosiConf:
    """Tests for mkosi configuration generation."""

    def test_mkosi_conf_is_fedora(self):
        """mkosi should build a Fedora image."""
        conf = generate_mkosi_conf()
        assert "Distribution=fedora" in conf

    def test_mkosi_conf_is_bootable(self):
        """Image should be bootable."""
        conf = generate_mkosi_conf()
        assert "Bootable=yes" in conf

    def test_mkosi_conf_includes_tmux(self):
        """Image should include tmux (required for boot.sh)."""
        conf = generate_mkosi_conf()
        assert "tmux" in conf

    def test_mkosi_conf_includes_curl(self):
        """Image should include curl (required for run-tui.sh)."""
        conf = generate_mkosi_conf()
        assert "curl" in conf

    def test_mkosi_conf_includes_tar(self):
        """Image should include tar for extraction."""
        conf = generate_mkosi_conf()
        assert "tar" in conf

    def test_mkosi_conf_includes_zstd(self):
        """Image should include zstd for decompression."""
        conf = generate_mkosi_conf()
        assert "zstd" in conf

    def test_mkosi_conf_includes_pv(self):
        """Image should include pv for progress."""
        conf = generate_mkosi_conf()
        assert "pv" in conf

    def test_mkosi_conf_includes_ncurses(self):
        """Image should include ncurses for TUI."""
        conf = generate_mkosi_conf()
        assert "ncurses" in conf

    def test_mkosi_conf_default_label(self):
        """Default volume label should be DOOMSDAY."""
        conf = generate_mkosi_conf()
        assert "ImageId=doomsday" in conf

    def test_mkosi_conf_custom_label(self):
        """Should accept custom volume label."""
        conf = generate_mkosi_conf(volume_label="CUSTOM")
        # Note: volume_label param doesn't change ImageId currently
        assert "ImageId=doomsday" in conf


class TestGenerateMkosiPostinst:
    """Tests for mkosi post-install script generation."""

    def test_postinst_is_bash(self):
        """Post-install script should be bash."""
        script = generate_mkosi_postinst()
        assert script.startswith("#!/bin/bash")

    def test_postinst_masks_firstboot(self):
        """Post-install should mask systemd-firstboot.service."""
        script = generate_mkosi_postinst()
        assert "systemctl mask systemd-firstboot.service" in script

    def test_postinst_prints_completion(self):
        """Post-install should print completion message."""
        script = generate_mkosi_postinst()
        assert "post-install complete" in script


# --- Test data classes ---


class TestISOBuildStep:
    """Tests for ISOBuildStep data class."""

    def test_step_defaults(self):
        """Step should have correct defaults."""
        step = ISOBuildStep(
            name="test",
            description="Test step",
            stage=ISOBuildStage.VALIDATE,
        )
        assert step.status == ISOBuildStatus.PENDING
        assert step.error is None
        assert step.duration_seconds is None


class TestISOBuildProgress:
    """Tests for ISOBuildProgress tracking."""

    def test_progress_current_step(self):
        """Should return current step based on index."""
        progress = ISOBuildProgress(
            steps=[
                ISOBuildStep("a", "Step A", ISOBuildStage.VALIDATE),
                ISOBuildStep("b", "Step B", ISOBuildStage.PREPARE),
            ],
            current_step_index=1,
            total_steps=2,
        )
        assert progress.current_step is not None
        assert progress.current_step.name == "b"

    def test_progress_percent_complete(self):
        """Should calculate percent complete."""
        step1 = ISOBuildStep("a", "Step A", ISOBuildStage.VALIDATE)
        step1.status = ISOBuildStatus.COMPLETED
        step2 = ISOBuildStep("b", "Step B", ISOBuildStage.PREPARE)

        progress = ISOBuildProgress(
            steps=[step1, step2],
            total_steps=2,
        )
        assert progress.percent_complete == 50.0

    def test_progress_empty_steps(self):
        """Should handle empty steps list."""
        progress = ISOBuildProgress()
        assert progress.current_step is None
        assert progress.percent_complete == 0.0


class TestISOBuildOptions:
    """Tests for ISOBuildOptions model."""

    def test_options_required_fields(self):
        """Should require fat_binary and data_pack."""
        with pytest.raises(Exception):  # Pydantic ValidationError
            ISOBuildOptions(
                fat_binary=None,  # type: ignore
                data_pack=None,  # type: ignore
            )

    def test_options_defaults(self):
        """Should have sensible defaults."""
        options = ISOBuildOptions(
            fat_binary=Path("/fake/binary"),
            data_pack=Path("/fake/data.tar.zst"),
        )
        assert options.output_path == Path("doomsday.iso")
        assert options.volume_label == "DOOMSDAY"
        assert options.keep_build_dir is False


# --- Test ISOBuilder ---


class TestISOBuilder:
    """Tests for the ISOBuilder class."""

    def test_builder_init(self):
        """Builder should initialize with options."""
        options = ISOBuildOptions(
            fat_binary=Path("/fake/binary"),
            data_pack=Path("/fake/data.tar.zst"),
        )
        builder = ISOBuilder(options)
        assert builder.options == options

    def test_builder_progress_callback(self):
        """Builder should accept progress callback."""
        options = ISOBuildOptions(
            fat_binary=Path("/fake/binary"),
            data_pack=Path("/fake/data.tar.zst"),
        )
        builder = ISOBuilder(options)

        callback_called = []

        def callback(progress):
            callback_called.append(progress)

        builder.set_progress_callback(callback)
        builder._notify_progress()

        assert len(callback_called) == 1

    def test_builder_init_steps(self):
        """Builder should initialize build steps."""
        options = ISOBuildOptions(
            fat_binary=Path("/fake/binary"),
            data_pack=Path("/fake/data.tar.zst"),
        )
        builder = ISOBuilder(options)
        builder._init_steps()

        assert len(builder.progress.steps) > 0
        assert builder.progress.total_steps == len(builder.progress.steps)

        # Check key steps exist
        step_names = [s.name for s in builder.progress.steps]
        assert "validate_inputs" in step_names
        assert "copy_fat_binary" in step_names
        assert "copy_data_pack" in step_names
        assert "copy_boot_scripts" in step_names
        assert "run_mkosi" in step_names


class TestISOBuilderValidation:
    """Tests for ISOBuilder input validation."""

    @pytest.mark.asyncio
    async def test_validate_missing_binary(self):
        """Should fail if fat binary doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create fake data pack but not binary
            data_pack = Path(tmpdir) / "data.tar.zst"
            data_pack.touch()

            options = ISOBuildOptions(
                fat_binary=Path(tmpdir) / "doomsday",  # doesn't exist
                data_pack=data_pack,
            )
            builder = ISOBuilder(options)
            builder._init_steps()

            with pytest.raises(FileNotFoundError, match="Fat binary not found"):
                await builder._step_validate_inputs()

    @pytest.mark.asyncio
    async def test_validate_missing_data_pack(self):
        """Should fail if data pack doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create fake binary but not data pack
            binary = Path(tmpdir) / "doomsday"
            binary.touch()
            binary.chmod(0o755)

            options = ISOBuildOptions(
                fat_binary=binary,
                data_pack=Path(tmpdir) / "data.tar.zst",  # doesn't exist
            )
            builder = ISOBuilder(options)
            builder._init_steps()

            with pytest.raises(FileNotFoundError, match="Data pack not found"):
                await builder._step_validate_inputs()

    @pytest.mark.asyncio
    async def test_validate_binary_not_executable(self):
        """Should fail if fat binary is not executable."""
        with tempfile.TemporaryDirectory() as tmpdir:
            binary = Path(tmpdir) / "doomsday"
            binary.touch()
            binary.chmod(0o644)  # Not executable

            data_pack = Path(tmpdir) / "data.tar.zst"
            data_pack.touch()

            options = ISOBuildOptions(
                fat_binary=binary,
                data_pack=data_pack,
            )
            builder = ISOBuilder(options)
            builder._init_steps()

            with pytest.raises(ValueError, match="not executable"):
                await builder._step_validate_inputs()


class TestISOBuilderSteps:
    """Tests for individual ISOBuilder steps."""

    @pytest.mark.asyncio
    async def test_create_build_dir(self):
        """Should create build directory structure."""
        with tempfile.TemporaryDirectory() as tmpdir:
            options = ISOBuildOptions(
                fat_binary=Path("/fake/binary"),
                data_pack=Path("/fake/data.tar.zst"),
                cache_dir=Path(tmpdir),
            )
            builder = ISOBuilder(options)
            await builder._step_create_build_dir()

            assert builder._build_dir is not None
            assert (builder._build_dir / "mkosi.skeleton" / "opt" / "doomsday").exists()
            assert (builder._build_dir / "mkosi.skeleton" / "etc" / "systemd" / "system").exists()
            assert (builder._build_dir / "mkosi.postinst.d").exists()

    @pytest.mark.asyncio
    async def test_create_build_dir_creates_hostname(self):
        """Should create hostname file in skeleton."""
        with tempfile.TemporaryDirectory() as tmpdir:
            options = ISOBuildOptions(
                fat_binary=Path("/fake/binary"),
                data_pack=Path("/fake/data.tar.zst"),
                cache_dir=Path(tmpdir),
            )
            builder = ISOBuilder(options)
            await builder._step_create_build_dir()

            assert builder._build_dir is not None
            hostname_file = builder._build_dir / "mkosi.skeleton" / "etc" / "hostname"
            assert hostname_file.exists()
            assert "doomsday" in hostname_file.read_text()

    @pytest.mark.asyncio
    async def test_create_build_dir_creates_os_release(self):
        """Should create os-release file in skeleton."""
        with tempfile.TemporaryDirectory() as tmpdir:
            options = ISOBuildOptions(
                fat_binary=Path("/fake/binary"),
                data_pack=Path("/fake/data.tar.zst"),
                cache_dir=Path(tmpdir),
            )
            builder = ISOBuilder(options)
            await builder._step_create_build_dir()

            assert builder._build_dir is not None
            os_release_file = builder._build_dir / "mkosi.skeleton" / "etc" / "os-release"
            assert os_release_file.exists()
            content = os_release_file.read_text()
            assert 'NAME="Doomsday OS"' in content
            assert "ID=doomsday" in content

    @pytest.mark.asyncio
    async def test_write_mkosi_config(self):
        """Should write mkosi configuration files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            options = ISOBuildOptions(
                fat_binary=Path("/fake/binary"),
                data_pack=Path("/fake/data.tar.zst"),
                cache_dir=Path(tmpdir),
            )
            builder = ISOBuilder(options)
            await builder._step_create_build_dir()
            await builder._step_write_mkosi_config()

            assert builder._build_dir is not None
            assert (builder._build_dir / "mkosi.conf").exists()
            assert (builder._build_dir / "mkosi.postinst.d" / "50-doomsday.sh").exists()

    @pytest.mark.asyncio
    async def test_copy_fat_binary(self):
        """Should copy fat binary to image."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create fake binary
            binary = Path(tmpdir) / "doomsday"
            binary.write_text("fake binary content")
            binary.chmod(0o755)

            options = ISOBuildOptions(
                fat_binary=binary,
                data_pack=Path("/fake/data.tar.zst"),
                cache_dir=Path(tmpdir) / "build",
            )
            builder = ISOBuilder(options)
            await builder._step_create_build_dir()
            await builder._step_copy_fat_binary()

            assert builder._build_dir is not None
            dest = builder._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "doomsday"
            assert dest.exists()
            assert dest.read_text() == "fake binary content"

    @pytest.mark.asyncio
    async def test_copy_data_pack(self):
        """Should copy data pack to image."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create fake data pack
            data_pack = Path(tmpdir) / "data.tar.zst"
            data_pack.write_text("fake data pack content")

            options = ISOBuildOptions(
                fat_binary=Path("/fake/binary"),
                data_pack=data_pack,
                cache_dir=Path(tmpdir) / "build",
            )
            builder = ISOBuilder(options)
            await builder._step_create_build_dir()
            await builder._step_copy_data_pack()

            assert builder._build_dir is not None
            dest = (
                builder._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "doomsday-data.tar.zst"
            )
            assert dest.exists()
            assert dest.read_text() == "fake data pack content"

    @pytest.mark.asyncio
    async def test_write_autologin_service(self):
        """Should write autologin service and enable it."""
        with tempfile.TemporaryDirectory() as tmpdir:
            options = ISOBuildOptions(
                fat_binary=Path("/fake/binary"),
                data_pack=Path("/fake/data.tar.zst"),
                cache_dir=Path(tmpdir),
            )
            builder = ISOBuilder(options)
            await builder._step_create_build_dir()
            await builder._step_write_autologin_service()

            assert builder._build_dir is not None
            # Check service file exists
            service_file = (
                builder._build_dir
                / "mkosi.skeleton"
                / "etc"
                / "systemd"
                / "system"
                / "doomsday-boot.service"
            )
            assert service_file.exists()
            assert "/opt/doomsday/boot.sh" in service_file.read_text()

            # Check service is enabled via symlink
            symlink = (
                builder._build_dir
                / "mkosi.skeleton"
                / "etc"
                / "systemd"
                / "system"
                / "multi-user.target.wants"
                / "doomsday-boot.service"
            )
            assert (
                symlink.is_symlink()
            )  # Note: symlink.exists() returns False because target doesn't exist yet


class TestISOBuildResult:
    """Tests for ISOBuildResult data class."""

    def test_success_result(self):
        """Should create successful result."""
        result = ISOBuildResult(
            success=True,
            output_path=Path("/output/doomsday.iso"),
            duration_seconds=120.5,
            image_size_bytes=1024 * 1024 * 100,
        )
        assert result.success is True
        assert result.error is None

    def test_failure_result(self):
        """Should create failure result."""
        result = ISOBuildResult(
            success=False,
            error="Build failed: missing dependencies",
        )
        assert result.success is False
        assert result.error is not None
