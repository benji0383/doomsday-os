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
    generate_doomsday_service,
    generate_doomsday_tui_service,
    generate_first_boot_script,
    generate_first_boot_service,
    generate_getty_override,
    generate_mkosi_conf,
    generate_mkosi_postinst,
)


# --- Test systemd service generation ---

class TestGenerateDoomsdayService:
    """Tests for the main doomsday.service generation."""

    def test_service_contains_exec_start(self):
        """Service should start doomsday serve command."""
        service = generate_doomsday_service()
        assert "ExecStart=/opt/doomsday/doomsday serve --data /opt/doomsday/data" in service

    def test_service_is_simple_type(self):
        """Service should be Type=simple (no separate PID tracking)."""
        service = generate_doomsday_service()
        assert "Type=simple" in service

    def test_service_has_restart(self):
        """Service should restart on failure."""
        service = generate_doomsday_service()
        assert "Restart=always" in service

    def test_service_has_description(self):
        """Service should have a description."""
        service = generate_doomsday_service()
        assert "Description=Doomsday AI Agent System" in service

    def test_service_comes_after_local_fs(self):
        """Service should start after local-fs.target."""
        service = generate_doomsday_service()
        assert "After=local-fs.target" in service

    def test_service_has_memory_limit(self):
        """Service should have memory limit to prevent OOM."""
        service = generate_doomsday_service()
        assert "MemoryMax=" in service


class TestGenerateTuiService:
    """Tests for the TUI service generation."""

    def test_tui_service_runs_doomsday_tui(self):
        """TUI service should run doomsday tui command."""
        service = generate_doomsday_tui_service()
        assert "ExecStart=/opt/doomsday/doomsday tui" in service

    def test_tui_service_requires_main_service(self):
        """TUI service should require the main doomsday service."""
        service = generate_doomsday_tui_service()
        assert "Requires=doomsday.service" in service

    def test_tui_service_runs_on_tty1(self):
        """TUI service should run on tty1."""
        service = generate_doomsday_tui_service()
        assert "TTYPath=/dev/tty1" in service

    def test_tui_service_has_term_env(self):
        """TUI service should set TERM environment variable."""
        service = generate_doomsday_tui_service()
        assert "TERM=xterm-256color" in service


class TestGenerateFirstBootScript:
    """Tests for the first boot script generation."""

    def test_script_is_bash(self):
        """Script should use bash."""
        script = generate_first_boot_script()
        assert script.startswith("#!/bin/bash")

    def test_script_extracts_data_pack(self):
        """Script should extract the data pack."""
        script = generate_first_boot_script()
        assert "tar --zstd" in script
        assert "doomsday-data.tar.zst" in script

    def test_script_creates_marker_file(self):
        """Script should create a marker file to prevent re-running."""
        script = generate_first_boot_script()
        assert ".first_boot_complete" in script

    def test_script_shows_banner(self):
        """Script should show a Doomsday banner."""
        script = generate_first_boot_script()
        assert "Doomsday" in script

    def test_script_verifies_files_exist(self):
        """Script should verify required files exist."""
        script = generate_first_boot_script()
        assert 'if [ ! -f "$BINARY" ]' in script
        assert 'if [ ! -f "$DATA_PACK" ]' in script

    def test_script_creates_data_directory(self):
        """Script should create the data directory."""
        script = generate_first_boot_script()
        assert 'mkdir -p "$DATA_DIR"' in script


class TestGenerateFirstBootService:
    """Tests for the first boot service."""

    def test_first_boot_service_is_oneshot(self):
        """First boot service should be Type=oneshot."""
        service = generate_first_boot_service()
        assert "Type=oneshot" in service

    def test_first_boot_service_has_condition(self):
        """First boot service should have condition to only run once."""
        service = generate_first_boot_service()
        assert "ConditionPathExists=!/opt/doomsday/.first_boot_complete" in service

    def test_first_boot_service_runs_before_main(self):
        """First boot service should run before main doomsday service."""
        service = generate_first_boot_service()
        assert "Before=doomsday.service" in service

    def test_first_boot_service_runs_script(self):
        """First boot service should run the first-boot.sh script."""
        service = generate_first_boot_service()
        assert "ExecStart=/opt/doomsday/first-boot.sh" in service


