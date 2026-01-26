"""
Catalog command for Doomsday OS CLI.

Displays available ZIM files and LLM models from the catalog.
"""

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from doomsday.config.catalog import Catalog, load_catalog, ZimEntry, ModelEntry, ComponentEntry

app = typer.Typer(help="Browse available ZIM files and LLM models.")
console = Console()


def format_size(size_gb: float) -> str:
    """Format size in GB with appropriate precision."""
    if size_gb < 0.1:
        return f"{size_gb * 1024:.0f} MB"
    elif size_gb < 1:
        return f"{size_gb * 1024:.0f} MB"
    elif size_gb < 10:
        return f"{size_gb:.1f} GB"
    else:
        return f"{size_gb:.0f} GB"


def get_ram_tier_emoji(ram_gb: int) -> str:
    """Get emoji indicator for RAM requirements."""
    if ram_gb <= 4:
        return "🟢"  # Low
    elif ram_gb <= 8:
        return "🟡"  # Medium
    else:
        return "🔴"  # High


def display_zim_table(zims: list[ZimEntry], title: str = "ZIM Files") -> None:
    """Display a table of ZIM file entries."""
    table = Table(
        title=title,
        title_style="bold cyan",
        show_header=True,
        header_style="bold magenta",
        border_style="dim",
    )
    
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="white")
    table.add_column("Size", justify="right", style="green")
    table.add_column("Recommended For", style="yellow")
    table.add_column("Description", style="dim")
    
    for zim in zims:
        recommended = ", ".join(zim.recommended_for) if zim.recommended_for else "-"
        table.add_row(
            zim.id,
            zim.name,
            format_size(zim.size_gb),
            recommended,
            zim.description[:40] + "..." if len(zim.description) > 40 else zim.description,
        )
    
    console.print(table)


def display_model_table(models: list[ModelEntry], title: str = "LLM Models") -> None:
    """Display a table of LLM model entries."""
    table = Table(
        title=title,
        title_style="bold cyan",
        show_header=True,
        header_style="bold magenta",
        border_style="dim",
    )
    
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="white")
    table.add_column("Size", justify="right", style="green")
    table.add_column("Min RAM", justify="right", style="yellow")
    table.add_column("Tools", justify="center")
    table.add_column("Description", style="dim")
    
    for model in models:
        ram_emoji = get_ram_tier_emoji(model.min_ram_gb)
        tools_emoji = "✅" if model.supports_tools else "❌"
        table.add_row(
            model.id,
            model.name,
            format_size(model.size_gb),
            f"{ram_emoji} {model.min_ram_gb} GB",
            tools_emoji,
            model.description[:35] + "..." if len(model.description) > 35 else model.description,
        )
    
    console.print(table)


@app.callback(invoke_without_command=True)
def catalog_main(
    ctx: typer.Context,
    catalog_path: str | None = typer.Option(
        None,
        "--catalog", "-c",
        help="Path to custom catalog.toml file.",
    ),
) -> None:
    """
    Browse available ZIM files and LLM models.
    
    Without a subcommand, shows a summary of the catalog.
    """
    # Store catalog path for subcommands
    ctx.ensure_object(dict)
    ctx.obj["catalog_path"] = catalog_path
    
    # If no subcommand, show summary
    if ctx.invoked_subcommand is None:
        try:
            cat = load_catalog(catalog_path)
        except FileNotFoundError as e:
            console.print(f"[red]Error:[/red] {e}")
            raise typer.Exit(1)
        
        console.print()
        console.print(
            Panel(
                f"[bold]📚 ZIM Files:[/bold] {len(cat.zim)} available\n"
                f"[bold]🤖 LLM Models:[/bold] {len(cat.model)} available\n\n"
                f"Use [cyan]doomsday catalog zim[/cyan] to see ZIM files\n"
                f"Use [cyan]doomsday catalog models[/cyan] to see models",
                title="[bold cyan]Doomsday OS Catalog[/bold cyan]",
                border_style="cyan",
            )
        )
        console.print()
        
        # Quick summary
        total_zim_size = sum(z.size_gb for z in cat.zim)
        min_model_ram = min(m.min_ram_gb for m in cat.model) if cat.model else 0
        
        console.print(f"  Total ZIM storage needed (all files): [green]{format_size(total_zim_size)}[/green]")
        console.print(f"  Minimum RAM for any model: [yellow]{min_model_ram} GB[/yellow]")
        console.print()


