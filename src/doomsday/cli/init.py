"""
Init command for Doomsday OS CLI.

Interactive TUI for creating a new doomsday.toml configuration.
Uses Rich for beautiful terminal UI with prompts and selections.
"""

from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.table import Table
from rich.text import Text

from doomsday.config.catalog import Catalog, load_catalog, ZimEntry, ModelEntry
from doomsday.config.schema import (
    DoomsdayConfig,
    HardwareConfig,
    ModelConfig,
    ZimConfig,
)
from doomsday.config.loader import save_config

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


def get_ram_tier(ram_gb: int) -> str:
    """Get RAM tier description."""
    if ram_gb <= 4:
        return "Low"
    elif ram_gb <= 8:
        return "Medium"
    elif ram_gb <= 16:
        return "High"
    else:
        return "Very High"


def display_welcome() -> None:
    """Display welcome message and explanation."""
    console.print()
    console.print(
        Panel(
            "[bold cyan]Welcome to Doomsday OS Configuration Wizard[/bold cyan]\n\n"
            "This wizard will help you create a configuration file for building\n"
            "your custom, offline, AI-powered operating system.\n\n"
            "We'll configure:\n"
            "  [green]1.[/green] Target hardware (RAM, storage)\n"
            "  [green]2.[/green] LLM model based on your hardware\n"
            "  [green]3.[/green] Knowledge bases (ZIM files) to include\n\n"
            "[dim]Press Ctrl+C at any time to cancel.[/dim]",
            title="🌑 [bold]Doomsday OS[/bold]",
            border_style="cyan",
        )
    )
    console.print()


def prompt_hardware() -> HardwareConfig:
    """Prompt user for hardware specifications."""
    console.print(
        Panel(
            "[bold]Step 1: Hardware Specifications[/bold]\n\n"
            "Tell us about your target hardware. This determines which\n"
            "LLM model and knowledge bases are recommended.",
            border_style="blue",
        )
    )
    console.print()

    # RAM
    console.print("[cyan]How much RAM does your target system have?[/cyan]")
    console.print("[dim]Minimum: 4 GB, Recommended: 8+ GB[/dim]")
    ram_gb = IntPrompt.ask(
        "  RAM (GB)",
        default=8,
        console=console,
    )
    ram_gb = max(4, ram_gb)  # Enforce minimum

    # Storage
    console.print()
    console.print("[cyan]How much storage space can you allocate?[/cyan]")
    console.print("[dim]Minimum: 8 GB, includes OS + model + knowledge bases[/dim]")
    storage_gb = IntPrompt.ask(
        "  Storage (GB)",
        default=32,
        console=console,
    )
    storage_gb = max(8, storage_gb)  # Enforce minimum

    # GPU (optional)
    console.print()
    has_gpu = Confirm.ask(
        "  Does the target have an NVIDIA GPU for acceleration?",
        default=False,
        console=console,
    )

    console.print()
    tier = get_ram_tier(ram_gb)
    console.print(
        f"[green]✓[/green] Hardware: [bold]{ram_gb} GB RAM[/bold] ({tier}), "
        f"[bold]{storage_gb} GB storage[/bold], GPU: {'Yes' if has_gpu else 'No'}"
    )
    console.print()

    return HardwareConfig(
        ram_gb=ram_gb,
        storage_gb=storage_gb,
        has_gpu=has_gpu,
    )


