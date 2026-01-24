"""
Kiwix List Books Tool - List available knowledge bases.

This tool queries the Kiwix OPDS catalog to list all available
ZIM files and their metadata.
"""

import xml.etree.ElementTree as ET

import httpx

from doomsday.tools.base import ToolContext, ToolResult


async def execute(ctx: ToolContext) -> ToolResult:
    """
    List all available books on the Kiwix server.
    
    Args:
        ctx: Tool context with Kiwix base URL
        
    Returns:
        ToolResult with list of available books
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{ctx.kiwix_base_url}/catalog/v2/entries"
            )
            
            if response.status_code != 200:
                return ToolResult(
                    success=False,
                    data=None,
                    summary="",
                    error=f"Failed to get catalog (status {response.status_code})",
                )
            
            # Parse OPDS/Atom XML feed
            root = ET.fromstring(response.text)
            
            # Define namespaces used in the feed
            ns = {
                'atom': 'http://www.w3.org/2005/Atom',
                'dc': 'http://purl.org/dc/terms/',
            }
            
            books = []
            for entry in root.findall('atom:entry', ns):
                name_el = entry.find('name')
                flavour_el = entry.find('flavour')
                title_el = entry.find('atom:title', ns)
                summary_el = entry.find('atom:summary', ns)
                article_count_el = entry.find('articleCount')
                
                name = name_el.text if name_el is not None else ""
                flavour = flavour_el.text if flavour_el is not None else ""
                
                # Find the content link to get exact book ID
                book_id = ""
                for link in entry.findall('atom:link', ns):
                    href = link.get('href', '')
                    if '/content/' in href:
                        book_id = href.split('/content/')[-1]
                        break
                
                if not book_id and name:
                    book_id = f"{name}_{flavour}" if flavour else name
                
                books.append({
                    "id": book_id,
                    "name": name,
                    "title": title_el.text if title_el is not None else "",
                    "description": summary_el.text if summary_el is not None else "",
                    "article_count": int(article_count_el.text) if article_count_el is not None else 0,
                })
            
            # Format summary for LLM
            if not books:
                summary = "No books available on the Kiwix server."
            else:
                summary_lines = [f"Found {len(books)} book(s) available:"]
                for b in books:
                    summary_lines.append(
                        f"  - {b['title']} (id: {b['id']}, {b['article_count']:,} articles)"
                    )
                    if b['description']:
                        desc = b['description'][:100]
                        if len(b['description']) > 100:
                            desc += "..."
                        summary_lines.append(f"    {desc}")
                summary = "\n".join(summary_lines)
            
            return ToolResult(
                success=True,
                data=books,
                summary=summary,
            )
            
    except httpx.ConnectError:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error="Cannot connect to Kiwix server. Is kiwix-serve running?",
        )
    except ET.ParseError as e:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error=f"Failed to parse catalog XML: {str(e)}",
        )
    except Exception as e:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error=f"Error listing books: {str(e)}",
        )