class TestGenerateMkosiConf:
    """Tests for mkosi configuration generation."""

    def test_mkosi_conf_uses_fedora(self):
        """mkosi config should use Fedora as base."""
        conf = generate_mkosi_conf()
        assert "Distribution=fedora" in conf

    def test_mkosi_conf_is_bootable(self):
        """mkosi config should create a bootable image."""
        conf = generate_mkosi_conf()
        assert "Bootable=yes" in conf

    def test_mkosi_conf_uses_grub(self):
        """mkosi config should use GRUB bootloader."""
        conf = generate_mkosi_conf()
        assert "Bootloader=grub" in conf

    def test_mkosi_conf_includes_systemd(self):
        """mkosi config should include systemd."""
        conf = generate_mkosi_conf()
        assert "systemd" in conf

    def test_mkosi_conf_includes_tar_zstd(self):
        """mkosi config should include tar and zstd for extraction."""
        conf = generate_mkosi_conf()
        assert "tar" in conf
        assert "zstd" in conf


class TestGenerateMkosiPostinst:
    """Tests for mkosi post-install script."""

    def test_postinst_does_not_enable_services(self):
        """Post-install should NOT enable services (done via symlinks in skeleton)."""
        script = generate_mkosi_postinst()
        # Services are enabled via symlinks in the skeleton directory
        # This avoids issues with systemctl in chroot environments
        # Check that there are no actual systemctl enable commands (not just in comments)
        for line in script.split('\n'):
            if line.strip().startswith('#'):
                continue
            assert "systemctl enable " not in line, f"Found systemctl enable in: {line}"

    def test_postinst_creates_doomsday_dir(self):
        """Post-install should create /opt/doomsday."""
        script = generate_mkosi_postinst()
        assert "mkdir -p /opt/doomsday" in script

    def test_postinst_sets_hostname(self):
        """Post-install should set hostname to doomsday."""
        script = generate_mkosi_postinst()
        assert 'echo "doomsday" > /etc/hostname' in script

    def test_postinst_sets_default_target_via_symlink(self):
        """Post-install should set default target via symlink, not systemctl."""
        script = generate_mkosi_postinst()
        # Should use symlink instead of systemctl set-default (doesn't work in chroot)
        assert "ln -sf /usr/lib/systemd/system/multi-user.target /etc/systemd/system/default.target" in script
        # Should NOT use systemctl set-default
        for line in script.split('\n'):
            if line.strip().startswith('#'):
                continue
            assert "systemctl set-default" not in line, f"Found systemctl set-default in: {line}"


class TestGenerateGettyOverride:
    """Tests for getty override generation."""

    def test_getty_override_has_service_section(self):
        """Getty override should have a [Service] section."""
        override = generate_getty_override()
        assert "[Service]" in override


# --- Test ISOBuildOptions ---

class TestISOBuildOptions:
    """Tests for ISOBuildOptions configuration."""

    def test_default_output_path(self, tmp_path: Path):
        """Default output path should be doomsday.iso."""
        options = ISOBuildOptions(
            fat_binary=tmp_path / "doomsday",
            data_pack=tmp_path / "data.tar.zst",
        )
        assert options.output_path == Path("doomsday.iso")

    def test_custom_output_path(self, tmp_path: Path):
        """Should accept custom output path."""
        options = ISOBuildOptions(
            fat_binary=tmp_path / "doomsday",
            data_pack=tmp_path / "data.tar.zst",
            output_path=tmp_path / "custom.iso",
        )
        assert options.output_path == tmp_path / "custom.iso"

    def test_default_volume_label(self, tmp_path: Path):
        """Default volume label should be DOOMSDAY."""
        options = ISOBuildOptions(
            fat_binary=tmp_path / "doomsday",
            data_pack=tmp_path / "data.tar.zst",
        )
        assert options.volume_label == "DOOMSDAY"


# --- Test ISOBuildProgress ---