def prompt_model(catalog: Catalog, hardware: HardwareConfig) -> ModelConfig:
    """Prompt user to select an LLM model."""
    console.print(
        Panel(
            "[bold]Step 2: LLM Model Selection[/bold]\n\n"
            "Choose the AI model that will power your agents.\n"
            f"Based on your [cyan]{hardware.ram_gb} GB RAM[/cyan], "
            "compatible models are shown below.",
            border_style="blue",
        )
    )
    console.print()

    # Get compatible models
    compatible_models = catalog.get_models_for_ram(hardware.ram_gb)

    if not compatible_models:
        console.print(
            "[red]No compatible models found for your RAM.[/red]\n"
            "Minimum 4 GB RAM is required."
        )
        raise typer.Exit(1)

    # Sort by size (smallest first for low RAM)
    compatible_models.sort(key=lambda m: m.size_gb)

    # Display table
    table = Table(
        title=f"Compatible Models (≤ {hardware.ram_gb} GB RAM)",
        title_style="bold green",
        show_header=True,
        header_style="bold magenta",
        border_style="dim",
    )

    table.add_column("#", style="cyan", justify="right", width=3)
    table.add_column("Model", style="white")
    table.add_column("Size", justify="right", style="green")
    table.add_column("Min RAM", justify="right", style="yellow")
    table.add_column("Description", style="dim", max_width=50)

    for i, model in enumerate(compatible_models, 1):
        # Highlight recommended model
        style = "bold" if i == 1 else ""
        rec = " ⭐" if i == 1 else ""
        table.add_row(
            str(i),
            f"{model.name}{rec}",
            format_size(model.size_gb),
            f"{model.min_ram_gb} GB",
            model.description[:50] + "..." if len(model.description) > 50 else model.description,
            style=style,
        )

    console.print(table)
    console.print()

    # Prompt selection
    console.print("[dim]⭐ = Recommended for your hardware[/dim]")
    console.print()

    while True:
        choice = IntPrompt.ask(
            "  Select model number",
            default=1,
            console=console,
        )
        if 1 <= choice <= len(compatible_models):
            break
        console.print(f"[red]Please enter a number between 1 and {len(compatible_models)}[/red]")

    selected = compatible_models[choice - 1]
    console.print()
    console.print(f"[green]✓[/green] Selected: [bold]{selected.name}[/bold] ({format_size(selected.size_gb)})")
    console.print()

    return ModelConfig(
        id=selected.id,
        name=selected.name,
        min_ram_gb=selected.min_ram_gb,
    )


def prompt_zim_files(
    catalog: Catalog,
    hardware: HardwareConfig,
    model: ModelConfig,
) -> list[ZimConfig]:
    """Prompt user to select ZIM knowledge bases."""
    console.print(
        Panel(
            "[bold]Step 3: Knowledge Base Selection[/bold]\n\n"
            "Choose which offline knowledge bases to include.\n"
            f"Available storage after OS + model: ~[cyan]{hardware.storage_gb - 4 - model.min_ram_gb:.0f} GB[/cyan]",
            border_style="blue",
        )
    )
    console.print()

    # Calculate available storage (rough estimate)
    # OS ~2GB, Model ~model.size_gb, some overhead
    reserved_storage = 4 + model.min_ram_gb
    available_storage = max(0, hardware.storage_gb - reserved_storage)

    # Get all ZIMs that fit
    all_zims = catalog.zim
    fitting_zims = [z for z in all_zims if z.size_gb <= available_storage]

    if not fitting_zims:
        console.print(
            "[yellow]Warning: Limited storage available for knowledge bases.[/yellow]\n"
            "Consider increasing storage allocation."
        )
        return []

    # Sort by size
    fitting_zims.sort(key=lambda z: z.size_gb)

    # Display table
    table = Table(
        title=f"Available Knowledge Bases (≤ {available_storage:.0f} GB)",
        title_style="bold green",
        show_header=True,
        header_style="bold magenta",
        border_style="dim",
    )

    table.add_column("#", style="cyan", justify="right", width=3)
    table.add_column("Name", style="white")
    table.add_column("Size", justify="right", style="green")
    table.add_column("For", style="yellow")
    table.add_column("Description", style="dim", max_width=40)

    for i, zim in enumerate(fitting_zims, 1):
        rec_for = ", ".join(zim.recommended_for[:2]) if zim.recommended_for else "-"
        table.add_row(
            str(i),
            zim.name,
            format_size(zim.size_gb),
            rec_for,
            zim.description[:40] + "..." if len(zim.description) > 40 else zim.description,
        )

    console.print(table)
    console.print()

    # Prompt selection
    console.print(
        "[cyan]Enter the numbers of knowledge bases to include, separated by commas.[/cyan]"
    )
    console.print(f"[dim]Example: 1,2,5 or 'all' for everything that fits, 'none' to skip[/dim]")
    console.print()

    while True:
        selection = Prompt.ask(
            "  Select",
            default="1",
            console=console,
        ).strip().lower()

        if selection == "none":
            selected_zims = []
            break
        elif selection == "all":
            # Select all that fit within budget
            selected_zims = []
            remaining = available_storage
            for zim in fitting_zims:
                if zim.size_gb <= remaining:
                    selected_zims.append(zim)
                    remaining -= zim.size_gb
            break
        else:
            try:
                indices = [int(x.strip()) for x in selection.split(",")]
                if all(1 <= i <= len(fitting_zims) for i in indices):
                    selected_zims = [fitting_zims[i - 1] for i in indices]
                    # Check total size
                    total_size = sum(z.size_gb for z in selected_zims)
                    if total_size > available_storage:
                        console.print(
                            f"[red]Total size ({format_size(total_size)}) exceeds "
                            f"available storage ({format_size(available_storage)})[/red]"
                        )
                        continue
                    break
                else:
                    console.print(f"[red]Please enter numbers between 1 and {len(fitting_zims)}[/red]")
            except ValueError:
                console.print("[red]Invalid input. Enter numbers separated by commas.[/red]")

    console.print()
    if selected_zims:
        total = sum(z.size_gb for z in selected_zims)
        console.print(f"[green]✓[/green] Selected [bold]{len(selected_zims)}[/bold] knowledge bases ({format_size(total)} total):")
        for zim in selected_zims:
            console.print(f"    • {zim.name} ({format_size(zim.size_gb)})")
    else:
        console.print("[yellow]No knowledge bases selected.[/yellow]")
    console.print()

    # Convert to ZimConfig
    return [
        ZimConfig(
            id=zim.id,
            name=zim.name,
            url=zim.url,
            size_gb=zim.size_gb,
            checksum=zim.checksum if zim.checksum else None,
        )
        for zim in selected_zims
    ]


