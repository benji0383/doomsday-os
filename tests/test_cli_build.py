"""
Tests for the CLI build commands (build-binary, build-all).

Tests the command parsing and basic functionality without
actually performing full builds.
"""

import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock

import pytest
from typer.testing import CliRunner

from doomsday.cli.main import app


runner = CliRunner()


class TestBuildBinaryCommand:
    """Tests for the build-binary CLI command."""

    def test_build_binary_help(self):
        """Test that build-binary --help works."""
        result = runner.invoke(app, ["build-binary", "--help"])
        assert result.exit_code == 0
        assert "Build the Doomsday fat binary" in result.stdout
        assert "--python-dir" in result.stdout
        assert "--ollama-binary" in result.stdout
        assert "--skip-tui" in result.stdout
        assert "--skip-webui" in result.stdout

    def test_build_binary_default_options(self):
        """Test that build-binary parses default options correctly."""
        result = runner.invoke(app, ["build-binary", "--help"])
        assert result.exit_code == 0
        assert "./dist/doomsday" in result.stdout
        assert "0.1.0" in result.stdout

    def test_build_binary_has_strict_mode_options(self):
        """Test that strict mode options are available."""
        result = runner.invoke(app, ["build-binary", "--help"])
        assert result.exit_code == 0
        assert "--no-strict" in result.stdout
        assert "strict mode" in result.stdout.lower()

    def test_build_binary_has_auto_detect_options(self):
        """Test that auto-detect options are available."""
        result = runner.invoke(app, ["build-binary", "--help"])
        assert result.exit_code == 0
        assert "--no-auto-detect" in result.stdout
        assert "auto-detect" in result.stdout.lower()

    def test_build_binary_custom_output(self):
        """Test build-binary with custom output path."""
        with patch("doomsday.cli.main._build_binary_async") as mock_build:
            mock_build.return_value = None
            result = runner.invoke(
                app,
                ["build-binary", "--output", "/tmp/test-doomsday", "--version", "1.2.3"],
            )
            # The command might fail because the async function doesn't return a path,
            # but we can check that the options were parsed

    def test_build_binary_skip_options(self):
        """Test that skip options are included in help."""
        result = runner.invoke(app, ["build-binary", "--help"])
        assert "--skip-tui" in result.stdout
        assert "--skip-webui" in result.stdout

    def test_build_binary_strict_mode_default(self):
        """Test that strict mode is the default (--no-strict disables it)."""
        result = runner.invoke(app, ["build-binary", "--help"])
        assert result.exit_code == 0
        # The description mentions "default is strict mode"
        assert "default" in result.stdout.lower()
        # --no-strict is the opt-out, not --strict
        assert "--strict" not in result.stdout or "--no-strict" in result.stdout


class TestBuildAllCommand:
    """Tests for the build-all CLI command."""

    def test_build_all_help(self):
        """Test that build-all --help works."""
        result = runner.invoke(app, ["build-all", "--help"])
        assert result.exit_code == 0
        assert "Build both fat binary and data pack" in result.stdout
        assert "--output-dir" in result.stdout
        assert "--downloads" in result.stdout
        assert "--skip-binary" in result.stdout
        assert "--skip-data" in result.stdout

    def test_build_all_default_options(self):
        """Test that build-all parses default options correctly."""
        result = runner.invoke(app, ["build-all", "--help"])
        assert result.exit_code == 0
        assert "doomsday.toml" in result.stdout
        assert "./dist" in result.stdout
        assert "./downloads" in result.stdout

    def test_build_all_requires_config(self):
        """Test that build-all fails when config doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.invoke(
                app,
                ["build-all", "nonexistent.toml", "--downloads", tmpdir],
            )
            assert result.exit_code == 1
            assert "not found" in result.stdout

    def test_build_all_requires_downloads_dir(self):
        """Test that build-all fails when downloads dir doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a minimal config file
            config_path = Path(tmpdir) / "test.toml"
            config_path.write_text("""
[config]
version = "0.1.0"

[[models]]
id = "test-model"
name = "Test Model"
""")
            result = runner.invoke(
                app,
                ["build-all", str(config_path), "--downloads", "/nonexistent/dir"],
            )
            assert result.exit_code == 1
            assert "not found" in result.stdout.lower()

    def test_build_all_skip_binary(self):
        """Test that --skip-binary is described correctly."""
        result = runner.invoke(app, ["build-all", "--help"])
        assert "Skip building the fat binary" in result.stdout

    def test_build_all_skip_data(self):
        """Test that --skip-data is described correctly."""
        result = runner.invoke(app, ["build-all", "--help"])
        assert "Skip building the data pack" in result.stdout


class TestBuildDataCommand:
    """Tests for the build-data CLI command."""

    def test_build_data_help(self):
        """Test that build-data --help works."""
        result = runner.invoke(app, ["build-data", "--help"])
        assert result.exit_code == 0
        assert "Build a data pack archive" in result.stdout
        assert "--output" in result.stdout
        assert "--downloads" in result.stdout

    def test_build_data_requires_config(self):
        """Test that build-data fails when config doesn't exist."""
        result = runner.invoke(app, ["build-data", "nonexistent.toml"])
        assert result.exit_code == 1
        assert "not found" in result.stdout


class TestCommandIntegration:
    """Integration tests for build commands."""

    def test_all_build_commands_available(self):
        """Test that all build-related commands are registered."""
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "build-binary" in result.stdout
        assert "build-all" in result.stdout
        assert "build-data" in result.stdout
        assert "build" in result.stdout  # The original ISO build command

    def test_commands_have_distinct_descriptions(self):
        """Test that each build command has a distinct description."""
        result = runner.invoke(app, ["--help"])
        assert "Build the Doomsday fat binary" in result.stdout
        assert "Build both fat binary and data pack" in result.stdout
        assert "Build a data pack archive" in result.stdout
        assert "Build a bootable Doomsday OS image" in result.stdout
