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
        "--output", "-o",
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
        "--output", "-o",
        help="Directory to save downloaded files.",
    ),
    force: bool = typer.Option(
        False,
        "--force", "-f",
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
    asyncio.run(_download_async(
        config_path=config,
        output_dir=output_dir,
        force=force,
        zim_only=zim_only,
        model_only=model_only,
    ))


async def _download_async(
    config_path: str,
    output_dir: str,
    force: bool,
    zim_only: bool,
    model_only: bool,
) -> None:
    """Async implementation of the download command."""
    from doomsday.config import load_config
    from doomsday.download import DownloadClient, DownloadProgress, DownloadSummary
    
    # Load configuration
    try:
        cfg = load_config(config_path)
    except FileNotFoundError:
        console.print(f"[red]Error:[/red] Configuration file not found: {config_path}")
        console.print(
            "\n[dim]Hint: Create a doomsday.toml file or run 'doomsday init'[/dim]"
        )
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error loading config:[/red] {e}")
        raise typer.Exit(1)
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Collect files to download
    downloads = []
    
    if not model_only:
        for zim in cfg.zim_files:
            file_path = output_path / f"{zim.id}.zim"
            downloads.append({
                "name": zim.name,
                "url": zim.url,
                "path": file_path,
                "size": int(zim.size_gb * 1024 * 1024 * 1024),
                "checksum": zim.checksum,
                "type": "zim",
            })
    
    if not zim_only and cfg.models:
        # For models, we use Ollama to pull them
        model_names = [m.name for m in cfg.models]
        model_ids = [m.id for m in cfg.models]
        console.print(
            Panel(
                f"[bold]Models ({len(cfg.models)}):[/bold]\n"
                + "\n".join(f"  • {m.name} ({m.id})" for m in cfg.models) + "\n\n"
                f"Use the following commands to download:\n"
                + "\n".join(f"  [cyan]ollama pull {m.id}[/cyan]" for m in cfg.models) + "\n\n"
                "Ollama handles model management separately.",
                title="[bold cyan]LLM Models[/bold cyan]",
                border_style="cyan",
            )
        )
    
    if not downloads:
        console.print("[yellow]No ZIM files configured for download.[/yellow]")
        console.print(
            "\n[dim]Add ZIM files to your doomsday.toml configuration.[/dim]"
        )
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



@app.command()
def build(
    config: str = typer.Argument(
        "doomsday.toml",
        help="Path to configuration file.",
    ),
    output: str = typer.Option(
        "doomsday.iso",
        "--output", "-o",
        help="Output ISO file path.",
    ),
) -> None:
    """
    Build a bootable Doomsday OS image.
    
    Creates a hybrid ISO that can be written to USB or used in a VM.
    """
    console.print(
        Panel(
            "[bold yellow]⚠️ Not yet implemented[/bold yellow]\n\n"
            "The image builder is coming soon.\n"
            "This will generate a bootable ISO with:\n"
            "- Fedora IoT base\n"
            "- Ollama + selected LLM\n"
            "- Kiwix + selected ZIM files\n"
            "- Agent runtime service",
            title="[bold]doomsday build[/bold]",
            border_style="yellow",
        )
    )


@app.command()
def serve(
    port: int = typer.Option(
        8000,
        "--port", "-p",
        help="Port for the agent runtime API.",
    ),
    host: str = typer.Option(
        "127.0.0.1",
        "--host", "-h",
        help="Host to bind to.",
    ),
    ollama_host: str = typer.Option(
        "http://localhost:11434",
        "--ollama-host",
        help="Ollama server URL.",
    ),
    ollama_model: str = typer.Option(
        "qwen3:1.7b",
        "--ollama-model",
        help="Ollama model to use.",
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
    os.environ["OLLAMA_MODEL"] = ollama_model
    os.environ["KIWIX_URL"] = kiwix_url
    
    console.print(
        Panel(
            f"[bold green]🚀 Starting Agent Runtime[/bold green]\n\n"
            f"API: [cyan]http://{host}:{port}[/cyan]\n"
            f"Ollama: [cyan]{ollama_host}[/cyan] ({ollama_model})\n"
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
def tui(
    api_url: str = typer.Option(
        "http://localhost:8000",
        "--api-url",
        help="Agent runtime API URL.",
    ),
    kiwix_url: str = typer.Option(
        "http://localhost:8080",
        "--kiwix-url",
        help="Kiwix server URL (for :kiwix command).",
    ),
    gui_url: str = typer.Option(
        None,
        "--gui-url",
        help="Web UI URL (defaults to api-url).",
    ),
) -> None:
    """
    Launch the TUI chat interface.
    
    Opens a terminal-based chat interface for interacting with agents.
    Requires the agent runtime server to be running (doomsday serve).
    
    Commands available in TUI:
      :kiwix [query]  Open Kiwix browser
      :gui            Open web UI
      :help           Show all commands
    """
    from doomsday.tui import DoomsdayApp
    
    console.print("[dim]Launching TUI...[/dim]")
    app_instance = DoomsdayApp(api_url=api_url, kiwix_url=kiwix_url, gui_url=gui_url)
    app_instance.run()


if __name__ == "__main__":
    app()
