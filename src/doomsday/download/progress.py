"""
Rich progress bar integration for downloads.

Provides beautiful progress displays for single and parallel downloads.
"""

from pathlib import Path
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    Progress,
    TaskID,
    BarColumn,
    DownloadColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
    TextColumn,
    SpinnerColumn,
)
from rich.table import Table
from rich.live import Live


def format_size(size_bytes: int) -> str:
    """Format bytes as human-readable size."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


class DownloadProgress:
    """
    Rich progress display for downloads.
    
    Provides a beautiful progress bar with:
    - File name
    - Download progress bar
    - Downloaded / Total size
    - Transfer speed
    - Time remaining
    
    Example:
        with DownloadProgress() as progress:
            task_id = progress.add_download("model.gguf", 4_000_000_000)
            # ... during download ...
            progress.update(task_id, downloaded=1_000_000, speed=5_000_000)
    """
    
    def __init__(self, console: Console | None = None):
        """
        Initialize progress display.
        
        Args:
            console: Rich console to use (creates new if None)
        """
        self.console = console or Console()
        self._progress: Progress | None = None
        self._tasks: dict[str, TaskID] = {}
    
    def __enter__(self) -> "DownloadProgress":
        """Start the progress display."""
        self._progress = Progress(
            SpinnerColumn(),
            TextColumn("[bold cyan]{task.fields[filename]}", justify="right"),
            BarColumn(bar_width=40),
            "[progress.percentage]{task.percentage:>3.1f}%",
            "•",
            DownloadColumn(),
            "•",
            TransferSpeedColumn(),
            "•",
            TimeRemainingColumn(),
            console=self.console,
            expand=True,
        )
        self._progress.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Stop the progress display."""
        if self._progress:
            self._progress.stop()
            self._progress = None
    
    def add_download(
        self,
        name: str,
        total_size: int,
        start_position: int = 0,
    ) -> TaskID:
        """
        Add a download task to track.
        
        Args:
            name: Display name for the download
            total_size: Total size in bytes
            start_position: Starting position for resumed downloads
            
        Returns:
            TaskID for updating progress
        """
        if not self._progress:
            raise RuntimeError("Progress not started. Use 'with' context.")
        
        task_id = self._progress.add_task(
            "download",
            filename=name,
            total=total_size,
            completed=start_position,
        )
        self._tasks[name] = task_id
        return task_id
    
    def update(
        self,
        task_id: TaskID,
        downloaded: int | None = None,
        advance: int | None = None,
        speed: float | None = None,
    ) -> None:
        """
        Update progress for a download task.
        
        Args:
            task_id: Task ID from add_download()
            downloaded: Total downloaded bytes (absolute position)
            advance: Bytes to add to current position
            speed: Current download speed in bytes/sec
        """
        if not self._progress:
            return
        
        if downloaded is not None:
            self._progress.update(task_id, completed=downloaded)
        elif advance is not None:
            self._progress.advance(task_id, advance)
    
    def mark_complete(self, task_id: TaskID) -> None:
        """Mark a download as complete."""
        if self._progress:
            task = self._progress._tasks.get(task_id)
            if task:
                self._progress.update(task_id, completed=task.total)
    
    def mark_error(self, task_id: TaskID, error: str) -> None:
        """Mark a download as failed."""
        if self._progress:
            self._progress.update(
                task_id,
                description=f"[red]Error: {error[:30]}...[/red]" if len(error) > 30 else f"[red]Error: {error}[/red]",
            )
    
    def create_callback(self, task_id: TaskID):
        """
        Create a progress callback function for DownloadClient.
        
        Returns:
            Callback function compatible with DownloadClient.download()
        """
        def callback(downloaded: int, total: int, speed: float) -> None:
            self.update(task_id, downloaded=downloaded)
        
        return callback


class DownloadSummary:
    """
    Display a summary of downloads.
    
    Shows a table with:
    - File name
    - Size
    - Status (completed, failed, pending)
    """
    
    def __init__(self, console: Console | None = None):
        """Initialize summary display."""
        self.console = console or Console()
        self._downloads: list[dict[str, Any]] = []
    
    def add_download(
        self,
        name: str,
        size: int,
        status: str = "pending",
        path: Path | None = None,
        error: str | None = None,
    ) -> None:
        """
        Add a download to the summary.
        
        Args:
            name: Display name
            size: Size in bytes
            status: "pending", "downloading", "completed", "failed"
            path: Local file path
            error: Error message if failed
        """
        self._downloads.append({
            "name": name,
            "size": size,
            "status": status,
            "path": path,
            "error": error,
        })
    
    def update_status(
        self,
        name: str,
        status: str,
        error: str | None = None,
    ) -> None:
        """Update the status of a download."""
        for dl in self._downloads:
            if dl["name"] == name:
                dl["status"] = status
                dl["error"] = error
                break
    
    def display(self) -> None:
        """Display the summary table."""
        table = Table(
            title="Download Summary",
            title_style="bold cyan",
            border_style="dim",
        )
        
        table.add_column("File", style="cyan")
        table.add_column("Size", justify="right", style="green")
        table.add_column("Status", justify="center")
        
        status_styles = {
            "pending": "[dim]⏳ Pending[/dim]",
            "downloading": "[yellow]⬇️ Downloading[/yellow]",
            "completed": "[green]✅ Completed[/green]",
            "failed": "[red]❌ Failed[/red]",
            "skipped": "[blue]⏭️ Skipped[/blue]",
        }
        
        total_size = 0
        completed_count = 0
        failed_count = 0
        
        for dl in self._downloads:
            status_text = status_styles.get(dl["status"], dl["status"])
            if dl["error"]:
                status_text += f"\n[dim red]{dl['error'][:40]}...[/dim red]" if len(dl["error"]) > 40 else f"\n[dim red]{dl['error']}[/dim red]"
            
            table.add_row(
                dl["name"],
                format_size(dl["size"]),
                status_text,
            )
            
            total_size += dl["size"]
            if dl["status"] == "completed":
                completed_count += 1
            elif dl["status"] == "failed":
                failed_count += 1
        
        self.console.print(table)
        self.console.print()
        
        # Summary line
        summary = f"Total: {len(self._downloads)} files ({format_size(total_size)})"
        if completed_count:
            summary += f" • [green]{completed_count} completed[/green]"
        if failed_count:
            summary += f" • [red]{failed_count} failed[/red]"
        
        self.console.print(summary)
