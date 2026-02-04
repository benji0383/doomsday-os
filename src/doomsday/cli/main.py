"""
Doomsday OS CLI - Main entry point.

This is the primary CLI application for building Doomsday OS images.
"""

import asyncio
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from doomsday.cli.catalog import app as catalog_app

app = typer.Typer(
    name="doomsday",
    help="Build custom, bootable, air-gapped operating systems powered by AI Agents.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

# Register subcommands
app.add_typer(catalog_app, name="catalog")

console = Console()


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        from doomsday import __version__

        console.print(f"[bold cyan]Doomsday OS[/bold cyan] v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show version and exit.",
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    """
    🌑 Doomsday OS - AI Agents for the end of the world.

    Build custom, bootable, offline operating systems powered by AI Agents
    with tool-based retrieval from offline knowledge bases like Wikipedia.
    """
    pass


@app.command()
def init(
    output: str = typer.Option(
        "doomsday.toml",
        "--output",
        "-o",
        help="Output configuration file path.",
    ),
) -> None:
    """
    Initialize a new Doomsday OS configuration.

    Launches an interactive TUI to select:
    - Target hardware specifications (RAM, storage)
    - LLM model based on hardware
    - Knowledge bases (ZIM files) to include
    """
    from pathlib import Path
    from doomsday.cli.init import run_init_wizard

    output_path = Path(output)

    # Check if file already exists
    if output_path.exists():
        from rich.prompt import Confirm

        if not Confirm.ask(
            f"[yellow]File {output} already exists. Overwrite?[/yellow]",
            default=False,
            console=console,
        ):
            console.print("[dim]Cancelled.[/dim]")
            raise typer.Exit()

    run_init_wizard(output_path)


@app.command()
def download(
    config: str = typer.Argument(
        "doomsday.toml",
        help="Path to configuration file.",
    ),
    output_dir: str = typer.Option(
        "./downloads",
        "--output",
        "-o",
        help="Directory to save downloaded files.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Force re-download even if files exist.",
    ),
    zim_only: bool = typer.Option(
        False,
        "--zim-only",
        help="Only download ZIM files, not models.",
    ),
    model_only: bool = typer.Option(
        False,
        "--model-only",
        help="Only download the LLM model, not ZIM files.",
    ),
) -> None:
    """
    Download ZIM files and LLM models.

    Resumes interrupted downloads and verifies checksums.
    """
    asyncio.run(
        _download_async(
            config_path=config,
            output_dir=output_dir,
            force=force,
            zim_only=zim_only,
            model_only=model_only,
        )
    )


def _format_size(size_bytes: int) -> str:
    """Format bytes as human readable size."""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


async def _download_models(models: list, force: bool) -> None:
    """
    Download LLM models directly from the Ollama registry.

    Always uses direct registry download (no daemon required).
    """
    from rich.progress import (
        Progress,
        SpinnerColumn,
        TextColumn,
        BarColumn,
        DownloadColumn,
        TransferSpeedColumn,
    )
    from rich.table import Table
    from doomsday.download import OllamaDownloader

    if not models:
        return

    # Display model download plan
    console.print()
    console.print(
        Panel(
            f"[bold]Downloading {len(models)} LLM model(s)[/bold]\n"
            + "\n".join(f"  • {m.name} ([cyan]{m.id}[/cyan])" for m in models),
            title="[bold magenta]LLM Models[/bold magenta]",
            border_style="magenta",
        )
    )
    console.print()

    # Track results
    results = []

    async with OllamaDownloader() as downloader:
        for model in models:
            model_id = model.id
            model_name = model.name

            # Check if already downloaded
            if not force and await downloader.model_exists(model_id):
                console.print(f"[dim]Skipping (already downloaded): {model_name}[/dim]")
                results.append(
                    {"name": model_name, "id": model_id, "status": "skipped", "error": None}
                )
                continue

            # Get model info for size
            try:
                info = await downloader.get_model_info(model_id)
                total_size = info.total_size
            except Exception as e:
                console.print(f"[red]✗[/red] Failed to get info for {model_name}: {e}")
                results.append(
                    {"name": model_name, "id": model_id, "status": "failed", "error": str(e)}
                )
                continue

            # Download with progress
            with Progress(
                SpinnerColumn(),
                TextColumn("[bold]{task.description}"),
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
                console=console,
            ) as progress:
                task = progress.add_task(f"Downloading {model_name}", total=total_size)

                def make_callback(task_id):
                    def callback(downloaded: int, total: int, speed: float):
                        progress.update(task_id, completed=downloaded, total=total)

                    return callback

                result = await downloader.download_direct(
                    model_id,
                    progress_callback=make_callback(task),
                )

            if result.success:
                console.print(
                    f"[green]✓[/green] Downloaded {model_name} ({_format_size(result.total_size)})"
                )
                results.append(
                    {"name": model_name, "id": model_id, "status": "completed", "error": None}
                )
            else:
                console.print(f"[red]✗[/red] Failed to download {model_name}: {result.error}")
                results.append(
                    {"name": model_name, "id": model_id, "status": "failed", "error": result.error}
                )

    # Summary table
    console.print()
    table = Table(title="Model Download Summary")
    table.add_column("Model", style="cyan")
    table.add_column("Status", justify="center")

    for r in results:
        status_icon = {
            "completed": "[green]✓ Downloaded[/green]",
            "skipped": "[yellow]⏭ Skipped[/yellow]",
            "failed": f"[red]✗ Failed[/red]",
        }.get(r["status"], r["status"])
        table.add_row(r["name"], status_icon)

    console.print(table)


async def _download_ollama_binary(output_dir: Path, force: bool) -> None:
    """
    Download the Ollama binary for bundling into the image.

    For an air-gapped/offline OS, we need to bundle the Ollama binary.
    """
    from rich.progress import (
        Progress,
        SpinnerColumn,
        TextColumn,
        BarColumn,
        DownloadColumn,
        TransferSpeedColumn,
    )
    from doomsday.download import download_ollama_binary

    ollama_path = output_dir / "ollama"

    # Check if already downloaded
    if not force and ollama_path.exists():
        console.print(f"[dim]Skipping (already downloaded): Ollama binary[/dim]")
        return

    console.print()
    console.print("[bold]Downloading Ollama binary for offline use...[/bold]")

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold]{task.description}"),
            BarColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Downloading Ollama", total=None)

            def callback(downloaded: int, total: int, speed: float):
                progress.update(task, completed=downloaded, total=total if total > 0 else None)

            success = await download_ollama_binary(ollama_path, callback)

            if success:
                console.print(
                    f"[green]✓[/green] Downloaded Ollama binary ({_format_size(ollama_path.stat().st_size)})"
                )
            else:
                console.print("[red]✗[/red] Failed to download Ollama binary")
    except Exception as e:
        console.print(f"[red]✗[/red] Failed to download Ollama binary: {e}")


async def _download_async(
    config_path: str,
    output_dir: str,
    force: bool,
    zim_only: bool,
    model_only: bool,
) -> None:
    """Async implementation of the download command."""
    from doomsday.config import load_config
    from doomsday.download import (
        DownloadClient,
        DownloadProgress,
        DownloadSummary,
        OllamaDownloader,
    )

    # Load configuration
    try:
        cfg = load_config(config_path)
    except FileNotFoundError:
        console.print(f"[red]Error:[/red] Configuration file not found: {config_path}")
        console.print("\n[dim]Hint: Create a doomsday.toml file or run 'doomsday init'[/dim]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error loading config:[/red] {e}")
        raise typer.Exit(1)

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Collect ZIM files to download
    downloads = []

    if not model_only:
        for zim in cfg.zim_files:
            file_path = output_path / f"{zim.id}.zim"
            downloads.append(
                {
                    "name": zim.name,
                    "url": zim.url,
                    "path": file_path,
                    "size": int(zim.size_gb * 1024 * 1024 * 1024),
                    "checksum": zim.checksum,
                    "type": "zim",
                }
            )

    # Handle model downloads
    if not zim_only and cfg.models:
        await _download_models(cfg.models, force)

        # Also download Ollama binary for bundling
        await _download_ollama_binary(output_path, force)

    if not downloads:
        if model_only:
            return  # Models already handled above
        console.print("[yellow]No ZIM files configured for download.[/yellow]")
        console.print("\n[dim]Add ZIM files to your doomsday.toml configuration.[/dim]")
        return

    # Display download plan
    console.print()
    console.print(
        Panel(
            f"[bold]Downloading {len(downloads)} file(s)[/bold]\n"
            f"Output directory: [cyan]{output_path.absolute()}[/cyan]",
            title="[bold cyan]Doomsday Download[/bold cyan]",
            border_style="cyan",
        )
    )
    console.print()

    # Create summary tracker
    summary = DownloadSummary(console)
    for dl in downloads:
        summary.add_download(dl["name"], dl["size"])

    # Perform downloads with progress
    async with DownloadClient() as client:
        with DownloadProgress(console) as progress:
            for dl in downloads:
                file_path: Path = dl["path"]

                # Check if already downloaded
                if not force and file_path.exists():
                    state = await client.get_download_state(file_path)
                    if state and state.completed:
                        console.print(f"[dim]Skipping (already downloaded): {dl['name']}[/dim]")
                        summary.update_status(dl["name"], "skipped")
                        continue

                # Add to progress display
                task_id = progress.add_download(
                    dl["name"],
                    dl["size"],
                )

                # Create progress callback
                callback = progress.create_callback(task_id)

                # Download
                summary.update_status(dl["name"], "downloading")
                result = await client.download(
                    url=dl["url"],
                    output_path=file_path,
                    progress_callback=callback,
                    verify_checksum=dl["checksum"] if dl["checksum"] else None,
                )

                if result.success:
                    progress.mark_complete(task_id)
                    summary.update_status(dl["name"], "completed")
                else:
                    progress.mark_error(task_id, result.error or "Unknown error")
                    summary.update_status(dl["name"], "failed", result.error)

    # Display final summary
    console.print()
    summary.display()


@app.command("download-components")
def download_components_cmd(
    components: list[str] = typer.Argument(
        None,
        help="Component IDs to download (python, ollama, kiwix). Downloads all if not specified.",
    ),
    output_dir: str = typer.Option(
        None,
        "--output",
        "-o",
        help="Directory to save downloaded components. Defaults to ~/.cache/doomsday/downloads",
    ),
    extract: bool = typer.Option(
        True,
        "--extract/--no-extract",
        help="Extract components after downloading.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Force re-download even if files exist.",
    ),
    platform: str = typer.Option(
        None,
        "--platform",
        "-p",
        help="Target platform (linux-x86_64, linux-aarch64). Defaults to current platform.",
    ),
) -> None:
    """
    Download binary components for the fat binary build.

    Downloads external dependencies that get bundled into the fat binary:

    - python: Python 3.13 standalone interpreter
    - ollama: LLM server with model management
    - kiwix: kiwix-serve and kiwix-manage binaries

    Example:
        doomsday download-components          # Download all components
        doomsday download-components python   # Download Python only
        doomsday download-components ollama kiwix  # Download specific components
        doomsday download-components --force  # Re-download all
    """
    asyncio.run(
        _download_components_async(
            components=components,
            output_dir=output_dir,
            extract=extract,
            force=force,
            platform=platform,
        )
    )


async def _download_components_async(
    components: list[str] | None,
    output_dir: str | None,
    extract: bool,
    force: bool,
    platform: str | None,
) -> None:
    """Async implementation of download-components command."""
    from rich.progress import (
        Progress,
        SpinnerColumn,
        TextColumn,
        BarColumn,
        DownloadColumn,
        TransferSpeedColumn,
    )
    from rich.table import Table

    from doomsday.download import ComponentDownloader, get_current_platform

    # Determine platform
    if platform is None:
        try:
            platform = get_current_platform()
        except RuntimeError as e:
            console.print(f"[red]Error:[/red] {e}")
            raise typer.Exit(1)

    # Determine cache directory
    cache_dir = Path(output_dir) if output_dir else None

    console.print()
    console.print(
        Panel(
            f"[bold]Downloading Binary Components[/bold]\n\n"
            f"Platform: [cyan]{platform}[/cyan]\n"
            f"Cache: [cyan]{cache_dir or '~/.cache/doomsday/downloads'}[/cyan]\n"
            f"Extract: [cyan]{'Yes' if extract else 'No'}[/cyan]",
            title="[bold magenta]Component Download[/bold magenta]",
            border_style="magenta",
        )
    )
    console.print()

    async with ComponentDownloader(cache_dir=cache_dir, platform=platform) as downloader:
        # Get components to download
        if components:
            component_list = []
            for comp_id in components:
                entry = downloader.get_component(comp_id)
                if entry is None:
                    console.print(
                        f"[red]Error:[/red] Component '{comp_id}' not found for platform '{platform}'"
                    )
                    console.print("[dim]Available components: python, ollama, kiwix[/dim]")
                    raise typer.Exit(1)
                component_list.append(entry)
        else:
            component_list = downloader.get_all_components()

        if not component_list:
            console.print("[yellow]No components found for the specified platform.[/yellow]")
            raise typer.Exit(1)

        # Display download plan
        plan_table = Table(title="Download Plan", title_style="bold cyan")
        plan_table.add_column("Component", style="cyan")
        plan_table.add_column("Version", style="white")
        plan_table.add_column("Size", justify="right", style="green")
        plan_table.add_column("Status", style="yellow")

        total_size = 0
        for comp in component_list:
            is_downloaded = await downloader.is_downloaded(comp)
            is_extracted = await downloader.is_extracted(comp) if extract else False

            if is_extracted and not force:
                status = "✓ Ready"
            elif is_downloaded and not force:
                status = "✓ Downloaded" if not extract else "Needs extraction"
            else:
                status = "To download"
                total_size += comp.size_mb

            plan_table.add_row(
                comp.name,
                comp.version,
                f"{comp.size_mb} MB",
                status,
            )

        console.print(plan_table)
        console.print()

        if total_size > 0:
            console.print(f"Total download size: [bold green]{total_size} MB[/bold green]")
            console.print()

        # Download and extract each component
        results = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[bold]{task.description}"),
            BarColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            console=console,
        ) as progress:
            for comp in component_list:
                # Check if already done
                if not force:
                    if extract and await downloader.is_extracted(comp):
                        console.print(f"[dim]Skipping (already extracted): {comp.name}[/dim]")
                        results.append(
                            {
                                "name": comp.name,
                                "id": comp.id,
                                "status": "skipped",
                                "error": None,
                            }
                        )
                        continue
                    elif not extract and await downloader.is_downloaded(comp):
                        console.print(f"[dim]Skipping (already downloaded): {comp.name}[/dim]")
                        results.append(
                            {
                                "name": comp.name,
                                "id": comp.id,
                                "status": "skipped",
                                "error": None,
                            }
                        )
                        continue

                # Download
                task = progress.add_task(
                    f"Downloading {comp.name}", total=comp.size_mb * 1024 * 1024
                )

                def make_callback(task_id):
                    def callback(downloaded: int, total: int, speed: float):
                        progress.update(
                            task_id,
                            completed=downloaded,
                            total=total if total > 0 else comp.size_mb * 1024 * 1024,
                        )

                    return callback

                result = await downloader.download_component(
                    comp.id,
                    force=force,
                    progress_callback=make_callback(task),
                )

                progress.update(task, completed=comp.size_mb * 1024 * 1024)

                if not result.success:
                    console.print(f"[red]✗[/red] Failed to download {comp.name}: {result.error}")
                    results.append(
                        {
                            "name": comp.name,
                            "id": comp.id,
                            "status": "failed",
                            "error": result.error,
                        }
                    )
                    continue

                # Extract if requested
                if extract:
                    progress.update(task, description=f"Extracting {comp.name}")
                    extract_result = await downloader.extract_component(comp.id, force=force)

                    if not extract_result.success:
                        console.print(
                            f"[red]✗[/red] Failed to extract {comp.name}: {extract_result.error}"
                        )
                        results.append(
                            {
                                "name": comp.name,
                                "id": comp.id,
                                "status": "extract_failed",
                                "error": extract_result.error,
                            }
                        )
                        continue

                    console.print(f"[green]✓[/green] {comp.name} v{comp.version}")
                    if extract_result.binaries:
                        for binary in extract_result.binaries:
                            console.print(f"    [dim]→ {binary}[/dim]")
                    results.append(
                        {
                            "name": comp.name,
                            "id": comp.id,
                            "status": "completed",
                            "error": None,
                            "extract_path": str(extract_result.extract_path),
                        }
                    )
                else:
                    console.print(f"[green]✓[/green] Downloaded {comp.name}")
                    results.append(
                        {
                            "name": comp.name,
                            "id": comp.id,
                            "status": "completed",
                            "error": None,
                        }
                    )

        # Summary
        console.print()
        summary_table = Table(title="Download Summary", title_style="bold cyan")
        summary_table.add_column("Component", style="cyan")
        summary_table.add_column("Status", justify="center")

        for r in results:
            status_icon = {
                "completed": "[green]✓ Complete[/green]",
                "skipped": "[yellow]⏭ Skipped[/yellow]",
                "failed": f"[red]✗ Failed[/red]",
                "extract_failed": f"[red]✗ Extract Failed[/red]",
            }.get(r["status"], r["status"])
            summary_table.add_row(r["name"], status_icon)

        console.print(summary_table)

        # Exit with error if any failed
        failed = sum(1 for r in results if r["status"] in ("failed", "extract_failed"))
        if failed > 0:
            raise typer.Exit(1)


