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

__all__ = [
    "DownloadClient",
    "DownloadResult",
    "DownloadState",
    "DownloadTask",
    "ParallelDownloadResults",
    "DownloadProgress",
    "DownloadSummary",
]
