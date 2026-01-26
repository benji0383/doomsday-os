"""Tests for the image builder module."""

import tempfile
from pathlib import Path

import pytest

from doomsday.config.schema import DoomsdayConfig, ModelConfig, ZimConfig
from doomsday.image import (
    BuildOptions,
    BuildProgress,
    BuildResult,
    BuildStage,
    BuildStatus,
    BuildStep,
    ImageBuilder,
)


# --- Test fixtures ---

@pytest.fixture
def sample_config() -> DoomsdayConfig:
    """Create a sample configuration for testing."""
    return DoomsdayConfig(
        models=[
            ModelConfig(id="qwen3:1.7b", name="Qwen 3 1.7B", min_ram_gb=2, size_gb=1.4),
        ],
        zim_files=[
            ZimConfig(
                id="wikipedia_en_medicine_mini",
                name="Wikipedia Medicine Mini",
                url="https://example.com/test.zim",
                size_gb=0.1,
            ),
        ],
        active_model_id="qwen3:1.7b",
    )


@pytest.fixture
def build_options(tmp_path: Path) -> BuildOptions:
    """Create build options for testing."""
    return BuildOptions(
        output_path=tmp_path / "test.iso",
        downloads_dir=tmp_path / "downloads",
        cache_dir=tmp_path / "cache",
    )


# --- BuildStep tests ---

class TestBuildStep:
    """Tests for BuildStep dataclass."""
    
    def test_create_step(self):
        """Test creating a build step."""
        step = BuildStep(
            name="test_step",
            description="Test step",
            stage=BuildStage.VALIDATE,
        )
        
        assert step.name == "test_step"
        assert step.description == "Test step"
        assert step.stage == BuildStage.VALIDATE
        assert step.status == BuildStatus.PENDING
        assert step.error is None
        assert step.duration_seconds is None
    
    def test_step_with_error(self):
        """Test a build step with an error."""
        step = BuildStep(
            name="failed_step",
            description="Failed step",
            stage=BuildStage.ASSEMBLE,
            status=BuildStatus.FAILED,
            error="Something went wrong",
        )
        
        assert step.status == BuildStatus.FAILED
        assert step.error == "Something went wrong"


# --- BuildProgress tests ---

class TestBuildProgress:
    """Tests for BuildProgress tracking."""
    
    def test_empty_progress(self):
        """Test empty progress."""
        progress = BuildProgress()
        
        assert progress.steps == []
        assert progress.current_step_index == 0
        assert progress.total_steps == 0
        assert progress.current_step is None
        assert progress.percent_complete == 0.0
    
    def test_progress_with_steps(self):
        """Test progress with steps."""
        steps = [
            BuildStep("step1", "Step 1", BuildStage.VALIDATE, BuildStatus.COMPLETED),
            BuildStep("step2", "Step 2", BuildStage.PREPARE, BuildStatus.RUNNING),
            BuildStep("step3", "Step 3", BuildStage.ASSEMBLE, BuildStatus.PENDING),
        ]
        
        progress = BuildProgress(
            steps=steps,
            current_step_index=1,
            total_steps=3,
        )
        
        assert len(progress.steps) == 3
        assert progress.current_step == steps[1]
        assert progress.percent_complete == pytest.approx(33.33, rel=0.1)
    
    def test_all_steps_completed(self):
        """Test progress when all steps are completed."""
        steps = [
            BuildStep("step1", "Step 1", BuildStage.VALIDATE, BuildStatus.COMPLETED),
            BuildStep("step2", "Step 2", BuildStage.PREPARE, BuildStatus.COMPLETED),
        ]
        
        progress = BuildProgress(steps=steps, total_steps=2)
        
        assert progress.percent_complete == 100.0


# --- BuildResult tests ---