@app.command()
def build(
    config: str = typer.Argument(
        "doomsday.toml",
        help="Path to configuration file.",
    ),
    output: str = typer.Option(
        "doomsday.iso",
        "--output",
        "-o",
        help="Output ISO file path.",
    ),
    downloads_dir: str = typer.Option(
        "./downloads",
        "--downloads",
        "-d",
        help="Directory containing downloaded ZIM files.",
    ),
    format: str = typer.Option(
        "iso",
        "--format",
        "-f",
        help="Output format: iso, disk, or tar.",
    ),
    skip_download_check: bool = typer.Option(
        False,
        "--skip-download-check",
        help="Skip verification of downloaded files.",
    ),
    keep_build_dir: bool = typer.Option(
        False,
        "--keep-build-dir",
        help="Keep the build directory for debugging.",
    ),
) -> None:
    """
    Build a bootable Doomsday OS image.

    Creates a hybrid ISO that can be written to USB or used in a VM.
    Requires ZIM files to be downloaded first (doomsday download).
    """
    asyncio.run(
        _build_async(
            config_path=config,
            output_path=output,
            downloads_dir=downloads_dir,
            output_format=format,
            skip_download_check=skip_download_check,
            keep_build_dir=keep_build_dir,
        )
    )


async def _build_async(
    config_path: str,
    output_path: str,
    downloads_dir: str,
    output_format: str,
    skip_download_check: bool,
    keep_build_dir: bool,
) -> None:
    """Async implementation of the build command."""
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
    from rich.live import Live
    from rich.table import Table

    from doomsday.config import load_config
    from doomsday.image import ImageBuilder, BuildOptions, BuildProgress, BuildStatus

    # Load configuration
    try:
        cfg = load_config(config_path)
    except FileNotFoundError:
        console.print(f"[red]Error:[/red] Configuration file not found: {config_path}")
        console.print("\n[dim]Hint: Create a doomsday.toml file or run 'doomsday init'[/dim]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error loading config:[/red] {e}")
        raise typer.Exit(1)

    # Display build plan
    console.print()
    console.print(
        Panel(
            f"[bold]Building Doomsday OS Image[/bold]\n\n"
            f"Configuration: [cyan]{config_path}[/cyan]\n"
            f"Output: [cyan]{output_path}[/cyan]\n"
            f"Format: [cyan]{output_format}[/cyan]\n\n"
            f"[bold]Content:[/bold]\n"
            f"  Models: {len(cfg.models)} ({', '.join(m.id for m in cfg.models)})\n"
            f"  ZIM files: {len(cfg.zim_files)} ({', '.join(z.id for z in cfg.zim_files)})",
            title="[bold cyan]Doomsday Build[/bold cyan]",
            border_style="cyan",
        )
    )
    console.print()

    # Create build options
    options = BuildOptions(
        output_path=Path(output_path),
        output_format=output_format,
        downloads_dir=Path(downloads_dir),
        skip_checksum=skip_download_check,
        keep_build_dir=keep_build_dir,
    )

    # Create builder
    builder = ImageBuilder(cfg, options)

    # Create progress display
    def render_progress(progress: BuildProgress) -> Table:
        """Render the build progress as a table."""
        table = Table(show_header=True, header_style="bold")
        table.add_column("Step", style="dim")
        table.add_column("Description")
        table.add_column("Status")
        table.add_column("Time")

        for step in progress.steps:
            status_style = {
                BuildStatus.PENDING: "dim",
                BuildStatus.RUNNING: "yellow",
                BuildStatus.COMPLETED: "green",
                BuildStatus.FAILED: "red",
                BuildStatus.SKIPPED: "dim",
            }.get(step.status, "")

            status_icon = {
                BuildStatus.PENDING: "○",
                BuildStatus.RUNNING: "◐",
                BuildStatus.COMPLETED: "✓",
                BuildStatus.FAILED: "✗",
                BuildStatus.SKIPPED: "—",
            }.get(step.status, "?")

            time_str = ""
            if step.duration_seconds is not None:
                time_str = f"{step.duration_seconds:.1f}s"

            table.add_row(
                step.name,
                step.description,
                f"[{status_style}]{status_icon} {step.status.value}[/]",
                time_str,
            )

        return table

    # Run the build with live progress display
    progress_state: BuildProgress | None = None

    def on_progress(progress: BuildProgress) -> None:
        nonlocal progress_state
        progress_state = progress

    builder.set_progress_callback(on_progress)

    # Execute build
    console.print("[bold]Starting build...[/bold]\n")

    result = await builder.build()

    # Display final progress
    if progress_state:
        console.print(render_progress(progress_state))
        console.print()

    # Display result
    if result.success:
        size_mb = result.image_size_bytes / (1024 * 1024) if result.image_size_bytes else 0
        console.print(
            Panel(
                f"[bold green]✓ Build completed successfully![/bold green]\n\n"
                f"Output: [cyan]{result.output_path}[/cyan]\n"
                f"Size: [cyan]{size_mb:.1f} MB[/cyan]\n"
                f"Duration: [cyan]{result.duration_seconds:.1f}s[/cyan]"
                + (f"\nChecksum: [dim]{result.checksum}[/dim]" if result.checksum else ""),
                title="[bold green]Build Complete[/bold green]",
                border_style="green",
            )
        )
    else:
        console.print(
            Panel(
                f"[bold red]✗ Build failed[/bold red]\n\nError: {result.error}",
                title="[bold red]Build Failed[/bold red]",
                border_style="red",
            )
        )
        raise typer.Exit(1)