class TestISOBuildProgress:
    """Tests for build progress tracking."""

    def test_initial_state(self):
        """Progress should start with empty steps."""
        progress = ISOBuildProgress()
        assert len(progress.steps) == 0
        assert progress.current_step_index == 0
        assert progress.total_steps == 0

    def test_current_step_with_empty_steps(self):
        """Current step should be None when no steps."""
        progress = ISOBuildProgress()
        assert progress.current_step is None

    def test_current_step_with_steps(self):
        """Current step should return correct step."""
        step = ISOBuildStep(
            name="test",
            description="Test step",
            stage=ISOBuildStage.VALIDATE,
        )
        progress = ISOBuildProgress(steps=[step], total_steps=1)
        assert progress.current_step == step

    def test_percent_complete_zero(self):
        """Percent complete should be 0 with no steps."""
        progress = ISOBuildProgress()
        assert progress.percent_complete == 0.0

    def test_percent_complete_partial(self):
        """Percent complete should reflect completed steps."""
        steps = [
            ISOBuildStep(
                name="step1",
                description="Step 1",
                stage=ISOBuildStage.VALIDATE,
                status=ISOBuildStatus.COMPLETED,
            ),
            ISOBuildStep(
                name="step2",
                description="Step 2",
                stage=ISOBuildStage.PREPARE,
                status=ISOBuildStatus.PENDING,
            ),
        ]
        progress = ISOBuildProgress(steps=steps, total_steps=2)
        assert progress.percent_complete == 50.0


# --- Test ISOBuilder ---