@app.command("zim")
def show_zim(
    ctx: typer.Context,
    agent: str | None = typer.Option(
        None,
        "--agent", "-a",
        help="Filter by recommended agent (medical, general, survival).",
    ),
    max_size: float | None = typer.Option(
        None,
        "--max-size", "-s",
        help="Maximum size in GB.",
    ),
) -> None:
    """
    Show available ZIM files.
    
    ZIM files are offline knowledge bases that can be searched by agents.
    """
    catalog_path = ctx.obj.get("catalog_path")
    
    try:
        cat = load_catalog(catalog_path)
    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)
    
    zims = cat.zim
    
    # Apply filters
    if agent:
        zims = [z for z in zims if agent.lower() in z.recommended_for]
    if max_size is not None:
        zims = [z for z in zims if z.size_gb <= max_size]
    
    if not zims:
        console.print("[yellow]No ZIM files match the criteria.[/yellow]")
        return
    
    console.print()
    
    title = "Available ZIM Files"
    if agent:
        title += f" (recommended for {agent})"
    if max_size:
        title += f" (≤ {format_size(max_size)})"
    
    display_zim_table(zims, title)
    console.print()
    
    # Show totals
    total_size = sum(z.size_gb for z in zims)
    console.print(f"  Showing {len(zims)} of {len(cat.zim)} ZIM files")
    console.print(f"  Total size: [green]{format_size(total_size)}[/green]")
    console.print()


@app.command("models")
def show_models(
    ctx: typer.Context,
    ram: int | None = typer.Option(
        None,
        "--ram", "-r",
        help="Filter by available RAM in GB.",
    ),
    tools_only: bool = typer.Option(
        False,
        "--tools-only", "-t",
        help="Only show models that support tool calling.",
    ),
) -> None:
    """
    Show available LLM models.
    
    Models are sorted by RAM requirements. Use --ram to filter
    by your system's available RAM.
    """
    catalog_path = ctx.obj.get("catalog_path")
    
    try:
        cat = load_catalog(catalog_path)
    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)
    
    models = cat.model
    
    # Apply filters
    if ram is not None:
        models = [m for m in models if m.min_ram_gb <= ram]
    if tools_only:
        models = [m for m in models if m.supports_tools]
    
    # Sort by RAM requirement
    models = sorted(models, key=lambda m: m.min_ram_gb)
    
    if not models:
        console.print("[yellow]No models match the criteria.[/yellow]")
        if ram:
            console.print(f"[dim]Try increasing --ram (current: {ram} GB)[/dim]")
        return
    
    console.print()
    
    title = "Available LLM Models"
    if ram:
        title += f" (for {ram} GB RAM)"
    
    display_model_table(models, title)
    console.print()
    
    # Show recommendations
    if models:
        best = models[0]  # Smallest that fits
        console.print(f"  [bold]Recommended for your system:[/bold] [cyan]{best.id}[/cyan]")
        if ram and ram >= 16:
            larger = [m for m in models if m.min_ram_gb >= 8]
            if larger:
                console.print(f"  [bold]Best quality option:[/bold] [cyan]{larger[-1].id}[/cyan]")
    console.print()