@app.command()
def serve(
    port: int = typer.Option(
        8000,
        "--port",
        "-p",
        help="Port for the agent runtime API.",
    ),
    host: str = typer.Option(
        "127.0.0.1",
        "--host",
        "-h",
        help="Host to bind to.",
    ),
    ollama_host: str = typer.Option(
        "http://localhost:11434",
        "--ollama-host",
        help="Ollama server URL.",
    ),
    ollama_model: str = typer.Option(
        None,
        "--ollama-model",
        help="Ollama model to use. If not specified, will auto-discover from Ollama.",
    ),
    kiwix_url: str = typer.Option(
        "http://localhost:8080",
        "--kiwix-url",
        help="Kiwix server URL.",
    ),
    reload: bool = typer.Option(
        False,
        "--reload",
        help="Enable auto-reload for development.",
    ),
) -> None:
    """
    Start the agent runtime server (development mode).

    Runs the FastAPI agent runtime for local testing.
    Requires Ollama and Kiwix to be running separately.
    """
    import uvicorn
    import os

    # Set environment variables for the runtime
    os.environ["OLLAMA_HOST"] = ollama_host
    if ollama_model:
        os.environ["OLLAMA_MODEL"] = ollama_model
    os.environ["KIWIX_URL"] = kiwix_url

    model_display = ollama_model if ollama_model else "auto-detect"
    console.print(
        Panel(
            f"[bold green]🚀 Starting Agent Runtime[/bold green]\n\n"
            f"API: [cyan]http://{host}:{port}[/cyan]\n"
            f"Ollama: [cyan]{ollama_host}[/cyan] ({model_display})\n"
            f"Kiwix: [cyan]{kiwix_url}[/cyan]",
            title="[bold]doomsday serve[/bold]",
            border_style="green",
        )
    )

    uvicorn.run(
        "doomsday.runtime.api:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info",
    )


@app.command()
def tui() -> None:
    """
    Launch the TUI chat interface.

    The TUI is a separate Rust binary. Build it from the tui/ directory:

        cd tui && cargo build --release
        ./target/release/doomsday-tui --api-url http://localhost:8000

    Requires the agent runtime server to be running (doomsday serve).
    """
    console.print(
        Panel(
            "[bold yellow]The TUI is now a separate Rust binary[/bold yellow]\n\n"
            "Build and run it from the [cyan]tui/[/cyan] directory:\n\n"
            "  [green]cd tui && cargo build --release[/green]\n"
            "  [green]./target/release/doomsday-tui --api-url http://localhost:8000[/green]\n\n"
            "Or run directly with cargo:\n\n"
            "  [green]cd tui && cargo run -- --api-url http://localhost:8000[/green]",
            title="[bold]doomsday tui[/bold]",
            border_style="yellow",
        )
    )
    raise typer.Exit(1)


@app.command("build-data")
def build_data(
    config: str = typer.Argument(
        "doomsday.toml",
        help="Path to configuration file.",
    ),
    output: str = typer.Option(
        "./dist/doomsday-data.tar.zst",
        "--output",
        "-o",
        help="Output data pack file path.",
    ),
    downloads_dir: str = typer.Option(
        "./downloads",
        "--downloads",
        "-d",
        help="Directory containing downloaded ZIM files and models.",
    ),
) -> None:
    """
    Build a data pack archive.

    Creates a compressed archive containing models and ZIM files
    that can be used with the Doomsday fat binary.

    Example:
        doomsday build-data doomsday.toml --output ./dist/data.tar.zst
    """
    asyncio.run(
        _build_data_async(
            config_path=config,
            output_path=output,
            downloads_dir=downloads_dir,
        )
    )


@app.command("build-all")
def build_all(
    config: str = typer.Argument(
        "doomsday.toml",
        help="Path to configuration file.",
    ),
    output_dir: str = typer.Option(
        "./dist",
        "--output-dir",
        "-o",
        help="Output directory for both artifacts.",
    ),
    downloads_dir: str = typer.Option(
        "./downloads",
        "--downloads",
        "-d",
        help="Directory containing downloaded ZIM files, models, and component binaries.",
    ),
    python_dir: str = typer.Option(
        None,
        "--python-dir",
        help="Path to extracted python-build-standalone directory.",
    ),
    ollama_binary: str = typer.Option(
        None,
        "--ollama-binary",
        help="Path to ollama binary.",
    ),
    kiwix_serve_binary: str = typer.Option(
        None,
        "--kiwix-serve",
        help="Path to kiwix-serve binary.",
    ),
    kiwix_manage_binary: str = typer.Option(
        None,
        "--kiwix-manage",
        help="Path to kiwix-manage binary.",
    ),
    skip_binary: bool = typer.Option(
        False,
        "--skip-binary",
        help="Skip building the fat binary (only build data pack).",
    ),
    skip_data: bool = typer.Option(
        False,
        "--skip-data",
        help="Skip building the data pack (only build fat binary).",
    ),
    skip_tui: bool = typer.Option(
        False,
        "--skip-tui",
        help="Skip bundling the TUI in the fat binary.",
    ),
    skip_webui: bool = typer.Option(
        False,
        "--skip-webui",
        help="Skip bundling the Web UI in the fat binary.",
    ),
) -> None:
    """
    Build both fat binary and data pack.

    This is the main build command that produces the two artifacts needed
    to run Doomsday:

    1. doomsday - The fat binary (~150-200 MB)
    2. doomsday-data.tar.zst - The data pack (2-100 GB)

    Example:
        doomsday build-all doomsday.toml --output-dir ./dist
        doomsday build-all --skip-binary  # Only build data pack
        doomsday build-all --skip-data    # Only build fat binary
    """
    asyncio.run(
        _build_all_async(
            config_path=config,
            output_dir=output_dir,
            downloads_dir=downloads_dir,
            python_dir=python_dir,
            ollama_binary=ollama_binary,
            kiwix_serve_binary=kiwix_serve_binary,
            kiwix_manage_binary=kiwix_manage_binary,
            skip_binary=skip_binary,
            skip_data=skip_data,
            skip_tui=skip_tui,
            skip_webui=skip_webui,
        )
    )