def prompt_name() -> str:
    """Prompt for build name."""
    console.print("[cyan]Give your Doomsday OS build a name:[/cyan]")
    name = Prompt.ask(
        "  Build name",
        default="My Doomsday OS",
        console=console,
    )
    console.print()
    return name


def display_summary(config: DoomsdayConfig) -> None:
    """Display configuration summary."""
    console.print(
        Panel(
            "[bold]Configuration Summary[/bold]",
            border_style="green",
        )
    )
    console.print()

    # Build summary text
    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="cyan", justify="right")
    summary.add_column(style="white")

    summary.add_row("Build Name:", config.name)
    summary.add_row("Hardware:", f"{config.hardware.ram_gb} GB RAM, {config.hardware.storage_gb} GB storage")
    summary.add_row("Model:", f"{config.model.name} ({config.model.id})")
    
    if config.zim_files:
        zim_names = ", ".join(z.name for z in config.zim_files)
        total_size = sum(z.size_gb for z in config.zim_files)
        summary.add_row("Knowledge:", f"{len(config.zim_files)} files ({format_size(total_size)})")
    else:
        summary.add_row("Knowledge:", "None selected")

    console.print(summary)
    console.print()


def run_init_wizard(output_path: Path) -> DoomsdayConfig | None:
    """
    Run the interactive init wizard.
    
    Args:
        output_path: Path to save the configuration file
        
    Returns:
        The created configuration, or None if cancelled
    """
    try:
        # Load catalog
        catalog = load_catalog()

        # Welcome
        display_welcome()

        # Prompt for hardware
        hardware = prompt_hardware()

        # Prompt for model
        model = prompt_model(catalog, hardware)

        # Prompt for ZIM files
        zim_files = prompt_zim_files(catalog, hardware, model)

        # Prompt for name
        name = prompt_name()

        # Create config
        config = DoomsdayConfig(
            name=name,
            hardware=hardware,
            model=model,
            zim_files=zim_files,
        )

        # Display summary
        display_summary(config)

        # Confirm save
        if Confirm.ask(
            f"Save configuration to [cyan]{output_path}[/cyan]?",
            default=True,
            console=console,
        ):
            save_config(config, output_path)
            console.print()
            console.print(
                Panel(
                    f"[bold green]✓ Configuration saved![/bold green]\n\n"
                    f"Next steps:\n"
                    f"  [cyan]doomsday download {output_path}[/cyan]  — Download files\n"
                    f"  [cyan]doomsday build {output_path}[/cyan]     — Build ISO image",
                    border_style="green",
                )
            )
            return config
        else:
            console.print("[yellow]Configuration not saved.[/yellow]")
            return None

    except KeyboardInterrupt:
        console.print("\n[yellow]Configuration cancelled.[/yellow]")
        return None
