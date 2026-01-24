"""
Kiwix Read Article Section Tool - Read a specific section of an article.

This tool reads a single section from an article by its index, allowing
the LLM to read specific parts of long articles without fetching everything.
"""

import httpx
from bs4 import BeautifulSoup

from doomsday.tools.base import ToolContext, ToolResult


def _parse_article_sections(html: str) -> list[dict]:
    """
    Parse an article into sections with full content.
    
    Returns:
        List of sections with index, title, level, content, char_count
    """
    soup = BeautifulSoup(html, "html.parser")
    
    # Remove scripts, styles, nav elements
    for tag in soup.find_all(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    
    # Find the main content area
    content = (
        soup.find("div", class_="mw-parser-output") 
        or soup.find("article") 
        or soup.find("body")
        or soup
    )
    
    sections = []
    
    # Get introduction (content before first h2)
    first_h2 = content.find("h2")
    intro_parts = []
    
    if first_h2:
        for element in first_h2.find_all_previous():
            if element == content or element.parent == soup:
                break
            if element.name == "p":
                text = element.get_text(strip=True)
                if text and text not in intro_parts:
                    intro_parts.insert(0, text)
    else:
        for p in content.find_all("p"):
            text = p.get_text(strip=True)
            if text:
                intro_parts.append(text)
    
    intro_text = "\n".join(intro_parts)
    sections.append({
        "index": 0,
        "title": "Introduction",
        "level": 0,
        "content": intro_parts,
        "char_count": len(intro_text),
    })
    
    # Find all headers and build section list
    headers = content.find_all(["h2", "h3", "h4", "h5", "h6"])
    
    for i, header in enumerate(headers):
        section_index = i + 1
        level = int(header.name[1])
        section_title = header.get_text(strip=True).replace("[edit]", "").strip()
        
        section_content = []
        for element in header.find_all_next():
            if element.name in ["h2", "h3", "h4", "h5", "h6"]:
                break
            if element.name in ["p", "li", "dd", "dt"]:
                text = element.get_text(strip=True)
                if text and text not in section_content:
                    section_content.append(text)
        
        content_text = "\n".join(section_content)
        sections.append({
            "index": section_index,
            "title": section_title,
            "level": level,
            "content": section_content,
            "char_count": len(content_text),
        })
    
    return sections


async def execute(
    ctx: ToolContext, 
    book: str, 
    path: str, 
    section_index: int
) -> ToolResult:
    """
    Read a specific section of an article.
    
    Args:
        ctx: Tool context with Kiwix base URL
        book: Book/ZIM identifier
        path: Article path
        section_index: 0 for intro, 1+ for other sections
        
    Returns:
        ToolResult with section content
    """
    try:
        # Check cache first (if article was previously fetched)
        cache_key = f"{book}:{path}"
        sections = None
        
        if hasattr(ctx, '_article_cache') and cache_key in ctx._article_cache:
            cached = ctx._article_cache[cache_key]
            if "_full_sections" in cached:
                sections = cached["_full_sections"]
        
        # Fetch article if not cached
        if sections is None:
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
                
                sections = _parse_article_sections(response.text)
                
                # Cache for future use
                if not hasattr(ctx, '_article_cache'):
                    ctx._article_cache = {}
                ctx._article_cache[cache_key] = {"_full_sections": sections}
        
        # Find the requested section
        target_section = None
        next_section = None
        
        for i, s in enumerate(sections):
            if s["index"] == section_index:
                target_section = s
                if i + 1 < len(sections):
                    next_section = {
                        "index": sections[i + 1]["index"],
                        "title": sections[i + 1]["title"],
                    }
                break
        
        if not target_section:
            available = [{"index": s["index"], "title": s["title"]} for s in sections]
            return ToolResult(
                success=False,
                data={"available_sections": available},
                summary=f"Section {section_index} not found. Available sections: 0-{len(sections)-1}",
                error=f"Section {section_index} not found",
            )
        
        content = "\n".join(target_section["content"])
        
        result = {
            "book": book,
            "path": path,
            "section_title": target_section["title"],
            "section_index": target_section["index"],
            "content": content,
            "char_count": len(content),
            "next_section": next_section,
        }
        
        # Format summary for LLM
        summary_lines = [
            f"Section [{section_index}]: {target_section['title']}",
            f"\nContent ({len(content)} chars):",
            content,
        ]
        if next_section:
            summary_lines.append(
                f"\nNext section: [{next_section['index']}] {next_section['title']}"
            )
        
        return ToolResult(
            success=True,
            data=result,
            summary="\n".join(summary_lines),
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
            error=f"Error reading section: {str(e)}",
        )