async def _build_all_async(
    config_path: str,
    output_dir: str,
    downloads_dir: str,
    python_dir: str | None,
    ollama_binary: str | None,
    kiwix_serve_binary: str | None,
    kiwix_manage_binary: str | None,
    skip_binary: bool,
    skip_data: bool,
    skip_tui: bool,
    skip_webui: bool,
) -> None:
    """Async implementation of build-all command."""
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
    from rich.table import Table

    from doomsday.config import load_config
    from doomsday.bundle import BundleBuilder
    from doomsday.bundle.datapack import DataPackBuilder

    # Load configuration
    try:
        cfg = load_config(config_path)
    except FileNotFoundError:
        console.print(f"[red]Error:[/red] Configuration file not found: {config_path}")
        console.print("\n[dim]Hint: Create a doomsday.toml file or run 'doomsday init'[/dim]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error loading config:[/red] {e}")
        raise typer.Exit(1)

    output_path = Path(output_dir)
    downloads_path = Path(downloads_dir)

    output_path.mkdir(parents=True, exist_ok=True)

    if not downloads_path.exists():
        console.print(f"[red]Error:[/red] Downloads directory not found: {downloads_path}")
        console.print("\n[dim]Hint: Run 'doomsday download' first to download required files[/dim]")
        raise typer.Exit(1)

    # Display build plan
    artifacts = []
    if not skip_binary:
        artifacts.append("Fat Binary (doomsday)")
    if not skip_data:
        artifacts.append("Data Pack (doomsday-data.tar.zst)")

    console.print()
    console.print(
        Panel(
            f"[bold]Building Doomsday Artifacts[/bold]\n\n"
            f"Configuration: [cyan]{config_path}[/cyan]\n"
            f"Output directory: [cyan]{output_dir}[/cyan]\n"
            f"Downloads: [cyan]{downloads_dir}[/cyan]\n\n"
            f"[bold]Artifacts to build:[/bold]\n"
            + "\n".join(f"  • {a}" for a in artifacts)
            + f"\n\n[bold]Content:[/bold]\n"
            f"  Models: {len(cfg.models)} ({', '.join(m.id for m in cfg.models)})\n"
            f"  ZIM files: {len(cfg.zim_files)} ({', '.join(z.id for z in cfg.zim_files)})",
            title="[bold cyan]Doomsday Build[/bold cyan]",
            border_style="cyan",
        )
    )
    console.print()

    results: dict[str, dict] = {}

    # Build fat binary
    if not skip_binary:
        console.print("[bold]Step 1: Building fat binary...[/bold]")

        builder = BundleBuilder(
            output_dir=output_path,
            version=cfg.version,
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console,
        ) as progress:
            task = progress.add_task("Building fat binary...", total=100)

            def on_binary_progress(stage: str, pct: float):
                progress.update(task, completed=int(pct * 100), description=stage)

            builder.set_progress_callback(on_binary_progress)

            try:
                binary_path = await builder.build(
                    python_dir=Path(python_dir) if python_dir else None,
                    ollama_binary=Path(ollama_binary) if ollama_binary else None,
                    kiwix_serve_binary=Path(kiwix_serve_binary) if kiwix_serve_binary else None,
                    kiwix_manage_binary=Path(kiwix_manage_binary) if kiwix_manage_binary else None,
                    skip_tui=skip_tui,
                    skip_webui=skip_webui,
                )

                results["binary"] = {
                    "success": True,
                    "path": binary_path,
                    "size": binary_path.stat().st_size,
                }
                console.print(f"[green]✓[/green] Fat binary created: {binary_path}")
            except Exception as e:
                results["binary"] = {"success": False, "error": str(e)}
                console.print(f"[red]✗[/red] Fat binary build failed: {e}")

        console.print()

    # Build data pack
    if not skip_data:
        step_num = 1 if skip_binary else 2
        console.print(f"[bold]Step {step_num}: Building data pack...[/bold]")

        data_builder = DataPackBuilder(
            output_dir=output_path,
            version=cfg.version,
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console,
        ) as progress:
            task = progress.add_task("Building data pack...", total=100)

            def on_data_progress(stage: str, pct: float):
                progress.update(task, completed=int(pct * 100), description=stage)

            data_builder.set_progress_callback(on_data_progress)

            try:
                data_path = await data_builder.build_from_config(
                    downloads_dir=downloads_path,
                    models_config=cfg.models,
                    zim_config=cfg.zim_files,
                    output_name="doomsday-data.tar.zst",
                )

                results["data"] = {
                    "success": True,
                    "path": data_path,
                    "size": data_path.stat().st_size,
                }
                console.print(f"[green]✓[/green] Data pack created: {data_path}")
            except Exception as e:
                results["data"] = {"success": False, "error": str(e)}
                console.print(f"[red]✗[/red] Data pack build failed: {e}")

        console.print()

    # Display summary
    success_count = sum(1 for r in results.values() if r.get("success"))
    total_count = len(results)

    def format_size(size_bytes: int) -> str:
        if size_bytes >= 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
        elif size_bytes >= 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / 1024:.1f} KB"

    table = Table(title="Build Summary")
    table.add_column("Artifact", style="cyan")
    table.add_column("Status", justify="center")
    table.add_column("Size", justify="right")
    table.add_column("Path")

    if "binary" in results:
        r = results["binary"]
        if r["success"]:
            table.add_row(
                "Fat Binary",
                "[green]✓ Success[/green]",
                format_size(r["size"]),
                str(r["path"]),
            )
        else:
            table.add_row(
                "Fat Binary",
                "[red]✗ Failed[/red]",
                "-",
                r["error"],
            )

    if "data" in results:
        r = results["data"]
        if r["success"]:
            table.add_row(
                "Data Pack",
                "[green]✓ Success[/green]",
                format_size(r["size"]),
                str(r["path"]),
            )
        else:
            table.add_row(
                "Data Pack",
                "[red]✗ Failed[/red]",
                "-",
                r["error"],
            )

    console.print(table)
    console.print()

    if success_count == total_count:
        total_size = sum(r["size"] for r in results.values() if r.get("success"))
        console.print(
            Panel(
                f"[bold green]✓ Build completed successfully![/bold green]\n\n"
                f"Output directory: [cyan]{output_path}[/cyan]\n"
                f"Total size: [cyan]{format_size(total_size)}[/cyan]\n\n"
                f"[dim]Run with: ./doomsday --data ./doomsday-data[/dim]",
                title="[bold green]Build Complete[/bold green]",
                border_style="green",
            )
        )
    else:
        console.print(
            Panel(
                f"[bold yellow]⚠ Build partially completed[/bold yellow]\n\n"
                f"{success_count}/{total_count} artifacts built successfully.\n"
                f"Check the errors above for details.",
                title="[bold yellow]Build Warning[/bold yellow]",
                border_style="yellow",
            )
        )
        raise typer.Exit(1)


