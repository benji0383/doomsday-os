"""
Kiwix Article Outline Tool - Get article structure and introduction.

This tool fetches an article and parses it into sections, returning
the introduction text and a list of sections with their indices.
"""

import httpx
from bs4 import BeautifulSoup

from doomsday.tools.base import ToolContext, ToolResult


def _parse_article_sections(html: str) -> dict:
    """
    Parse an article into introduction and sections.
    
    Returns:
        {
            "title": str,
            "introduction": str,
            "sections": [
                {"index": 1, "title": "Section Name", "level": 2, "char_count": 1234},
                ...
            ],
            "_full_sections": list  # Internal: full section content for caching
        }
    """
    soup = BeautifulSoup(html, "html.parser")
    
    # Remove scripts, styles, nav elements
    for tag in soup.find_all(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    
    # Get article title from h1
    title = ""
    title_tag = soup.find("h1")
    if title_tag:
        title = title_tag.get_text(strip=True)
    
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
        # Get all paragraph elements before first h2
        for element in first_h2.find_all_previous():
            if element == content or element.parent == soup:
                break
            if element.name == "p":
                text = element.get_text(strip=True)
                if text and text not in intro_parts:
                    intro_parts.insert(0, text)
    else:
        # No h2 found, get all paragraphs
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
        section_index = i + 1  # 0 is intro
        level = int(header.name[1])
        section_title = header.get_text(strip=True)
        # Clean up Wikipedia edit links
        section_title = section_title.replace("[edit]", "").strip()
        
        # Get content between this header and next header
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
    
    # Truncate introduction for display (keep ~1500 chars)
    introduction = intro_text[:1500]
    if len(intro_text) > 1500:
        introduction += "..."
    
    # Build section index (without full content)
    section_index_list = [
        {
            "index": s["index"],
            "title": s["title"],
            "level": s["level"],
            "char_count": s["char_count"],
        }
        for s in sections
    ]
    
    return {
        "title": title,
        "introduction": introduction,
        "sections": section_index_list,
        "total_sections": len(sections),
        "_full_sections": sections,
    }


async def execute(ctx: ToolContext, book: str, path: str) -> ToolResult:
    """
    Get the outline of an article.
    
    Args:
        ctx: Tool context with Kiwix base URL
        book: Book/ZIM identifier
        path: Article path
        
    Returns:
        ToolResult with article outline
    """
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
            
            parsed = _parse_article_sections(response.text)
            
            # Store full sections in context for section reading
            # This avoids re-fetching the article
            cache_key = f"{book}:{path}"
            if not hasattr(ctx, '_article_cache'):
                ctx._article_cache = {}
            ctx._article_cache[cache_key] = parsed
            
            # Build result (without internal _full_sections)
            result = {
                "title": parsed["title"],
                "book": book,
                "path": path,
                "introduction": parsed["introduction"],
                "sections": parsed["sections"],
                "total_sections": parsed["total_sections"],
            }
            
            # Format summary for LLM
            summary_lines = [
                f"Article: {parsed['title']}",
                f"\nIntroduction:\n{parsed['introduction']}",
                f"\nSections ({parsed['total_sections']} total):",
            ]
            for s in parsed["sections"]:
                indent = "  " * (s["level"] - 1) if s["level"] > 0 else ""
                summary_lines.append(
                    f"  {indent}[{s['index']}] {s['title']} ({s['char_count']} chars)"
                )
            summary_lines.append(
                "\nUse kiwix_read_article_section(book, path, section_index) to read a specific section."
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
            error=f"Error getting article outline: {str(e)}",
        )
