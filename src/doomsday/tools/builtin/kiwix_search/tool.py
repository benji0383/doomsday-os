"""
Kiwix Search Tool - Search for articles in the knowledge base.

This tool performs full-text search across ZIM files served by kiwix-serve.
"""

import httpx
from bs4 import BeautifulSoup

from doomsday.tools.base import ToolContext, ToolResult


async def execute(ctx: ToolContext, query: str, limit: int = 5) -> ToolResult:
    """
    Search for articles in the knowledge base.
    
    Args:
        ctx: Tool context with Kiwix base URL
        query: Search query
        limit: Maximum number of results
        
    Returns:
        ToolResult with list of matching articles
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{ctx.kiwix_base_url}/search",
                params={"pattern": query, "count": limit},
            )
            
            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    data=None,
                    summary="",
                    error=f"Search failed with status {response.status_code}",
                )
            
            # Parse HTML results
            soup = BeautifulSoup(response.text, "html.parser")
            results = []
            
            results_div = soup.find("div", class_="results")
            if results_div:
                for li in results_div.find_all("li"):
                    link = li.find("a")
                    cite = li.find("cite")
                    
                    if link:
                        href = link.get("href", "")
                        title = link.get_text(strip=True)
                        snippet = cite.get_text(strip=True) if cite else ""
                        
                        # Extract book and path from href
                        # Format: /content/book_id/Article_Path
                        path = ""
                        book = ""
                        if "/content/" in href:
                            parts = href.split("/content/", 1)[-1].split("/", 1)
                            book = parts[0] if parts else ""
                            path = parts[1] if len(parts) > 1 else ""
                        
                        # Truncate snippet if too long
                        if len(snippet) > 300:
                            snippet = snippet[:300] + "..."
                        
                        results.append({
                            "title": title,
                            "book": book,
                            "path": path,
                            "snippet": snippet,
                        })
            
            # Format summary for LLM
            if not results:
                summary = f"No articles found for '{query}'."
            else:
                summary_lines = [f"Found {len(results)} article(s) for '{query}':"]
                for i, r in enumerate(results, 1):
                    summary_lines.append(f"{i}. {r['title']} (book: {r['book']}, path: {r['path']})")
                    if r['snippet']:
                        summary_lines.append(f"   Snippet: {r['snippet'][:150]}...")
                summary = "\n".join(summary_lines)
                summary += "\n\nUse kiwix_get_article_outline to see the structure of an article."
            
            return ToolResult(
                success=True,
                data=results,
                summary=summary,
            )
            
    except httpx.ConnectError:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error="Cannot connect to Kiwix server. Is kiwix-serve running?",
        )
    except Exception as e:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error=f"Search error: {str(e)}",
        )