async def _build_data_async(
    config_path: str,
    output_path: str,
    downloads_dir: str,
) -> None:
    """Async implementation of the build-data command."""
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

    from doomsday.config import load_config
    from doomsday.bundle.datapack import DataPackBuilder

    # Load configuration
    try:
        cfg = load_config(config_path)
    except FileNotFoundError:
        console.print(f"[red]Error:[/red] Configuration file not found: {config_path}")
        console.print("\n[dim]Hint: Create a doomsday.toml file or run 'doomsday init'[/dim]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error loading config:[/red] {e}")
        raise typer.Exit(1)

    downloads_path = Path(downloads_dir)
    output_file = Path(output_path)

    if not downloads_path.exists():
        console.print(f"[red]Error:[/red] Downloads directory not found: {downloads_path}")
        console.print("\n[dim]Hint: Run 'doomsday download' first to download required files[/dim]")
        raise typer.Exit(1)

    # Display build plan
    console.print()
    console.print(
        Panel(
            f"[bold]Building Data Pack[/bold]\n\n"
            f"Configuration: [cyan]{config_path}[/cyan]\n"
            f"Output: [cyan]{output_path}[/cyan]\n"
            f"Downloads: [cyan]{downloads_dir}[/cyan]\n\n"
            f"[bold]Content:[/bold]\n"
            f"  Models: {len(cfg.models)} ({', '.join(m.id for m in cfg.models)})\n"
            f"  ZIM files: {len(cfg.zim_files)} ({', '.join(z.id for z in cfg.zim_files)})",
            title="[bold cyan]Doomsday Data Pack[/bold cyan]",
            border_style="cyan",
        )
    )
    console.print()

    # Create output directory
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # Create builder with progress callback
    builder = DataPackBuilder(
        output_dir=output_file.parent,
        version=cfg.version,
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console,
    ) as progress:
        task = progress.add_task("Building data pack...", total=100)

        def on_progress(stage: str, pct: float):
            progress.update(task, completed=int(pct * 100), description=stage)

        builder.set_progress_callback(on_progress)

        try:
            result_path = await builder.build_from_config(
                downloads_dir=downloads_path,
                models_config=cfg.models,
                zim_config=cfg.zim_files,
                output_name=output_file.name,
            )

            manifest = builder.get_manifest()
            size_mb = result_path.stat().st_size / (1024 * 1024)

            console.print()
            console.print(
                Panel(
                    f"[bold green]✓ Data pack created successfully![/bold green]\n\n"
                    f"Output: [cyan]{result_path}[/cyan]\n"
                    f"Size: [cyan]{size_mb:.1f} MB[/cyan]\n"
                    f"Models: [cyan]{len(manifest.models) if manifest else 0}[/cyan]\n"
                    f"ZIM files: [cyan]{len(manifest.zim_files) if manifest else 0}[/cyan]",
                    title="[bold green]Build Complete[/bold green]",
                    border_style="green",
                )
            )
        except FileNotFoundError as e:
            console.print()
            console.print(
                Panel(
                    f"[bold red]✗ Build failed - Models not found[/bold red]\n\n"
                    f"Error: {e}\n\n"
                    f"[yellow]To fix this, run:[/yellow]\n"
                    f"  [green]doomsday download {config_path} --output {downloads_dir}[/green]\n\n"
                    f"This will download the configured models to the appropriate location.",
                    title="[bold red]Build Failed[/bold red]",
                    border_style="red",
                )
            )
            raise typer.Exit(1)
        except Exception as e:
            console.print()
            console.print(
                Panel(
                    f"[bold red]✗ Build failed[/bold red]\n\nError: {e}",
                    title="[bold red]Build Failed[/bold red]",
                    border_style="red",
                )
            )
            raise typer.Exit(1)


@app.command("build-iso")
def build_iso(
    fat_binary: str = typer.Option(
        "./dist/doomsday",
        "--binary",
        "-b",
        help="Path to the fat binary.",
    ),
    data_pack: str = typer.Option(
        "./dist/doomsday-data.tar.zst",
        "--data",
        "-d",
        help="Path to the data pack (tar.zst).",
    ),
    output: str = typer.Option(
        "./dist/doomsday.raw",
        "--output",
        "-o",
        help="Output disk image path (.raw).",
    ),
    keep_build_dir: bool = typer.Option(
        False,
        "--keep-build-dir",
        help="Keep the build directory for debugging.",
    ),
    volume_label: str = typer.Option(
        "DOOMSDAY",
        "--label",
        "-l",
        help="Volume label for the ISO.",
    ),
) -> None:
    """
    Build a bootable Doomsday OS disk image.

    Creates a bootable raw disk image from the fat binary and data pack.
    The image boots into a minimal Linux system that:

    1. Extracts the data pack on first boot
    2. Runs doomsday serve in the background
    3. Launches the TUI on the console

    Requires the fat binary and data pack to be built first:
        doomsday build-binary
        doomsday build-data

    Example:
        doomsday build-iso --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst
    """
    asyncio.run(
        _build_iso_async(
            fat_binary_path=fat_binary,
            data_pack_path=data_pack,
            output_path=output,
            keep_build_dir=keep_build_dir,
            volume_label=volume_label,
        )
    )


async def _build_iso_async(
    fat_binary_path: str,
    data_pack_path: str,
    output_path: str,
    keep_build_dir: bool,
    volume_label: str,
) -> None:
    """Async implementation of build-iso command (DEPRECATED - use build-bootc)."""
    from rich.table import Table

    # Show deprecation warning
    console.print(
        Panel(
            "[bold yellow]⚠ DEPRECATION WARNING[/bold yellow]\n\n"
            "The [cyan]build-iso[/cyan] command is deprecated and will be removed in a future version.\n\n"
            "Please use [green]build-bootc[/green] instead:\n"
            "  [green]doomsday build-bootc --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst[/green]\n\n"
            "[dim]See docs/MIGRATION_TO_BOOTC.md for details.[/dim]",
            title="[bold yellow]Deprecated Command[/bold yellow]",
            border_style="yellow",
        )
    )
    console.print()

    from doomsday.image.iso_builder import (
        ISOBuilder,
        ISOBuildOptions,
        ISOBuildProgress,
        ISOBuildStatus,
    )

    fat_binary = Path(fat_binary_path)
    data_pack = Path(data_pack_path)
    output = Path(output_path)

    # Display build plan
    def format_size(path: Path) -> str:
        if not path.exists():
            return "[red]NOT FOUND[/red]"
        size = path.stat().st_size
        if size >= 1024 * 1024 * 1024:
            return f"{size / (1024 * 1024 * 1024):.1f} GB"
        elif size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"
        else:
            return f"{size / 1024:.1f} KB"

    console.print()
    console.print(
        Panel(
            f"[bold]Building Doomsday OS Image[/bold]\n\n"
            f"Fat binary: [cyan]{fat_binary}[/cyan] ({format_size(fat_binary)})\n"
            f"Data pack:  [cyan]{data_pack}[/cyan] ({format_size(data_pack)})\n"
            f"Output:     [cyan]{output}[/cyan]\n"
            f"Label:      [cyan]{volume_label}[/cyan]\n\n"
            f"[dim]The image will contain a minimal Linux system that boots directly\n"
            f"into Doomsday with the TUI interface.[/dim]",
            title="[bold cyan]Doomsday Image Build[/bold cyan]",
            border_style="cyan",
        )
    )
    console.print()

    # Create build options
    options = ISOBuildOptions(
        fat_binary=fat_binary,
        data_pack=data_pack,
        output_path=output,
        keep_build_dir=keep_build_dir,
        volume_label=volume_label,
    )

    # Create builder
    builder = ISOBuilder(options)

    # Progress display
    def render_progress(progress: ISOBuildProgress) -> Table:
        """Render the build progress as a table."""
        table = Table(show_header=True, header_style="bold")
        table.add_column("Step", style="dim")
        table.add_column("Description")
        table.add_column("Status")
        table.add_column("Time")

        for step in progress.steps:
            status_style = {
                ISOBuildStatus.PENDING: "dim",
                ISOBuildStatus.RUNNING: "yellow",
                ISOBuildStatus.COMPLETED: "green",
                ISOBuildStatus.FAILED: "red",
                ISOBuildStatus.SKIPPED: "dim",
            }.get(step.status, "")

            status_icon = {
                ISOBuildStatus.PENDING: "○",
                ISOBuildStatus.RUNNING: "◐",
                ISOBuildStatus.COMPLETED: "✓",
                ISOBuildStatus.FAILED: "✗",
                ISOBuildStatus.SKIPPED: "—",
            }.get(step.status, "?")

            time_str = ""
            if step.duration_seconds is not None:
                time_str = f"{step.duration_seconds:.1f}s"

            table.add_row(
                step.name,
                step.description,
                f"[{status_style}]{status_icon} {step.status.value}[/]",
                time_str,
            )

        return table

    progress_state: ISOBuildProgress | None = None

    def on_progress(progress: ISOBuildProgress) -> None:
        nonlocal progress_state
        progress_state = progress

    builder.set_progress_callback(on_progress)

    # Execute build
    console.print("[bold]Starting image build...[/bold]\n")

    result = await builder.build()

    # Display final progress
    if progress_state:
        console.print(render_progress(progress_state))
        console.print()

    # Display result
    if result.success:
        size_mb = result.image_size_bytes / (1024 * 1024) if result.image_size_bytes else 0
        size_gb = result.image_size_bytes / (1024 * 1024 * 1024) if result.image_size_bytes else 0

        size_str = f"{size_gb:.1f} GB" if size_gb >= 1 else f"{size_mb:.1f} MB"

        console.print(
            Panel(
                f"[bold green]✓ Image build completed successfully![/bold green]\n\n"
                f"Output: [cyan]{result.output_path}[/cyan]\n"
                f"Size: [cyan]{size_str}[/cyan]\n"
                f"Duration: [cyan]{result.duration_seconds:.1f}s[/cyan]\n\n"
                f"[bold]To test with QEMU (UEFI):[/bold]\n"
                f"  qemu-system-x86_64 -m 8G -enable-kvm \\\n"
                f"    -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/ovmf/OVMF_CODE.fd \\\n"
                f"    -drive file={result.output_path},format=raw,if=virtio\n\n"
                f"[bold]To write to USB:[/bold]\n"
                f"  sudo dd if={result.output_path} of=/dev/sdX bs=4M status=progress",
                title="[bold green]Image Build Complete[/bold green]",
                border_style="green",
            )
        )
    else:
        console.print(
            Panel(
                f"[bold red]✗ ISO build failed[/bold red]\n\n"
                f"Error: {result.error}\n\n"
                f"[dim]If this is a dependency error, make sure mkosi is installed:[/dim]\n"
                f"  sudo dnf install mkosi",
                title="[bold red]Build Failed[/bold red]",
                border_style="red",
            )
        )
        raise typer.Exit(1)


