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


def get_model_compatibility_status(model: ModelEntry, ram_gb: int) -> tuple[str, str]:
    """
    Get compatibility status for a model given available RAM.
    
    Returns:
        Tuple of (status_emoji, style) for display
    """
    if model.min_ram_gb <= ram_gb * 0.5:
        return "✓", "green"  # Plenty of headroom
    elif model.min_ram_gb <= ram_gb:
        return "~", "yellow"  # Will run but tight
    else:
        return "✗", "red"  # Won't run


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
            "  [green]2.[/green] LLM models based on your hardware\n"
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
            "LLM models will be compatible.",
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
    console.print("[dim]Minimum: 8 GB, includes OS + models + knowledge bases[/dim]")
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


def prompt_models(catalog: Catalog, hardware: HardwareConfig) -> list[ModelConfig]:
    """
    Prompt user to select LLM models (supports multiple).
    
    Shows compatibility status for each model without forcing a recommendation.
    """
    console.print(
        Panel(
            "[bold]Step 2: LLM Model Selection[/bold]\n\n"
            "Choose the AI models to include in your image.\n"
            "You can select [bold]multiple models[/bold] for runtime flexibility.\n\n"
            f"Based on your [cyan]{hardware.ram_gb} GB RAM[/cyan], compatibility is shown below.",
            border_style="blue",
        )
    )
    console.print()

    all_models = catalog.model
    if not all_models:
        console.print(
            "[red]No models found in catalog.[/red]\n"
        )
        raise typer.Exit(1)

    # Sort by min_ram (smallest first)
    all_models = sorted(all_models, key=lambda m: m.min_ram_gb)

    # Display table with compatibility
    table = Table(
        title=f"Available Models (Your RAM: {hardware.ram_gb} GB)",
        title_style="bold green",
        show_header=True,
        header_style="bold magenta",
        border_style="dim",
    )

    table.add_column("#", style="cyan", justify="right", width=3)
    table.add_column("Status", justify="center", width=6)
    table.add_column("Model", style="white")
    table.add_column("Size", justify="right", style="green")
    table.add_column("Min RAM", justify="right")
    table.add_column("Description", style="dim", max_width=40)

    for i, model in enumerate(all_models, 1):
        status, style = get_model_compatibility_status(model, hardware.ram_gb)
        ram_style = style
        table.add_row(
            str(i),
            f"[{style}]{status}[/{style}]",
            model.name,
            format_size(model.size_gb),
            f"[{ram_style}]{model.min_ram_gb} GB[/{ram_style}]",
            model.description[:40] + "..." if len(model.description) > 40 else model.description,
        )

    console.print(table)
    console.print()

    # Legend
    console.print("[green]✓[/green] Will run comfortably  [yellow]~[/yellow] Will run (tight)  [red]✗[/red] Won't fit in RAM")
    console.print()

    # Prompt selection (supports multiple)
    console.print(
        "[cyan]Enter the numbers of models to include, separated by commas.[/cyan]"
    )
    console.print(f"[dim]Example: 1,3 for multiple models, or just 1 for a single model[/dim]")
    console.print()

    # Find a sensible default (first model that fits comfortably)
    default_idx = "1"
    for i, model in enumerate(all_models, 1):
        if model.min_ram_gb <= hardware.ram_gb:
            default_idx = str(i)
            break

    while True:
        selection = Prompt.ask(
            "  Select models",
            default=default_idx,
            console=console,
        ).strip()

        try:
            indices = [int(x.strip()) for x in selection.split(",")]
            if all(1 <= i <= len(all_models) for i in indices):
                selected_models = [all_models[i - 1] for i in indices]
                
                # Warn about incompatible models
                incompatible = [m for m in selected_models if m.min_ram_gb > hardware.ram_gb]
                if incompatible:
                    console.print()
                    console.print(
                        f"[yellow]⚠ Warning:[/yellow] The following models may not run with {hardware.ram_gb} GB RAM:"
                    )
                    for m in incompatible:
                        console.print(f"    • {m.name} (requires {m.min_ram_gb} GB)")
                    console.print()
                    if not Confirm.ask(
                        "  Include anyway?",
                        default=False,
                        console=console,
                    ):
                        continue
                break
            else:
                console.print(f"[red]Please enter numbers between 1 and {len(all_models)}[/red]")
        except ValueError:
            console.print("[red]Invalid input. Enter numbers separated by commas.[/red]")

    console.print()
    total_size = sum(m.size_gb for m in selected_models)
    console.print(
        f"[green]✓[/green] Selected [bold]{len(selected_models)}[/bold] model(s) "
        f"({format_size(total_size)} total):"
    )
    for model in selected_models:
        status, style = get_model_compatibility_status(model, hardware.ram_gb)
        console.print(f"    [{style}]{status}[/{style}] {model.name} ({format_size(model.size_gb)})")
    console.print()

    # Convert to ModelConfig list
    return [
        ModelConfig(
            id=model.id,
            name=model.name,
            min_ram_gb=model.min_ram_gb,
            size_gb=model.size_gb,
        )
        for model in selected_models
    ]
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
    models: list[ModelConfig],
) -> list[ZimConfig]:
    """Prompt user to select ZIM knowledge bases."""
    # Calculate total model size
    total_model_size = sum(m.size_gb for m in models)
    
    console.print(
        Panel(
            "[bold]Step 3: Knowledge Base Selection[/bold]\n\n"
            "Choose which offline knowledge bases to include.\n"
            f"Available storage after OS + models: ~[cyan]{hardware.storage_gb - 4 - total_model_size:.0f} GB[/cyan]",
            border_style="blue",
        )
    )
    console.print()

    # Calculate available storage (rough estimate)
    # OS ~2GB, Models ~total_model_size, some overhead
    reserved_storage = 4 + total_model_size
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
    
    # Models
    if config.models:
        model_names = ", ".join(m.name for m in config.models)
        total_model_size = config.get_total_models_size_gb()
        summary.add_row("Models:", f"{len(config.models)} model(s) ({format_size(total_model_size)})")
        for m in config.models:
            active = " [active]" if m.id == config.active_model_id else ""
            summary.add_row("", f"  • {m.name}{active}")
    else:
        summary.add_row("Models:", "None selected")
    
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

        # Prompt for models (multiple)
        models = prompt_models(catalog, hardware)

        # Prompt for ZIM files
        zim_files = prompt_zim_files(catalog, hardware, models)

        # Prompt for name
        name = prompt_name()

        # Create config with multi-model support
        config = DoomsdayConfig(
            name=name,
            hardware=hardware,
            models=models,
            active_model_id=models[0].id if models else None,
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