class TestBuildResult:
    """Tests for BuildResult dataclass."""
    
    def test_successful_result(self, tmp_path: Path):
        """Test a successful build result."""
        output_path = tmp_path / "test.iso"
        output_path.write_text("test")
        
        result = BuildResult(
            success=True,
            output_path=output_path,
            duration_seconds=10.5,
            image_size_bytes=1024,
            checksum="abc123",
        )
        
        assert result.success is True
        assert result.output_path == output_path
        assert result.error is None
        assert result.duration_seconds == 10.5
        assert result.image_size_bytes == 1024
        assert result.checksum == "abc123"
    
    def test_failed_result(self):
        """Test a failed build result."""
        result = BuildResult(
            success=False,
            error="Build failed: missing dependencies",
            duration_seconds=5.0,
        )
        
        assert result.success is False
        assert result.output_path is None
        assert result.error == "Build failed: missing dependencies"


# --- BuildOptions tests ---

class TestBuildOptions:
    """Tests for BuildOptions model."""
    
    def test_default_options(self):
        """Test default build options."""
        options = BuildOptions()
        
        assert options.output_path == Path("doomsday.iso")
        assert options.output_format == "iso"
        assert options.compression == "zstd"
        assert options.include_web_ui is True
        assert options.include_tui is True
        assert options.default_interface == "tui"
    
    def test_custom_options(self, tmp_path: Path):
        """Test custom build options."""
        options = BuildOptions(
            output_path=tmp_path / "custom.img",
            output_format="disk",
            compression="xz",
            include_web_ui=False,
            default_interface="gui",
        )
        
        assert options.output_path == tmp_path / "custom.img"
        assert options.output_format == "disk"
        assert options.compression == "xz"
        assert options.include_web_ui is False
        assert options.default_interface == "gui"


# --- ImageBuilder tests ---