@app.command("build-bootc")
def build_bootc(
    fat_binary: str = typer.Option(
        "./dist/doomsday",
        "--binary",
        "-b",
        help="Path to the fat binary.",
    ),
    data_pack: str = typer.Option(
        "./dist/doomsday-data.tar.zst",
        "--data",
        "-d",
        help="Path to the data pack (tar.zst).",
    ),
    output: str = typer.Option(
        "./dist/doomsday.iso",
        "--output",
        "-o",
        help="Output ISO file path.",
    ),
    output_type: str = typer.Option(
        "iso",
        "--type",
        "-t",
        help="Output type: iso, qcow2, raw, vmdk, ami.",
    ),
    containerfile: str = typer.Option(
        "Containerfile.doomsday",
        "--containerfile",
        "-f",
        help="Path to the Containerfile.",
    ),
    config_file: str = typer.Option(
        None,
        "--config",
        "-c",
        help="Path to bootc-image-builder config file (TOML).",
    ),
    container_tag: str = typer.Option(
        "doomsday-os:latest",
        "--tag",
        help="Container image tag.",
    ),
    keep_container: bool = typer.Option(
        False,
        "--keep-container",
        help="Keep the container image after build.",
    ),
) -> None:
    """
    Build a bootable Doomsday OS image using bootc (modern approach).

    This is the RECOMMENDED way to build Doomsday OS images. It uses:
    1. Containerfile to define the OS image
    2. bootc-image-builder to convert to bootable ISO

    This replaces the old mkosi-based build-iso command.

    Creates a bootable ISO from the fat binary and data pack.
    The image boots into a minimal Linux system that:

    1. Extracts the data pack on first boot
    2. Runs doomsday serve in the background
    3. Launches the TUI on the console

    Requires the fat binary and data pack to be built first:
        doomsday build-binary
        doomsday build-data

    Example:
        doomsday build-bootc --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst
        doomsday build-bootc --type qcow2 --output ./dist/doomsday.qcow2
    """
    asyncio.run(
        _build_bootc_async(
            fat_binary_path=fat_binary,
            data_pack_path=data_pack,
            output_path=output,
            output_type=output_type,
            containerfile=containerfile,
            config_file=config_file,
            container_tag=container_tag,
            keep_container=keep_container,
        )
    )


async def _build_bootc_async(
    fat_binary_path: str,
    data_pack_path: str,
    output_path: str,
    output_type: str,
    containerfile: str,
    config_file: str | None,
    container_tag: str,
    keep_container: bool,
) -> None:
    """Async implementation of build-bootc command."""
    from rich.table import Table

    from doomsday.image.bootc_builder import (
        BootcImageBuilder,
        BootcBuildOptions,
        BootcBuildProgress,
        BootcBuildStatus,
    )

    fat_binary = Path(fat_binary_path)
    data_pack = Path(data_pack_path)
    output = Path(output_path)
    containerfile_path = Path(containerfile)
    config_path = Path(config_file) if config_file else None

    # Display build plan
    def format_size(path: Path) -> str:
        if not path.exists():
            return "[red]NOT FOUND[/red]"
        size = path.stat().st_size
        if size >= 1024 * 1024 * 1024:
            return f"{size / (1024 * 1024 * 1024):.1f} GB"
        elif size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"
        else:
            return f"{size / 1024:.1f} KB"

    console.print()
    console.print(
        Panel(
            f"[bold]Building Doomsday OS with Bootc[/bold]\n\n"
            f"Fat binary: [cyan]{fat_binary}[/cyan] ({format_size(fat_binary)})\n"
            f"Data pack:  [cyan]{data_pack}[/cyan] ({format_size(data_pack)})\n"
            f"Output:     [cyan]{output}[/cyan]\n"
            f"Type:       [cyan]{output_type}[/cyan]\n"
            f"Container:  [cyan]{container_tag}[/cyan]\n\n"
            f"[dim]This uses bootc-image-builder to create a modern,\n"
            f"container-based bootable image.[/dim]",
            title="[bold cyan]Doomsday Bootc Build[/bold cyan]",
            border_style="cyan",
        )
    )
    console.print()

    # Create build options
    options = BootcBuildOptions(
        fat_binary=fat_binary,
        data_pack=data_pack,
        output_path=output,
        output_type=output_type,
        containerfile=containerfile_path,
        config_file=config_path,
        container_tag=container_tag,
        keep_container=keep_container,
    )

    # Create builder
    builder = BootcImageBuilder(options)

    # Progress display
    def render_progress(progress: BootcBuildProgress) -> Table:
        """Render the build progress as a table."""
        table = Table(show_header=True, header_style="bold")
        table.add_column("Step", style="dim")
        table.add_column("Description")
        table.add_column("Status")
        table.add_column("Time")

        for step in progress.steps:
            status_style = {
                BootcBuildStatus.PENDING: "dim",
                BootcBuildStatus.RUNNING: "yellow",
                BootcBuildStatus.COMPLETED: "green",
                BootcBuildStatus.FAILED: "red",
                BootcBuildStatus.SKIPPED: "dim",
            }.get(step.status, "")

            status_icon = {
                BootcBuildStatus.PENDING: "○",
                BootcBuildStatus.RUNNING: "◐",
                BootcBuildStatus.COMPLETED: "✓",
                BootcBuildStatus.FAILED: "✗",
                BootcBuildStatus.SKIPPED: "—",
            }.get(step.status, "?")

            time_str = ""
            if step.duration_seconds is not None:
                time_str = f"{step.duration_seconds:.1f}s"

            table.add_row(
                step.name,
                step.description,
                f"[{status_style}]{status_icon} {step.status.value}[/]",
                time_str,
            )

        return table

    progress_state: BootcBuildProgress | None = None

    def on_progress(progress: BootcBuildProgress) -> None:
        nonlocal progress_state
        progress_state = progress

    builder.set_progress_callback(on_progress)

    # Execute build
    console.print("[bold]Starting bootc image build...[/bold]\n")

    result = await builder.build()

    # Display final progress
    if progress_state:
        console.print(render_progress(progress_state))
        console.print()

    # Display result
    if result.success:
        size_mb = result.image_size_bytes / (1024 * 1024) if result.image_size_bytes else 0
        size_gb = result.image_size_bytes / (1024 * 1024 * 1024) if result.image_size_bytes else 0

        size_str = f"{size_gb:.1f} GB" if size_gb >= 1 else f"{size_mb:.1f} MB"

        console.print(
            Panel(
                f"[bold green]✓ Bootc image build completed successfully![/bold green]\n\n"
                f"Output: [cyan]{result.output_path}[/cyan]\n"
                f"Size: [cyan]{size_str}[/cyan]\n"
                f"Duration: [cyan]{result.duration_seconds:.1f}s[/cyan]\n"
                f"Container: [cyan]{result.container_image}[/cyan]\n\n"
                f"[bold]To test with QEMU (UEFI):[/bold]\n"
                f"  qemu-system-x86_64 -m 8G -enable-kvm \\\n"
                f"    -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/ovmf/OVMF_CODE.fd \\\n"
                f"    -cdrom {result.output_path}\n\n"
                f"[bold]To write to USB:[/bold]\n"
                f"  sudo dd if={result.output_path} of=/dev/sdX bs=4M status=progress",
                title="[bold green]Bootc Build Complete[/bold green]",
                border_style="green",
            )
        )
    else:
        console.print(
            Panel(
                f"[bold red]✗ Bootc build failed[/bold red]\n\n"
                f"Error: {result.error}\n\n"
                f"[dim]Make sure you have:[/dim]\n"
                f"  - podman installed and running\n"
                f"  - bootc-image-builder image available\n"
                f"  - Sufficient disk space in output directory",
                title="[bold red]Build Failed[/bold red]",
                border_style="red",
            )
        )
        raise typer.Exit(1)


@app.command("build-binary")
def build_binary(
    output: str = typer.Option(
        "./dist/doomsday",
        "--output",
        "-o",
        help="Output fat binary file path.",
    ),
    python_dir: str = typer.Option(
        None,
        "--python-dir",
        help="Path to extracted python-build-standalone directory.",
    ),
    ollama_binary: str = typer.Option(
        None,
        "--ollama-binary",
        help="Path to ollama binary.",
    ),
    kiwix_serve_binary: str = typer.Option(
        None,
        "--kiwix-serve",
        help="Path to kiwix-serve binary.",
    ),
    kiwix_manage_binary: str = typer.Option(
        None,
        "--kiwix-manage",
        help="Path to kiwix-manage binary.",
    ),
    tui_binary: str = typer.Option(
        None,
        "--tui-binary",
        help="Path to doomsday-tui binary.",
    ),
    webui_dir: str = typer.Option(
        None,
        "--webui-dir",
        help="Path to built Web UI directory.",
    ),
    launcher_binary: str = typer.Option(
        None,
        "--launcher-binary",
        help="Path to pre-built launcher binary (will build from source if not provided).",
    ),
    skip_tui: bool = typer.Option(
        False,
        "--skip-tui",
        help="Skip bundling the TUI.",
    ),
    skip_webui: bool = typer.Option(
        False,
        "--skip-webui",
        help="Skip bundling the Web UI.",
    ),
    skip_gpu_libs: bool = typer.Option(
        False,
        "--skip-gpu-libs",
        help="Skip GPU libraries (CUDA/Vulkan ~4GB), include only CPU optimization libs (~7MB).",
    ),
    no_strict: bool = typer.Option(
        False,
        "--no-strict",
        help="Allow build to succeed even if components are missing (default is strict mode).",
    ),
    no_auto_detect: bool = typer.Option(
        False,
        "--no-auto-detect",
        help="Disable auto-detection of components from cache and Makefile paths.",
    ),
    version: str = typer.Option(
        "0.1.0",
        "--version",
        "-V",
        help="Version string for the bundle.",
    ),
) -> None:
    """
    Build the Doomsday fat binary.

    Creates a self-extracting fat binary that includes:
    - Python runtime (python-build-standalone)
    - Native binaries (ollama, kiwix-serve, kiwix-manage, TUI)
    - Web UI static files
    - Doomsday Python application code
    - Built-in agent configurations

    COMPONENT AUTO-DETECTION:
    By default, components are auto-detected from:
    - Downloaded components in ~/.cache/doomsday/downloads/extracted/
    - Built artifacts from Makefile paths (launcher/, tui/, webui/build/)

    Use --no-auto-detect to disable this behavior.

    STRICT MODE (default):
    Build fails if no components are provided/detected. Use --no-strict to allow
    building a minimal binary without components (for development only).

    Example:
        doomsday build-binary                          # Auto-detect and build
        doomsday build-binary --no-strict              # Allow empty build
        doomsday build-binary --tui-binary ./custom-tui  # Override auto-detected TUI
        doomsday build-binary --skip-tui --skip-webui  # Skip specific components
    """
    # strict mode is the default, --no-strict disables it
    strict = not no_strict

    asyncio.run(
        _build_binary_async(
            output_path=output,
            python_dir=python_dir,
            ollama_binary=ollama_binary,
            kiwix_serve_binary=kiwix_serve_binary,
            kiwix_manage_binary=kiwix_manage_binary,
            tui_binary=tui_binary,
            webui_dir=webui_dir,
            launcher_binary=launcher_binary,
            skip_tui=skip_tui,
            skip_webui=skip_webui,
            skip_gpu_libs=skip_gpu_libs,
            strict=strict,
            auto_detect=not no_auto_detect,
            version=version,
        )
    )


