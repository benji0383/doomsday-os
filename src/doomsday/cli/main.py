"""
Doomsday OS CLI - Main entry point.

This is the primary CLI application for building Doomsday OS images.
"""

import typer
from rich.console import Console
from rich.panel import Panel

app = typer.Typer(
    name="doomsday",
    help="Build custom, bootable, air-gapped operating systems powered by AI Agents.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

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
    console.print(
        Panel(
            "[bold yellow]⚠️ Not yet implemented[/bold yellow]\n\n"
            "The interactive configuration wizard is coming soon.\n"
            "For now, create a [cyan]doomsday.toml[/cyan] file manually.",
            title="[bold]doomsday init[/bold]",
            border_style="yellow",
        )
    )


@app.command()
def catalog() -> None:
    """
    Show available ZIM files and LLM models.
    
    Displays the catalog of downloadable content with sizes
    and hardware recommendations.
    """
    console.print(
        Panel(
            "[bold yellow]⚠️ Not yet implemented[/bold yellow]\n\n"
            "The catalog browser is coming soon.\n"
            "Check [cyan]data/catalog.toml[/cyan] for available content.",
            title="[bold]doomsday catalog[/bold]",
            border_style="yellow",
        )
    )


@app.command()
def download(
    config: str = typer.Argument(
        "doomsday.toml",
        help="Path to configuration file.",
    ),
) -> None:
    """
    Download ZIM files and LLM models.
    
    Resumes interrupted downloads and verifies checksums.
    """
    console.print(
        Panel(
            "[bold yellow]⚠️ Not yet implemented[/bold yellow]\n\n"
            "The download manager is coming soon.\n"
            "Downloads will support resume and checksum verification.",
            title="[bold]doomsday download[/bold]",
            border_style="yellow",
        )
    )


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
        8080,
        "--port", "-p",
        help="Port for the agent runtime API.",
    ),
    host: str = typer.Option(
        "127.0.0.1",
        "--host", "-h",
        help="Host to bind to.",
    ),
) -> None:
    """
    Start the agent runtime server (development mode).
    
    Runs the FastAPI agent runtime for local testing.
    Requires Ollama and Kiwix to be running separately.
    """
    console.print(
        Panel(
            "[bold yellow]⚠️ Not yet implemented[/bold yellow]\n\n"
            "The agent runtime server is coming soon.\n"
            f"It will serve the agent API on [cyan]http://{host}:{port}[/cyan]",
            title="[bold]doomsday serve[/bold]",
            border_style="yellow",
        )
    )


if __name__ == "__main__":
    app()
