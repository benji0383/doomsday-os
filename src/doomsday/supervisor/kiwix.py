"""
Kiwix server management for Doomsday.

Manages the kiwix-serve process and library management with kiwix-manage.
"""

import asyncio
import logging
import tempfile
from pathlib import Path

import httpx

from doomsday.supervisor.process import ProcessManager

logger = logging.getLogger(__name__)

# Default Kiwix settings
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8080


class KiwixServerManager:
    """
    Manages the Kiwix knowledge server.
    
    Handles:
    - Building library.xml with kiwix-manage
    - Starting kiwix-serve
    - Health checking via HTTP
    """
    
    def __init__(
        self,
        serve_binary: Path,
        manage_binary: Path,
        zim_dir: Path,
        process_manager: ProcessManager,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
    ) -> None:
        """
        Initialize the Kiwix server manager.
        
        Args:
            serve_binary: Path to kiwix-serve binary
            manage_binary: Path to kiwix-manage binary
            zim_dir: Directory containing ZIM files
            process_manager: ProcessManager instance
            host: Host to bind to
            port: Port to listen on
        """
        self.serve_binary = serve_binary
        self.manage_binary = manage_binary
        self.zim_dir = zim_dir
        self.process_manager = process_manager
        self.host = host
        self.port = port
        self._library_path: Path | None = None
        self._client: httpx.AsyncClient | None = None
    
    @property
    def base_url(self) -> str:
        """Return the base URL for the Kiwix server."""
        return f"http://{self.host}:{self.port}"
    
    async def start(self) -> None:
        """
        Start the Kiwix server.
        
        First builds the library index, then starts kiwix-serve.
        """
        if not self.serve_binary.exists():
            raise FileNotFoundError(f"kiwix-serve not found: {self.serve_binary}")
        
        if not self.manage_binary.exists():
            raise FileNotFoundError(f"kiwix-manage not found: {self.manage_binary}")
        
        # Find ZIM files
        zim_files = await self.list_zim_files()
        if not zim_files:
            raise FileNotFoundError(f"No ZIM files found in {self.zim_dir}")
        
        logger.info(f"Found {len(zim_files)} ZIM files")
        
        # Build library
        await self._build_library(zim_files)
        
        # Start server
        cmd = [
            str(self.serve_binary),
            "--port", str(self.port),
            "--address", self.host,
            "--library", str(self._library_path),
            # Enable verbose mode for debugging
            # "--verbose",
        ]
        
        await self.process_manager.start(
            name="kiwix",
            cmd=cmd,
            health_check=self._health_check,
        )
    
    async def stop(self) -> None:
        """Stop the Kiwix server."""
        await self.process_manager.stop("kiwix")
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def wait_ready(self, timeout: float = 30.0) -> bool:
        """
        Wait for the Kiwix server to become ready.
        
        Args:
            timeout: Maximum seconds to wait
        
        Returns:
            True if ready, False if timeout
        """
        return await self.process_manager.wait_healthy("kiwix", timeout=timeout)
    
    async def is_running(self) -> bool:
        """Check if the Kiwix server is running."""
        return self.process_manager.is_running("kiwix")
    
    async def _health_check(self) -> bool:
        """Check if Kiwix is healthy by hitting the root endpoint."""
        try:
            client = await self._get_client()
            response = await client.get(self.base_url, timeout=2.0)
            # kiwix-serve returns 200 on the root page
            return response.status_code == 200
        except Exception:
            return False
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient()
        return self._client
    
    async def list_zim_files(self) -> list[Path]:
        """
        List ZIM files in the zim directory.
        
        Returns:
            List of paths to ZIM files
        """
        if not self.zim_dir.exists():
            return []
        return list(self.zim_dir.glob("*.zim"))
    
    async def _build_library(self, zim_files: list[Path]) -> None:
        """
        Build the library.xml file using kiwix-manage.
        
        Args:
            zim_files: List of ZIM files to include
        """
        # Store library.xml in the zim directory
        self._library_path = self.zim_dir / "library.xml"
        
        # Remove existing library to rebuild fresh
        if self._library_path.exists():
            self._library_path.unlink()
        
        logger.info(f"Building library at {self._library_path}")
        
        for zim_file in zim_files:
            logger.debug(f"Adding {zim_file.name} to library")
            
            process = await asyncio.create_subprocess_exec(
                str(self.manage_binary),
                str(self._library_path),
                "add",
                str(zim_file),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                error_msg = stderr.decode() if stderr else stdout.decode() if stdout else "Unknown error"
                logger.error(f"Failed to add {zim_file.name}: {error_msg}")
                # Continue with other files
            else:
                logger.debug(f"Added {zim_file.name} to library")
        
        if not self._library_path.exists():
            raise RuntimeError("Failed to create library.xml")
        
        logger.info("Library built successfully")
    
    async def search(
        self,
        query: str,
        limit: int = 10,
        book_name: str | None = None,
    ) -> list[dict]:
        """
        Search the Kiwix library.
        
        Args:
            query: Search query
            limit: Maximum number of results
            book_name: Optional book name to search within
        
        Returns:
            List of search results
        """
        client = await self._get_client()
        
        params = {
            "pattern": query,
            "limit": limit,
        }
        
        if book_name:
            # Search within a specific book
            url = f"{self.base_url}/{book_name}/search"
        else:
            # Search all books
            url = f"{self.base_url}/search"
        
        response = await client.get(url, params=params)
        response.raise_for_status()
        
        # Parse the response - format depends on kiwix-serve version
        # This is a simplified version; the runtime kiwix_client has more
        # comprehensive parsing
        return response.json() if response.headers.get("content-type", "").startswith("application/json") else []
    
    async def get_article(self, book_name: str, article_path: str) -> str:
        """
        Get the content of an article.
        
        Args:
            book_name: Name of the book (ZIM file stem)
            article_path: Path to the article within the book
        
        Returns:
            Article HTML content
        """
        client = await self._get_client()
        
        url = f"{self.base_url}/{book_name}/{article_path}"
        response = await client.get(url)
        response.raise_for_status()
        
        return response.text
    
    async def list_books(self) -> list[dict]:
        """
        List available books in the library.
        
        Returns:
            List of book information
        """
        # This would typically parse the library.xml
        # For now, just return based on ZIM files
        zim_files = await self.list_zim_files()
        return [
            {
                "name": zim.stem,
                "path": str(zim),
                "size_bytes": zim.stat().st_size,
            }
            for zim in zim_files
        ]
