"""
Kiwix API Test Script
Tests kiwix-serve API for optional tool calling integration.

This validates VS-013 from the vertical slice tasks.
"""

import asyncio
import time
from typing import Optional
from urllib.parse import quote

import httpx
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()

# Default kiwix-serve URL (when running locally)
KIWIX_URL = "http://localhost:8080"


class KiwixClient:
    """
    Client for kiwix-serve API.
    
    Provides search and article retrieval for potential LLM tool calling.
    """
    
    def __init__(self, base_url: str = KIWIX_URL):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(timeout=30.0)
        
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
        
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
        
    async def health_check(self) -> bool:
        """Check if kiwix-serve is running."""
        try:
            response = await self.client.get(f"{self.base_url}/")
            return response.status_code == 200
        except Exception:
            return False
    
    async def list_books(self) -> list[dict]:
        """
        List available ZIM books.
        
        Returns:
            List of book metadata dicts
        """
        try:
            response = await self.client.get(
                f"{self.base_url}/catalog/search",
                params={"count": 100}
            )
            response.raise_for_status()
            
            # Parse OPDS catalog
            # Note: This is a simplified parser, real implementation would use XML
            books = []
            # kiwix-serve also provides a JSON endpoint in newer versions
            return books
            
        except Exception as e:
            console.print(f"[red]Error listing books: {e}[/red]")
            return []
    
    async def search(
        self,
        query: str,
        book: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict]:
        """
        Full-text search across ZIM content.
        
        Args:
            query: Search query
            book: Optional book ID to search within
            limit: Maximum results
            
        Returns:
            List of search results with title, snippet, URL
        """
        try:
            params = {
                "pattern": query,
                "count": limit,
            }
            if book:
                params["books.name"] = book
                
            response = await self.client.get(
                f"{self.base_url}/search",
                params=params,
            )
            response.raise_for_status()
            
            # Parse search results (HTML page)
            # In production, we'd parse the HTML or use the suggest API
            results = []
            
            # Try the suggest API (JSON)
            suggest_response = await self.client.get(
                f"{self.base_url}/suggest",
                params={"content": book or "", "term": query, "count": limit},
            )
            
            if suggest_response.status_code == 200:
                try:
                    data = suggest_response.json()
                    for item in data:
                        results.append({
                            "title": item.get("label", item.get("value", "")),
                            "path": item.get("path", ""),
                            "snippet": item.get("description", ""),
                        })
                except Exception:
                    pass
                    
            return results
            
        except Exception as e:
            console.print(f"[red]Search error: {e}[/red]")
            return []
    
    async def get_article(
        self,
        book: str,
        path: str,
    ) -> Optional[str]:
        """
        Retrieve article content from ZIM.
        
        Args:
            book: Book ID/name
            path: Article path within the ZIM
            
        Returns:
            Article HTML content or None
        """
        try:
            url = f"{self.base_url}/{book}/{path}"
            response = await self.client.get(url)
            response.raise_for_status()
            return response.text
            
        except Exception as e:
            console.print(f"[red]Error fetching article: {e}[/red]")
            return None
    
    async def get_random_article(self, book: str) -> Optional[dict]:
        """
        Get a random article from a ZIM.
        
        Args:
            book: Book ID/name
            
        Returns:
            Dict with title and path, or None
        """
        try:
            response = await self.client.get(
                f"{self.base_url}/{book}/random",
                follow_redirects=False,
            )
            
            if response.status_code == 302:
                location = response.headers.get("location", "")
                return {
                    "path": location,
                    "title": location.split("/")[-1],
                }
            return None
            
        except Exception as e:
            console.print(f"[red]Error getting random article: {e}[/red]")
            return None


# Tool definitions for LLM function calling
KIWIX_TOOLS = [
    {
        "name": "kiwix_search",
        "description": "Search the offline knowledge base for articles matching a query. Use this to find relevant articles before answering questions.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results (default: 5)",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "kiwix_read_article",
        "description": "Read the full content of a specific article from the knowledge base. Use this after searching to get detailed information.",
        "parameters": {
            "type": "object",
            "properties": {
                "book": {
                    "type": "string",
                    "description": "The book/ZIM identifier",
                },
                "path": {
                    "type": "string",
                    "description": "The article path",
                },
            },
            "required": ["book", "path"],
        },
    },
    {
        "name": "kiwix_suggest",
        "description": "Get article title suggestions as you type. Use for autocomplete or finding exact article names.",
        "parameters": {
            "type": "object",
            "properties": {
                "term": {
                    "type": "string",
                    "description": "The partial search term",
                },
            },
            "required": ["term"],
        },
    },
]


async def test_kiwix_api():
    """Interactive test of Kiwix API."""
    console.print(Panel.fit(
        "[bold]Kiwix API Test[/bold]\n\n"
        "This tests the kiwix-serve API for tool calling integration.\n"
        f"Connecting to: {KIWIX_URL}",
        title="📚 Kiwix",
        border_style="cyan",
    ))
    
    async with KiwixClient() as client:
        # Health check
        console.print("\n[dim]Checking kiwix-serve...[/dim]")
        
        if not await client.health_check():
            console.print("[red]✗ kiwix-serve not available[/red]")
            console.print("\n[yellow]To start kiwix-serve:[/yellow]")
            console.print("  kiwix-serve --port 8080 /path/to/your.zim")
            console.print("\n[dim]Or with multiple ZIMs:[/dim]")
            console.print("  kiwix-serve --port 8080 --library /path/to/library.xml")
            return
        
        console.print("[green]✓ kiwix-serve is running[/green]")
        
        # Interactive search
        console.print("\n[bold]Interactive Search Test[/bold]")
        console.print("Enter search queries, or 'quit' to exit.\n")
        
        while True:
            try:
                query = console.input("[cyan]Search>[/cyan] ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            
            if not query or query.lower() == "quit":
                break
            
            start = time.time()
            results = await client.search(query, limit=10)
            elapsed = time.time() - start
            
            if results:
                table = Table(title=f"Results for '{query}' ({elapsed:.2f}s)")
                table.add_column("#", width=3)
                table.add_column("Title", width=40)
                table.add_column("Path", width=30)
                
                for i, r in enumerate(results, 1):
                    table.add_row(str(i), r["title"][:40], r["path"][:30])
                
                console.print(table)
            else:
                console.print(f"[dim]No results found ({elapsed:.2f}s)[/dim]")


def print_tool_definitions():
    """Print tool definitions for LLM integration."""
    console.print("\n[bold]Kiwix Tool Definitions (for LLM function calling)[/bold]\n")
    
    import json
    for tool in KIWIX_TOOLS:
        console.print(Panel(
            json.dumps(tool, indent=2),
            title=f"[cyan]{tool['name']}[/cyan]",
            border_style="blue",
        ))


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Kiwix API Test")
    parser.add_argument("--url", default=KIWIX_URL, help="Kiwix server URL")
    parser.add_argument("--tools", action="store_true", help="Print tool definitions")
    
    args = parser.parse_args()
    
    global KIWIX_URL
    KIWIX_URL = args.url
    
    if args.tools:
        print_tool_definitions()
        return
    
    asyncio.run(test_kiwix_api())


if __name__ == "__main__":
    main()
