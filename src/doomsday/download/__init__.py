"""Download manager for ZIM files and LLM models."""

from doomsday.download.client import (
    DownloadClient,
    DownloadResult,
    DownloadState,
    DownloadTask,
    ParallelDownloadResults,
)
from doomsday.download.progress import (
    DownloadProgress,
    DownloadSummary,
)
from doomsday.download.ollama import (
    OllamaDownloader,
    OllamaDownloadResult,
    OllamaModelInfo,
    check_ollama_installed,
    download_ollama_binary,
    start_ollama_daemon,
)
from doomsday.download.components import (
    ComponentDownloader,
    ComponentDownloadResult,
    download_components,
    get_current_platform,
)

__all__ = [
    "DownloadClient",
    "DownloadResult",
    "DownloadState",
    "DownloadTask",
    "ParallelDownloadResults",
    "DownloadProgress",
    "DownloadSummary",
    # Ollama
    "OllamaDownloader",
    "OllamaDownloadResult",
    "OllamaModelInfo",
    "check_ollama_installed",
    "download_ollama_binary",
    "start_ollama_daemon",
    # Components
    "ComponentDownloader",
    "ComponentDownloadResult",
    "download_components",
    "get_current_platform",
]