class TestISOBuilder:
    """Tests for the ISOBuilder class."""

    @pytest.fixture
    def mock_inputs(self, tmp_path: Path):
        """Create mock input files."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("#!/bin/bash\necho 'mock binary'")
        fat_binary.chmod(0o755)

        data_pack = tmp_path / "doomsday-data.tar.zst"
        data_pack.write_bytes(b"mock data pack")

        return fat_binary, data_pack

    def test_builder_init(self, mock_inputs, tmp_path: Path):
        """Builder should initialize with options."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            output_path=tmp_path / "output.iso",
        )
        builder = ISOBuilder(options)
        assert builder.options == options

    def test_builder_progress_callback(self, mock_inputs, tmp_path: Path):
        """Builder should accept progress callback."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
        )
        builder = ISOBuilder(options)

        callback_called = False

        def callback(progress: ISOBuildProgress):
            nonlocal callback_called
            callback_called = True

        builder.set_progress_callback(callback)
        builder._notify_progress()
        assert callback_called

    def test_builder_init_steps(self, mock_inputs, tmp_path: Path):
        """Builder should initialize build steps."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
        )
        builder = ISOBuilder(options)
        builder._init_steps()

        assert len(builder.progress.steps) > 0
        assert builder.progress.total_steps == len(builder.progress.steps)

        # Check step stages
        stages = [s.stage for s in builder.progress.steps]
        assert ISOBuildStage.VALIDATE in stages
        assert ISOBuildStage.PREPARE in stages
        assert ISOBuildStage.ASSEMBLE in stages
        assert ISOBuildStage.BUILD in stages

    @pytest.mark.asyncio
    async def test_validate_inputs_missing_binary(self, tmp_path: Path):
        """Should fail if fat binary doesn't exist."""
        options = ISOBuildOptions(
            fat_binary=tmp_path / "nonexistent",
            data_pack=tmp_path / "data.tar.zst",
        )
        builder = ISOBuilder(options)

        with pytest.raises(FileNotFoundError) as exc_info:
            await builder._step_validate_inputs()
        assert "Fat binary not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_validate_inputs_missing_data_pack(self, mock_inputs, tmp_path: Path):
        """Should fail if data pack doesn't exist."""
        fat_binary, _ = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=tmp_path / "nonexistent.tar.zst",
        )
        builder = ISOBuilder(options)

        with pytest.raises(FileNotFoundError) as exc_info:
            await builder._step_validate_inputs()
        assert "Data pack not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_validate_inputs_not_executable(self, tmp_path: Path):
        """Should fail if fat binary is not executable."""
        fat_binary = tmp_path / "doomsday"
        fat_binary.write_text("not executable")
        # Don't chmod to make it executable

        data_pack = tmp_path / "data.tar.zst"
        data_pack.write_bytes(b"data")

        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
        )
        builder = ISOBuilder(options)

        with pytest.raises(ValueError) as exc_info:
            await builder._step_validate_inputs()
        assert "not executable" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_create_build_dir(self, mock_inputs, tmp_path: Path):
        """Should create build directory structure."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            cache_dir=tmp_path / "cache",
        )
        builder = ISOBuilder(options)

        await builder._step_create_build_dir()

        assert builder._build_dir is not None
        assert builder._build_dir.exists()
        assert (builder._build_dir / "mkosi.skeleton").exists()
        assert (builder._build_dir / "mkosi.extra").exists()
        assert (builder._build_dir / "mkosi.postinst.d").exists()

    @pytest.mark.asyncio
    async def test_write_mkosi_config(self, mock_inputs, tmp_path: Path):
        """Should write mkosi configuration files."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            cache_dir=tmp_path / "cache",
        )
        builder = ISOBuilder(options)

        await builder._step_create_build_dir()
        await builder._step_write_mkosi_config()

        assert (builder._build_dir / "mkosi.conf").exists()
        assert (builder._build_dir / "mkosi.postinst.d" / "50-doomsday.sh").exists()

    @pytest.mark.asyncio
    async def test_write_systemd_services(self, mock_inputs, tmp_path: Path):
        """Should write systemd service files."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            cache_dir=tmp_path / "cache",
        )
        builder = ISOBuilder(options)

        await builder._step_create_build_dir()
        await builder._step_write_systemd_services()

        systemd_dir = builder._build_dir / "mkosi.skeleton" / "etc" / "systemd" / "system"
        assert (systemd_dir / "doomsday.service").exists()
        assert (systemd_dir / "doomsday-tui.service").exists()
        assert (systemd_dir / "doomsday-first-boot.service").exists()
        
        # Check that services are enabled via symlinks
        multi_user_wants = systemd_dir / "multi-user.target.wants"
        assert multi_user_wants.exists()
        assert (multi_user_wants / "doomsday-first-boot.service").is_symlink()
        assert (multi_user_wants / "doomsday.service").is_symlink()
        assert (multi_user_wants / "doomsday-tui.service").is_symlink()

    @pytest.mark.asyncio
    async def test_copy_fat_binary(self, mock_inputs, tmp_path: Path):
        """Should copy fat binary to image."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            cache_dir=tmp_path / "cache",
        )
        builder = ISOBuilder(options)

        await builder._step_create_build_dir()
        await builder._step_copy_fat_binary()

        dest = builder._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "doomsday"
        assert dest.exists()
        assert dest.stat().st_mode & 0o111  # Is executable

    @pytest.mark.asyncio
    async def test_copy_data_pack(self, mock_inputs, tmp_path: Path):
        """Should copy data pack to image."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            cache_dir=tmp_path / "cache",
        )
        builder = ISOBuilder(options)

        await builder._step_create_build_dir()
        await builder._step_copy_data_pack()

        dest = builder._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "doomsday-data.tar.zst"
        assert dest.exists()

    @pytest.mark.asyncio
    async def test_write_boot_scripts(self, mock_inputs, tmp_path: Path):
        """Should write boot scripts."""
        fat_binary, data_pack = mock_inputs
        options = ISOBuildOptions(
            fat_binary=fat_binary,
            data_pack=data_pack,
            cache_dir=tmp_path / "cache",
        )
        builder = ISOBuilder(options)

        await builder._step_create_build_dir()
        await builder._step_write_boot_scripts()

        script = builder._build_dir / "mkosi.skeleton" / "opt" / "doomsday" / "first-boot.sh"
        assert script.exists()
        assert script.stat().st_mode & 0o111  # Is executable


# --- Test ISOBuildResult ---

class TestISOBuildResult:
    """Tests for ISOBuildResult."""

    def test_success_result(self, tmp_path: Path):
        """Should create successful result."""
        result = ISOBuildResult(
            success=True,
            output_path=tmp_path / "test.iso",
            duration_seconds=10.5,
            image_size_bytes=1024 * 1024,
        )
        assert result.success
        assert result.output_path == tmp_path / "test.iso"
        assert result.duration_seconds == 10.5
        assert result.image_size_bytes == 1024 * 1024

    def test_failed_result(self):
        """Should create failed result."""
        result = ISOBuildResult(
            success=False,
            error="Something went wrong",
            duration_seconds=5.0,
        )
        assert not result.success
        assert result.error == "Something went wrong"
        assert result.output_path is None