class TestImageBuilder:
    """Tests for ImageBuilder class."""
    
    def test_create_builder(self, sample_config: DoomsdayConfig):
        """Test creating an image builder."""
        builder = ImageBuilder(sample_config)
        
        assert builder.config == sample_config
        assert builder.options is not None
        assert isinstance(builder.progress, BuildProgress)
    
    def test_create_builder_with_options(
        self, sample_config: DoomsdayConfig, build_options: BuildOptions
    ):
        """Test creating a builder with custom options."""
        builder = ImageBuilder(sample_config, build_options)
        
        assert builder.options == build_options
    
    def test_init_steps(self, sample_config: DoomsdayConfig):
        """Test that build steps are initialized correctly."""
        builder = ImageBuilder(sample_config)
        builder._init_steps()
        
        assert len(builder.progress.steps) > 0
        assert builder.progress.total_steps == len(builder.progress.steps)
        
        # Check that all stages are represented
        stages = {step.stage for step in builder.progress.steps}
        assert BuildStage.VALIDATE in stages
        assert BuildStage.PREPARE in stages
        assert BuildStage.ASSEMBLE in stages
        assert BuildStage.CONFIGURE in stages
        assert BuildStage.FINALIZE in stages
    
    def test_progress_callback(self, sample_config: DoomsdayConfig):
        """Test that progress callback is called."""
        builder = ImageBuilder(sample_config)
        
        callback_calls = []
        
        def on_progress(progress: BuildProgress):
            callback_calls.append(progress)
        
        builder.set_progress_callback(on_progress)
        builder._init_steps()
        builder._notify_progress()
        
        assert len(callback_calls) == 1
        assert callback_calls[0] is builder.progress
    
    def test_get_build_dir_default(self, sample_config: DoomsdayConfig):
        """Test default build directory."""
        builder = ImageBuilder(sample_config)
        
        build_dir = builder._get_build_dir()
        # Build dir is resolved to an absolute path ending with .doomsday-build
        assert build_dir.name == ".doomsday-build"
        assert build_dir.is_absolute()
    
    def test_get_build_dir_with_cache(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test build directory with cache."""
        options = BuildOptions(cache_dir=tmp_path / "cache")
        builder = ImageBuilder(sample_config, options)
        
        build_dir = builder._get_build_dir()
        assert build_dir == tmp_path / "cache" / "build"
    
    @pytest.mark.asyncio
    async def test_validate_config_fails_no_models(self, tmp_path: Path):
        """Test that validation fails with no models."""
        config = DoomsdayConfig(
            models=[],
            zim_files=[
                ZimConfig(
                    id="test",
                    name="Test",
                    url="https://example.com/test.zim",
                    size_gb=0.1,
                ),
            ],
        )
        
        builder = ImageBuilder(config)
        
        with pytest.raises(ValueError, match="No models configured"):
            await builder._step_validate_config()
    
    @pytest.mark.asyncio
    async def test_validate_config_fails_no_zim(self, sample_config: DoomsdayConfig):
        """Test that validation fails with no ZIM files."""
        sample_config.zim_files = []
        builder = ImageBuilder(sample_config)
        
        with pytest.raises(ValueError, match="No ZIM files configured"):
            await builder._step_validate_config()
    
    @pytest.mark.asyncio
    async def test_validate_config_success(self, sample_config: DoomsdayConfig):
        """Test successful configuration validation."""
        builder = ImageBuilder(sample_config)
        
        # Should not raise
        await builder._step_validate_config()
    
    @pytest.mark.asyncio
    async def test_create_build_dir(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test creating the build directory."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        await builder._step_create_build_dir()
        
        build_dir = builder._get_build_dir()
        assert build_dir.exists()
        assert (build_dir / "mkosi.skeleton").exists()
        assert (build_dir / "mkosi.extra").exists()
    
    def test_generate_mkosi_config(self, sample_config: DoomsdayConfig):
        """Test mkosi configuration generation."""
        builder = ImageBuilder(sample_config)
        
        config = builder._generate_mkosi_config()
        
        assert "[Distribution]" in config
        assert "Distribution=fedora" in config
        assert "[Output]" in config
        assert "[Content]" in config
        assert "Packages=" in config
    
    @pytest.mark.asyncio
    async def test_install_runtime(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test installing the agent runtime."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        # Create build directory first
        await builder._step_create_build_dir()
        
        # Install runtime
        await builder._step_install_runtime()
        
        build_dir = builder._get_build_dir()
        opt_dir = build_dir / "mkosi.extra" / "opt" / "doomsday"
        
        # Check that the directory exists
        assert opt_dir.exists()
        
        # Check that requirements.txt exists
        req_file = opt_dir / "requirements.txt"
        assert req_file.exists()
        
        # Check content of requirements
        requirements = req_file.read_text()
        assert "fastapi" in requirements
        assert "uvicorn" in requirements
        assert "pydantic" in requirements
        assert "httpx" in requirements
        
        # Check for the install marker
        assert (opt_dir / ".install-runtime").exists()
    
    @pytest.mark.asyncio
    async def test_install_tui_placeholder(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test installing TUI when binary doesn't exist (placeholder)."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        # Create build directory first
        await builder._step_create_build_dir()
        
        # Install TUI (will create placeholder since binary doesn't exist)
        await builder._step_install_tui()
        
        build_dir = builder._get_build_dir()
        bin_dir = build_dir / "mkosi.extra" / "usr" / "local" / "bin"
        
        # Check that the TUI file exists
        tui_file = bin_dir / "doomsday-tui"
        assert tui_file.exists()
        
        # Check that it's executable
        import stat
        mode = tui_file.stat().st_mode
        assert mode & stat.S_IXUSR  # User execute bit
    
    @pytest.mark.asyncio
    async def test_write_systemd_services(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test writing systemd service files."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        # Create build directory first
        await builder._step_create_build_dir()
        
        # Write services
        await builder._step_write_systemd_services()
        
        build_dir = builder._get_build_dir()
        systemd_dir = build_dir / "mkosi.extra" / "etc" / "systemd" / "system"
        
        # Check that service files exist
        assert (systemd_dir / "ollama.service").exists()
        assert (systemd_dir / "kiwix.service").exists()
        assert (systemd_dir / "agent-runtime.service").exists()
        assert (systemd_dir / "doomsday-tui.service").exists()
        assert (systemd_dir / "doomsday-first-boot.service").exists()
        assert (systemd_dir / "doomsday-zram.service").exists()
        
        # Check that helper scripts exist
        scripts_dir = build_dir / "mkosi.extra" / "usr" / "local" / "bin"
        assert (scripts_dir / "doomsday-wait-for-services").exists()
        assert (scripts_dir / "doomsday-first-boot").exists()
        assert (scripts_dir / "doomsday-setup-zram").exists()
        
        # Check that first-boot TUI files exist
        assert (scripts_dir / "doomsday-first-boot-tui").exists()
        assert (scripts_dir / "doomsday-select-boot-mode").exists()


class TestPostInstallScript:
    """Tests for the post-install script generation.
    
    These tests validate that the generated script is syntactically correct
    and won't fail during mkosi build.
    """
    
    def test_postinst_script_syntax(self, sample_config: DoomsdayConfig, tmp_path: Path):
        """Test that the postinst script has valid bash syntax."""
        import subprocess
        
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        # Generate the script
        script = builder._generate_postinst_script()
        
        # Write to temp file and check syntax with bash -n
        script_path = tmp_path / "test_postinst.sh"
        script_path.write_text(script)
        
        result = subprocess.run(
            ["bash", "-n", str(script_path)],
            capture_output=True,
            text=True,
        )
        
        assert result.returncode == 0, f"Bash syntax error: {result.stderr}"
    
    def test_postinst_script_no_network_commands(self, sample_config: DoomsdayConfig, tmp_path: Path):
        """Test that the postinst script doesn't use network commands.
        
        mkosi chroot has NO network access, so curl, wget, pip install, etc.
        will all fail.
        """
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        script = builder._generate_postinst_script()
        
        # These commands require network and should NOT be in the script
        forbidden_commands = [
            "curl ",
            "curl\n",
            "wget ",
            "wget\n",
            "pip install",
            "pip3 install",
            "dnf install",
            "yum install",
            "apt install",
            "apt-get install",
            "ollama pull",
            "ollama.com",
            "pypi.org",
        ]
        
        for cmd in forbidden_commands:
            assert cmd not in script, f"Found forbidden network command in postinst: {cmd}"
    
    def test_postinst_script_creates_directories_before_writing(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test that the script creates directories before writing files to them."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        script = builder._generate_postinst_script()
        
        # If we write to /etc/profile.d/, we should create it first
        if "/etc/profile.d/" in script:
            assert "mkdir -p /etc/profile.d" in script, \
                "Script writes to /etc/profile.d/ but doesn't create directory first"
    
    def test_postinst_script_uses_conditional_commands(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test that commands that might fail use || true or similar."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        script = builder._generate_postinst_script()
        
        # systemctl enable commands should have error handling
        # because services might not exist
        lines = script.split('\n')
        for line in lines:
            if 'systemctl enable' in line and '||' not in line and '2>/dev/null' not in line:
                # This is suspicious - might fail if service doesn't exist
                # Allow it if it's in a conditional or has error handling
                if 'if ' not in line and 'then' not in line:
                    assert False, f"systemctl enable without error handling: {line}"
    
    def test_postinst_script_no_useradd(
        self, sample_config: DoomsdayConfig, tmp_path: Path
    ):
        """Test that the script doesn't use useradd - users should be in sysusers.d."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        script = builder._generate_postinst_script()
        
        # useradd/groupadd should NOT be in the script
        # Users must be created via sysusers.d for proper mkosi integration
        assert "useradd" not in script, "Script uses useradd - use sysusers.d instead"
        assert "groupadd" not in script, "Script uses groupadd - use sysusers.d instead"
    
    def test_postinst_has_shebang(self, sample_config: DoomsdayConfig, tmp_path: Path):
        """Test that the script has a proper shebang."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        script = builder._generate_postinst_script()
        
        assert script.startswith("#!/bin/bash"), "Script must start with #!/bin/bash"
    
    def test_postinst_has_set_e(self, sample_config: DoomsdayConfig, tmp_path: Path):
        """Test that the script has set -e for fail-fast behavior."""
        options = BuildOptions(cache_dir=tmp_path)
        builder = ImageBuilder(sample_config, options)
        
        script = builder._generate_postinst_script()
        
        # set -e should be near the top of the script
        assert "set -e" in script, "Script should have 'set -e' for fail-fast behavior"


class TestMkosiConfigurations:
    """Tests for mkosi configuration files (sysusers.d, tmpfiles.d, etc.)."""
    
    def test_sysusers_config_exists(self):
        """Test that sysusers.d configuration is generated."""
        from doomsday.image.mkosi import generate_mkosi_skeleton_structure
        
        skeleton = generate_mkosi_skeleton_structure()
        
        assert "usr/lib/sysusers.d/doomsday.conf" in skeleton, \
            "sysusers.d config must be in skeleton structure"
    
    def test_sysusers_config_has_required_users(self):
        """Test that sysusers.d config defines all required users."""
        from doomsday.image.mkosi import generate_mkosi_skeleton_structure
        
        skeleton = generate_mkosi_skeleton_structure()
        sysusers_conf = skeleton.get("usr/lib/sysusers.d/doomsday.conf", "")
        
        required_users = ["ollama", "kiwix", "doomsday"]
        for user in required_users:
            assert user in sysusers_conf, f"User '{user}' missing from sysusers.d config"
    
    def test_sysusers_config_syntax(self, tmp_path: Path):
        """Test that sysusers.d config has valid syntax."""
        from doomsday.image.mkosi import generate_mkosi_skeleton_structure
        
        skeleton = generate_mkosi_skeleton_structure()
        sysusers_conf = skeleton.get("usr/lib/sysusers.d/doomsday.conf", "")
        
        # Each non-empty, non-comment line should have valid format
        # Format: type name id gecos home shell
        for line in sysusers_conf.split('\n'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            parts = line.split()
            assert len(parts) >= 2, f"Invalid sysusers.d line: {line}"
            
            # First field must be a valid type (u, g, m, etc.)
            valid_types = ['u', 'g', 'm', 'r']
            assert parts[0] in valid_types, f"Invalid sysusers.d type: {parts[0]}"
    
    def test_tmpfiles_config_exists(self):
        """Test that tmpfiles.d configuration is generated."""
        from doomsday.image.mkosi import generate_mkosi_skeleton_structure
        
        skeleton = generate_mkosi_skeleton_structure()
        
        assert "usr/lib/tmpfiles.d/doomsday.conf" in skeleton, \
            "tmpfiles.d config must be in skeleton structure"
    
    def test_tmpfiles_config_has_required_directories(self):
        """Test that tmpfiles.d config defines all required directories."""
        from doomsday.image.mkosi import generate_mkosi_skeleton_structure
        
        skeleton = generate_mkosi_skeleton_structure()
        tmpfiles_conf = skeleton.get("usr/lib/tmpfiles.d/doomsday.conf", "")
        
        required_dirs = [
            "/data",
            "/data/zim",
            "/data/models",
            "/data/conversations",
            "/opt/doomsday",
        ]
        
        for dir_path in required_dirs:
            assert dir_path in tmpfiles_conf, f"Directory '{dir_path}' missing from tmpfiles.d config"
    
    def test_tmpfiles_config_syntax(self, tmp_path: Path):
        """Test that tmpfiles.d config has valid syntax."""
        from doomsday.image.mkosi import generate_mkosi_skeleton_structure
        
        skeleton = generate_mkosi_skeleton_structure()
        tmpfiles_conf = skeleton.get("usr/lib/tmpfiles.d/doomsday.conf", "")
        
        # Each non-empty, non-comment line should have valid format
        # Format: type path mode user group age argument
        for line in tmpfiles_conf.split('\n'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            parts = line.split()
            assert len(parts) >= 3, f"Invalid tmpfiles.d line: {line}"
            
            # First field must be a valid type (d, D, f, F, L, etc.)
            valid_types = ['d', 'D', 'f', 'F', 'L', 'e', 'v', 'q', 'Q', 'p', 'x', 'X', 'r', 'R', 'z', 'Z']
            assert parts[0] in valid_types, f"Invalid tmpfiles.d type: {parts[0]}"
            
            # Second field should be a path
            assert parts[1].startswith('/'), f"Invalid tmpfiles.d path: {parts[1]}"