async def _auto_detect_components() -> dict[str, Path | None]:
    """
    Auto-detect component paths from cache and Makefile-defined locations.

    Checks:
    1. ~/.cache/doomsday/downloads/extracted/ for downloaded components
    2. Makefile paths relative to project root:
       - launcher/target/release/doomsday (launcher binary)
       - tui/target/release/doomsday-tui (TUI binary)
       - webui/build/ (Web UI static files)

    Returns:
        Dictionary mapping component names to detected paths (or None if not found)
    """
    from doomsday.download import ComponentDownloader, get_current_platform
    from doomsday.config.catalog import load_catalog

    detected: dict[str, Path | None] = {
        "python_dir": None,
        "ollama_binary": None,
        "kiwix_serve_binary": None,
        "kiwix_manage_binary": None,
        "tui_binary": None,
        "webui_dir": None,
        "launcher_binary": None,
    }

    # Try to get current platform
    try:
        platform = get_current_platform()
    except RuntimeError:
        return detected  # Can't detect without knowing platform

    # Check cache for downloaded components
    cache_dir = Path.home() / ".cache" / "doomsday" / "downloads"
    extract_dir = cache_dir / "extracted"

    try:
        catalog = load_catalog()
    except Exception:
        catalog = None

    if catalog and extract_dir.exists():
        # Check for Python
        python_comp = catalog.get_component("python", platform)
        if python_comp:
            python_path = extract_dir / "python" / python_comp.version / "python"
            if python_path.exists():
                detected["python_dir"] = python_path

        # Check for Ollama
        ollama_comp = catalog.get_component("ollama", platform)
        if ollama_comp:
            ollama_base = extract_dir / "ollama" / ollama_comp.version
            # binaries list has "bin/ollama"
            for binary_rel in ollama_comp.binaries:
                ollama_path = ollama_base / binary_rel
                if ollama_path.exists():
                    detected["ollama_binary"] = ollama_path
                    break

        # Check for Kiwix
        kiwix_comp = catalog.get_component("kiwix", platform)
        if kiwix_comp:
            kiwix_base = extract_dir / "kiwix" / kiwix_comp.version
            # Find kiwix-serve and kiwix-manage in binaries list
            for binary_rel in kiwix_comp.binaries:
                binary_path = kiwix_base / binary_rel
                if binary_path.exists():
                    if "kiwix-serve" in binary_rel:
                        detected["kiwix_serve_binary"] = binary_path
                    elif "kiwix-manage" in binary_rel:
                        detected["kiwix_manage_binary"] = binary_path

    # Check Makefile paths relative to the project root
    # Try to find the project root by looking for pyproject.toml
    project_root = Path.cwd()

    # Search upward for pyproject.toml to find project root
    search_path = project_root
    for _ in range(10):  # Limit search depth
        if (search_path / "pyproject.toml").exists() and (search_path / "Makefile").exists():
            project_root = search_path
            break
        parent = search_path.parent
        if parent == search_path:
            break
        search_path = parent

    # Check launcher binary (from Makefile: launcher/target/release/doomsday)
    launcher_path = project_root / "launcher" / "target" / "release" / "doomsday"
    if launcher_path.exists():
        detected["launcher_binary"] = launcher_path

    # Check TUI binary (from Makefile: tui/target/release/doomsday-tui)
    tui_path = project_root / "tui" / "target" / "release" / "doomsday-tui"
    if tui_path.exists():
        detected["tui_binary"] = tui_path

    # Check WebUI (from Makefile: webui/build/)
    webui_path = project_root / "webui" / "build"
    if webui_path.exists() and (webui_path / "index.html").exists():
        detected["webui_dir"] = webui_path

    return detected


