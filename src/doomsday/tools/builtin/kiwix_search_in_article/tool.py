"""
Kiwix Search In Article Tool - Find text within a specific article.

This tool searches for a term within a specific article and returns
all matches with surrounding context, like Ctrl+F in a browser.
"""

import re

import httpx
from bs4 import BeautifulSoup

from doomsday.tools.base import ToolContext, ToolResult


def _extract_text_content(html: str) -> str:
    """Extract clean text content from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    
    # Remove scripts, styles, nav elements
    for tag in soup.find_all(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    
    # Find main content
    content = (
        soup.find("div", class_="mw-parser-output") 
        or soup.find("article") 
        or soup.find("body")
        or soup
    )
    
    return content.get_text(separator=" ", strip=True)


async def execute(
    ctx: ToolContext,
    book: str,
    path: str,
    search_term: str,
    context_chars: int = 200,
) -> ToolResult:
    """
    Search for text within an article.
    
    Args:
        ctx: Tool context with Kiwix base URL
        book: Book/ZIM identifier
        path: Article path
        search_term: Text to search for
        context_chars: Characters of context around matches
        
    Returns:
        ToolResult with list of matches
    """
    if not search_term:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error="Search term cannot be empty",
        )
    
    # Clamp context_chars to reasonable bounds
    context_chars = max(50, min(500, context_chars))
    
    try:
        # Build URL for article
        if path.startswith("/"):
            url = f"{ctx.kiwix_base_url}{path}"
        elif book:
            url = f"{ctx.kiwix_base_url}/content/{book}/{path}"
        else:
            return ToolResult(
                success=False,
                data=None,
                summary="",
                error="Book identifier is required",
            )
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            
            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    data=None,
                    summary="",
                    error=f"Article not found (status {response.status_code})",
                )
            
            text = _extract_text_content(response.text)
            
            # Case-insensitive search
            pattern = re.compile(re.escape(search_term), re.IGNORECASE)
            matches = []
            
            for match in pattern.finditer(text):
                start = max(0, match.start() - context_chars)
                end = min(len(text), match.end() + context_chars)
                
                context = text[start:end]
                
                # Clean up context (don't start/end mid-word)
                if start > 0:
                    first_space = context.find(" ")
                    if first_space > 0 and first_space < 50:
                        context = "..." + context[first_space + 1:]
                    else:
                        context = "..." + context
                
                if end < len(text):
                    last_space = context.rfind(" ")
                    if last_space > 0 and len(context) - last_space < 50:
                        context = context[:last_space] + "..."
                    else:
                        context = context + "..."
                
                matches.append({
                    "position": match.start(),
                    "matched_text": match.group(),
                    "context": context,
                })
            
            result = {
                "book": book,
                "path": path,
                "search_term": search_term,
                "total_matches": len(matches),
                "matches": matches[:10],  # Limit to first 10 matches
            }
            
            # Format summary for LLM
            if not matches:
                summary = f"No matches found for '{search_term}' in this article."
            else:
                summary_lines = [
                    f"Found {len(matches)} match(es) for '{search_term}':"
                ]
                for i, m in enumerate(matches[:10], 1):
                    summary_lines.append(f"\n[Match {i}]")
                    summary_lines.append(m["context"])
                
                if len(matches) > 10:
                    summary_lines.append(f"\n... and {len(matches) - 10} more matches")
                
                summary = "\n".join(summary_lines)
            
            return ToolResult(
                success=True,
                data=result,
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
            error=f"Error searching in article: {str(e)}",
        )
