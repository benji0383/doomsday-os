"""
Unit tests for the build-bootc CLI command.

These tests verify the CLI interface for the bootc build command.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock, MagicMock
import asyncio

from typer.testing import CliRunner
from doomsday.cli.main import app


runner = CliRunner()


class TestBuildBootcCLI:
    """Tests for the build-bootc CLI command."""

    def test_command_exists(self):
        """The build-bootc command should exist."""
        result = runner.invoke(app, ["build-bootc", "--help"])
        assert result.exit_code == 0
        assert "bootc" in result.output.lower()

    def test_help_shows_options(self):
        """Help should show all available options."""
        result = runner.invoke(app, ["build-bootc", "--help"])

        # Check for expected options
        assert "--binary" in result.output
        assert "--data" in result.output
        assert "--output" in result.output
        assert "--type" in result.output
        assert "--containerfile" in result.output
        assert "--config" in result.output
        assert "--tag" in result.output
        assert "--keep-container" in result.output

    def test_default_values_in_help(self):
        """Help should show default values."""
        result = runner.invoke(app, ["build-bootc", "--help"])

        assert "./dist/doomsday" in result.output  # default binary
        assert "./dist/doomsday-data.tar.zst" in result.output  # default data
        assert "./dist/doomsday.iso" in result.output  # default output
        assert "iso" in result.output  # default type
        assert "doomsday-os:latest" in result.output  # default tag

    @patch("doomsday.cli.main._build_bootc_async")
    def test_command_calls_async_function(self, mock_async):
        """Command should call the async implementation."""
        mock_async.return_value = AsyncMock()

        result = runner.invoke(
            app,
            [
                "build-bootc",
                "--binary",
                "./custom/doomsday",
                "--data",
                "./custom/data.tar.zst",
                "--output",
                "./custom/output.iso",
                "--type",
                "qcow2",
            ],
        )

        # The async function should be called
        mock_async.assert_called_once()

        # Check the arguments
        call_args = mock_async.call_args
        assert call_args.kwargs["fat_binary_path"] == "./custom/doomsday"
        assert call_args.kwargs["data_pack_path"] == "./custom/data.tar.zst"
        assert call_args.kwargs["output_path"] == "./custom/output.iso"
        assert call_args.kwargs["output_type"] == "qcow2"

    @patch("doomsday.cli.main._build_bootc_async")
    def test_all_options_passed(self, mock_async):
        """All command options should be passed to async function."""
        mock_async.return_value = AsyncMock()

        result = runner.invoke(
            app,
            [
                "build-bootc",
                "--binary",
                "./bin/doomsday",
                "--data",
                "./data/pack.tar.zst",
                "--output",
                "./out/image.iso",
                "--type",
                "vmdk",
                "--containerfile",
                "Customfile",
                "--config",
                "./config/bootc.toml",
                "--tag",
                "myimage:v1",
                "--keep-container",
            ],
        )

        mock_async.assert_called_once()
        call_args = mock_async.call_args

        assert call_args.kwargs["fat_binary_path"] == "./bin/doomsday"
        assert call_args.kwargs["data_pack_path"] == "./data/pack.tar.zst"
        assert call_args.kwargs["output_path"] == "./out/image.iso"
        assert call_args.kwargs["output_type"] == "vmdk"
        assert call_args.kwargs["containerfile"] == "Customfile"
        assert call_args.kwargs["config_file"] == "./config/bootc.toml"
        assert call_args.kwargs["container_tag"] == "myimage:v1"
        assert call_args.kwargs["keep_container"] is True

    @patch("doomsday.cli.main._build_bootc_async")
    def test_short_options_work(self, mock_async):
        """Short option forms should work."""
        mock_async.return_value = AsyncMock()

        result = runner.invoke(
            app,
            [
                "build-bootc",
                "-b",
                "./bin/doomsday",
                "-d",
                "./data/pack.tar.zst",
                "-o",
                "./out/image.iso",
                "-t",
                "raw",
            ],
        )

        mock_async.assert_called_once()
        call_args = mock_async.call_args

        assert call_args.kwargs["fat_binary_path"] == "./bin/doomsday"
        assert call_args.kwargs["data_pack_path"] == "./data/pack.tar.zst"
        assert call_args.kwargs["output_path"] == "./out/image.iso"
        assert call_args.kwargs["output_type"] == "raw"


class TestBuildBootcAsync:
    """Tests for the _build_bootc_async function."""

    def test_async_imports(self):
        """Test that the async function can be imported."""
        from doomsday.cli.main import _build_bootc_async

        assert callable(_build_bootc_async)


class TestBuildBootcOutputTypes:
    """Tests for different output types."""

    @pytest.mark.parametrize("output_type", ["iso", "qcow2", "raw", "vmdk", "ami"])
    @patch("doomsday.cli.main._build_bootc_async")
    def test_all_output_types_accepted(self, mock_async, output_type):
        """All supported output types should be accepted."""
        mock_async.return_value = AsyncMock()

        result = runner.invoke(
            app,
            [
                "build-bootc",
                "--type",
                output_type,
            ],
        )

        assert result.exit_code == 0
        mock_async.assert_called_once()
        call_args = mock_async.call_args
        assert call_args.kwargs["output_type"] == output_type