async def _build_binary_async(
    output_path: str,
    python_dir: str | None,
    ollama_binary: str | None,
    kiwix_serve_binary: str | None,
    kiwix_manage_binary: str | None,
    tui_binary: str | None,
    webui_dir: str | None,
    launcher_binary: str | None,
    skip_tui: bool,
    skip_webui: bool,
    skip_gpu_libs: bool,
    strict: bool,
    auto_detect: bool,
    version: str,
) -> None:
    """Async implementation of the build-binary command."""
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
    from rich.table import Table

    from doomsday.bundle import BundleBuilder, BundleValidationError
    from doomsday.download import ComponentDownloader, get_current_platform

    output_file = Path(output_path)
    output_dir = output_file.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    # Auto-detect components from cache and Makefile paths
    auto_detected: dict[str, Path | None] = {}
    if auto_detect:
        auto_detected = await _auto_detect_components()

    # Collect component paths (user-provided takes precedence over auto-detected)
    components: dict[str, Path | None] = {
        "python_dir": Path(python_dir) if python_dir else auto_detected.get("python_dir"),
        "ollama_binary": Path(ollama_binary)
        if ollama_binary
        else auto_detected.get("ollama_binary"),
        "kiwix_serve_binary": Path(kiwix_serve_binary)
        if kiwix_serve_binary
        else auto_detected.get("kiwix_serve_binary"),
        "kiwix_manage_binary": Path(kiwix_manage_binary)
        if kiwix_manage_binary
        else auto_detected.get("kiwix_manage_binary"),
        "tui_binary": Path(tui_binary) if tui_binary else auto_detected.get("tui_binary"),
        "webui_dir": Path(webui_dir) if webui_dir else auto_detected.get("webui_dir"),
        "launcher_binary": Path(launcher_binary)
        if launcher_binary
        else auto_detected.get("launcher_binary"),
    }

    # Display build plan
    console.print()

    # Create a table for component status
    component_table = Table(show_header=True, header_style="bold")
    component_table.add_column("Component", style="cyan")
    component_table.add_column("Status", style="dim")
    component_table.add_column("Path/Source")

    # Track which components were auto-detected vs user-provided
    user_provided_names = set()
    if python_dir:
        user_provided_names.add("python_dir")
    if ollama_binary:
        user_provided_names.add("ollama_binary")
    if kiwix_serve_binary:
        user_provided_names.add("kiwix_serve_binary")
    if kiwix_manage_binary:
        user_provided_names.add("kiwix_manage_binary")
    if tui_binary:
        user_provided_names.add("tui_binary")
    if webui_dir:
        user_provided_names.add("webui_dir")
    if launcher_binary:
        user_provided_names.add("launcher_binary")

    for name, path in components.items():
        display_name = name.replace("_", " ").title()
        is_user_provided = name in user_provided_names
        source_label = "[cyan](user)[/cyan]" if is_user_provided else "[magenta](auto)[/magenta]"

        if path and path.exists():
            component_table.add_row(
                display_name, "[green]✓ found[/green]", f"[green]{path}[/green] {source_label}"
            )
        elif path:
            component_table.add_row(
                display_name, "[red]✗ not found[/red]", f"[red]{path}[/red] {source_label}"
            )
        else:
            component_table.add_row(
                display_name, "[dim]○ not provided[/dim]", "[dim]will be skipped[/dim]"
            )

    if skip_tui:
        component_table.add_row("TUI Binary", "[dim]○ skipped[/dim]", "[dim]--skip-tui flag[/dim]")
    if skip_webui:
        component_table.add_row("Web UI", "[dim]○ skipped[/dim]", "[dim]--skip-webui flag[/dim]")

    panel_content = (
        f"[bold]Building Fat Binary[/bold]\n\n"
        f"Output: [cyan]{output_path}[/cyan]\n"
        f"Version: [cyan]{version}[/cyan]\n"
        f"Strict mode: [cyan]{'yes' if strict else 'no'}[/cyan]\n"
        f"Auto-detect: [cyan]{'yes' if auto_detect else 'no'}[/cyan]\n"
    )

    console.print(
        Panel(
            panel_content,
            title="[bold cyan]Doomsday Build Binary[/bold cyan]",
            border_style="cyan",
        )
    )
    console.print()
    console.print(component_table)
    console.print()

    # Warn if no major components provided
    has_python = components["python_dir"] and components["python_dir"].exists()
    has_binaries = any(
        components[k] and components[k].exists()
        for k in ["ollama_binary", "kiwix_serve_binary", "kiwix_manage_binary", "tui_binary"]
    )
    has_webui = components["webui_dir"] and components["webui_dir"].exists() and not skip_webui

    if not has_python and not has_binaries and not has_webui:
        if strict:
            console.print(
                Panel(
                    "[bold red]✗ Build failed - No components provided[/bold red]\n\n"
                    "No components were provided or auto-detected. In strict mode (default),\n"
                    "at least one component must be bundled.\n\n"
                    "[bold]To fix this:[/bold]\n"
                    "  1. Run [cyan]doomsday download-components[/cyan] to download components\n"
                    "  2. Build TUI: [cyan]cd tui && cargo build --release[/cyan]\n"
                    "  3. Build WebUI: [cyan]cd webui && npm install && npm run build[/cyan]\n\n"
                    "Or use [cyan]--no-strict[/cyan] to build without components (dev only).",
                    title="[bold red]Build Failed[/bold red]",
                    border_style="red",
                )
            )
            raise typer.Exit(1)
        else:
            console.print(
                "[yellow]⚠ Warning:[/yellow] No components provided. The fat binary will only contain "
                "the launcher and application code.\n"
                "[dim]This is useful for development but won't work as a standalone binary.[/dim]\n"
            )

    # Create builder
    builder = BundleBuilder(
        output_dir=output_dir,
        version=version,
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console,
    ) as progress:
        task = progress.add_task("Building fat binary...", total=100)

        def on_progress(stage: str, pct: float):
            progress.update(task, completed=int(pct * 100), description=stage)

        builder.set_progress_callback(on_progress)

        try:
            result_path = await builder.build(
                python_dir=components["python_dir"],
                ollama_binary=components["ollama_binary"],
                kiwix_serve_binary=components["kiwix_serve_binary"],
                kiwix_manage_binary=components["kiwix_manage_binary"],
                tui_binary=components["tui_binary"],
                webui_dir=components["webui_dir"],
                launcher_binary=components["launcher_binary"],
                skip_tui=skip_tui,
                skip_webui=skip_webui,
                strict=strict,
                include_gpu_libs=not skip_gpu_libs,
            )

            size_mb = result_path.stat().st_size / (1024 * 1024)

            # Get build result for detailed output
            build_result = builder.get_build_result()

            # Create summary table
            summary_table = Table(show_header=True, header_style="bold")
            summary_table.add_column("Component", style="cyan")
            summary_table.add_column("Status")

            if build_result:
                for name, status in build_result.components.items():
                    if status.bundled:
                        summary_table.add_row(name, "[green]✓ bundled[/green]")
                    elif status.requested:
                        summary_table.add_row(name, f"[red]✗ {status.error or 'failed'}[/red]")
                    else:
                        summary_table.add_row(name, "[dim]○ skipped[/dim]")

            console.print()
            console.print(
                Panel(
                    f"[bold green]✓ Fat binary created successfully![/bold green]\n\n"
                    f"Output: [cyan]{result_path}[/cyan]\n"
                    f"Size: [cyan]{size_mb:.1f} MB[/cyan]\n"
                    f"Version: [cyan]{version}[/cyan]",
                    title="[bold green]Build Complete[/bold green]",
                    border_style="green",
                )
            )
            console.print()
            console.print("[bold]Bundled Components:[/bold]")
            console.print(summary_table)

            # Show warnings if any requested components were not bundled
            if build_result:
                missing = build_result.get_missing_requested()
                if missing:
                    console.print()
                    console.print(
                        f"[yellow]⚠ Warning:[/yellow] The following requested components were NOT bundled: "
                        f"[red]{', '.join(missing)}[/red]\n"
                        f"[dim]Use --strict to fail the build when this happens.[/dim]"
                    )

        except BundleValidationError as e:
            console.print()
            console.print(
                Panel(
                    f"[bold red]✗ Build failed - Validation error[/bold red]\n\n"
                    f"Error: {e}\n\n"
                    f"[dim]This error occurred because --strict mode was enabled and a "
                    f"requested component could not be bundled.[/dim]",
                    title="[bold red]Build Failed[/bold red]",
                    border_style="red",
                )
            )
            raise typer.Exit(1)
        except FileNotFoundError as e:
            console.print()
            console.print(
                Panel(
                    f"[bold red]✗ Build failed - Missing component[/bold red]\n\n"
                    f"Error: {e}\n\n"
                    f"[dim]Hint: Download required components first or provide paths explicitly[/dim]",
                    title="[bold red]Build Failed[/bold red]",
                    border_style="red",
                )
            )
            raise typer.Exit(1)
        except Exception as e:
            console.print()
            console.print(
                Panel(
                    f"[bold red]✗ Build failed[/bold red]\n\nError: {e}",
                    title="[bold red]Build Failed[/bold red]",
                    border_style="red",
                )
            )
            raise typer.Exit(1)


@app.command()
def run(
    data: str = typer.Argument(
        ...,
        help="Path to the data directory containing models/ and zim/ subdirectories.",
    ),
    web: bool = typer.Option(
        False,
        "--web",
        "-w",
        help="Open web UI in browser instead of TUI.",
    ),
    headless: bool = typer.Option(
        False,
        "--headless",
        help="Run in headless mode (API server only, no UI).",
    ),
    port: int = typer.Option(
        8000,
        "--port",
        "-p",
        help="Port for the API server.",
    ),
    ollama_binary: str = typer.Option(
        None,
        "--ollama-binary",
        help="Path to the ollama binary (auto-detected if not specified).",
    ),
    kiwix_serve_binary: str = typer.Option(
        None,
        "--kiwix-serve",
        help="Path to the kiwix-serve binary (auto-detected if not specified).",
    ),
    kiwix_manage_binary: str = typer.Option(
        None,
        "--kiwix-manage",
        help="Path to the kiwix-manage binary (auto-detected if not specified).",
    ),
    skip_ollama: bool = typer.Option(
        False,
        "--skip-ollama",
        help="Don't start Ollama (use external instance).",
    ),
    skip_kiwix: bool = typer.Option(
        False,
        "--skip-kiwix",
        help="Don't start Kiwix (use external instance).",
    ),
    log_level: str = typer.Option(
        "info",
        "--log-level",
        "-l",
        help="Log level: debug, info, warning, error.",
    ),
    log_file: str = typer.Option(
        None,
        "--log-file",
        help="Path to log file (in addition to console output).",
    ),
) -> None:
    """
    Run Doomsday with all services (Ollama, Kiwix, API).

    This is the primary way to run Doomsday. It starts all required services:

    - Ollama LLM server (for AI inference)
    - Kiwix knowledge server (for offline Wikipedia/knowledge)
    - FastAPI agent runtime (for the chat API)
    - TUI or Web UI (for user interaction)

    Example:
        doomsday run ./data              # Run with TUI
        doomsday run ./data --web        # Run with web browser
        doomsday run ./data --headless   # API only, no UI
        doomsday run ./data --log-level debug  # Debug logging
    """
    from pathlib import Path as PathLib
    from doomsday.supervisor import Supervisor, SupervisorConfig, LogConfig, LogLevel

    data_path = PathLib(data).expanduser().resolve()

    if not data_path.exists():
        console.print(f"[red]Error:[/red] Data directory not found: {data_path}")
        raise typer.Exit(1)

    # Parse log level
    try:
        level = LogLevel(log_level.lower())
    except ValueError:
        console.print(f"[red]Error:[/red] Invalid log level: {log_level}")
        console.print("[dim]Valid options: debug, info, warning, error[/dim]")
        raise typer.Exit(1)

    # Build log configuration
    log_config = LogConfig(
        level=level,
        console_enabled=True,
        console_rich=True,
        file_enabled=log_file is not None,
        file_path=PathLib(log_file) if log_file else None,
    )

    # Build configuration
    config = SupervisorConfig(
        data_dir=data_path,
        api_port=port,
        web_mode=web,
        headless=headless,
        skip_ollama=skip_ollama,
        skip_kiwix=skip_kiwix,
        ollama_binary=PathLib(ollama_binary) if ollama_binary else None,
        kiwix_serve_binary=PathLib(kiwix_serve_binary) if kiwix_serve_binary else None,
        kiwix_manage_binary=PathLib(kiwix_manage_binary) if kiwix_manage_binary else None,
        log_config=log_config,
    )

    # Display startup info
    mode = "web" if web else "headless" if headless else "TUI"
    console.print(
        Panel(
            f"[bold green]🌑 Starting Doomsday[/bold green]\n\n"
            f"Data directory: [cyan]{data_path}[/cyan]\n"
            f"API port: [cyan]{port}[/cyan]\n"
            f"Mode: [cyan]{mode}[/cyan]\n\n"
            f"[dim]Press Ctrl+C to stop[/dim]",
            title="[bold]doomsday run[/bold]",
            border_style="green",
        )
    )

    # Run the supervisor
    supervisor = Supervisor(config)
    try:
        asyncio.run(supervisor.start())
    except KeyboardInterrupt:
        console.print("\n[yellow]Shutting down...[/yellow]")


if __name__ == "__main__":
    app()