@app.command("info")
def show_info(
    ctx: typer.Context,
    item_id: str = typer.Argument(
        ...,
        help="ID of the ZIM file or model to show details for.",
    ),
) -> None:
    """
    Show detailed information about a ZIM file or model.
    """
    catalog_path = ctx.obj.get("catalog_path")
    
    try:
        cat = load_catalog(catalog_path)
    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)
    
    # Check if it's a ZIM file
    zim = cat.get_zim(item_id)
    if zim:
        console.print()
        console.print(Panel(
            f"[bold]Name:[/bold] {zim.name}\n"
            f"[bold]ID:[/bold] {zim.id}\n"
            f"[bold]Size:[/bold] {format_size(zim.size_gb)}\n"
            f"[bold]Language:[/bold] {zim.language}\n"
            f"[bold]Recommended for:[/bold] {', '.join(zim.recommended_for) or 'general use'}\n"
            f"[bold]Checksum:[/bold] {zim.checksum or 'not available'}\n\n"
            f"[bold]Description:[/bold]\n{zim.description}\n\n"
            f"[bold]Download URL:[/bold]\n[dim]{zim.url}[/dim]",
            title=f"[bold cyan]📚 {zim.name}[/bold cyan]",
            border_style="cyan",
        ))
        console.print()
        return
    
    # Check if it's a model
    model = cat.get_model(item_id)
    if model:
        tools_status = "[green]Yes[/green]" if model.supports_tools else "[red]No[/red]"
        console.print()
        console.print(Panel(
            f"[bold]Name:[/bold] {model.name}\n"
            f"[bold]ID:[/bold] {model.id}\n"
            f"[bold]Size:[/bold] {format_size(model.size_gb)}\n"
            f"[bold]Minimum RAM:[/bold] {model.min_ram_gb} GB\n"
            f"[bold]Tool Calling:[/bold] {tools_status}\n"
            f"[bold]Recommended for:[/bold] {', '.join(model.recommended_for) or 'general use'}\n\n"
            f"[bold]Description:[/bold]\n{model.description}",
            title=f"[bold cyan]🤖 {model.name}[/bold cyan]",
            border_style="cyan",
        ))
        console.print()
        return
    
    console.print(f"[red]Error:[/red] No ZIM file or model found with ID: {item_id}")
    raise typer.Exit(1)


def display_component_table(components: list[ComponentEntry], title: str = "Binary Components") -> None:
    """Display a table of binary component entries."""
    table = Table(
        title=title,
        title_style="bold cyan",
        show_header=True,
        header_style="bold magenta",
        border_style="dim",
    )
    
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="white")
    table.add_column("Version", style="green")
    table.add_column("Platform", style="yellow")
    table.add_column("Size", justify="right", style="green")
    table.add_column("Extract Type", style="dim")
    
    for comp in components:
        table.add_row(
            comp.id,
            comp.name,
            comp.version,
            comp.platform,
            f"{comp.size_mb} MB",
            comp.extract_type,
        )
    
    console.print(table)


@app.command("components")
def show_components(
    ctx: typer.Context,
    platform: str | None = typer.Option(
        None,
        "--platform", "-p",
        help="Filter by platform (linux-x86_64, linux-aarch64).",
    ),
) -> None:
    """
    Show available binary components for fat binary builds.
    
    Components are external dependencies that get bundled into
    the doomsday fat binary:
    
    - python: Python 3.13 standalone interpreter
    - ollama: LLM server with model management
    - kiwix: kiwix-serve and kiwix-manage for ZIM files
    """
    catalog_path = ctx.obj.get("catalog_path")
    
    try:
        cat = load_catalog(catalog_path)
    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)
    
    components = cat.component
    
    # Apply filters
    if platform:
        components = [c for c in components if c.platform == platform]
    
    if not components:
        console.print("[yellow]No components match the criteria.[/yellow]")
        if platform:
            console.print(f"[dim]Available platforms: linux-x86_64, linux-aarch64[/dim]")
        return
    
    console.print()
    
    title = "Binary Components"
    if platform:
        title += f" ({platform})"
    
    display_component_table(components, title)
    console.print()
    
    # Group by platform for summary
    platforms = set(c.platform for c in components)
    for plat in sorted(platforms):
        plat_components = [c for c in components if c.platform == plat]
        total_size = sum(c.size_mb for c in plat_components)
        console.print(f"  {plat}: {len(plat_components)} components, total [green]{total_size} MB[/green]")
    
    console.print()
    console.print("[dim]Use 'doomsday download-components' to download these components.[/dim]")
    console.print()
