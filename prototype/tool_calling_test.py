"""
Tool Calling Test Script
Tests structured output for LLM tool calling with Kiwix integration.

This validates VS-014 from the vertical slice tasks.

Supports multiple approaches:
1. Instructor library (preferred for structured output)
2. Ollama native tool calling
3. Regex fallback parsing
"""

import asyncio
import json
import re
import time
from typing import Optional, Union
from dataclasses import dataclass, field
from enum import Enum

import ollama
import httpx
from pydantic import BaseModel, Field
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.syntax import Syntax

console = Console()

# Configuration
DEFAULT_MODEL = "qwen3:1.7b"  # Models with good tool calling: mistral, llama3.2
KIWIX_URL = "http://localhost:8080"


# ============================================================================
# Pydantic Models for Structured Output
# ============================================================================

class ToolName(str, Enum):
    """Available Kiwix tools."""
    SEARCH = "kiwix_search"
    READ_ARTICLE = "kiwix_read_article"
    GET_ARTICLE_OUTLINE = "kiwix_get_article_outline"
    READ_ARTICLE_SECTION = "kiwix_read_article_section"
    SEARCH_IN_ARTICLE = "kiwix_search_in_article"
    SUGGEST = "kiwix_suggest"
    NO_TOOL = "no_tool_needed"


class KiwixSearchParams(BaseModel):
    """Parameters for kiwix_search tool."""
    query: str = Field(description="The search query to find articles")
    limit: int = Field(default=5, ge=1, le=20, description="Maximum number of results")


class KiwixReadArticleParams(BaseModel):
    """Parameters for kiwix_read_article tool."""
    book: str = Field(description="The book/ZIM identifier")
    path: str = Field(description="The article path within the ZIM")


class KiwixGetArticleOutlineParams(BaseModel):
    """Parameters for kiwix_get_article_outline tool."""
    book: str = Field(description="The book/ZIM identifier")
    path: str = Field(description="The article path within the ZIM")


class KiwixReadArticleSectionParams(BaseModel):
    """Parameters for kiwix_read_article_section tool."""
    book: str = Field(description="The book/ZIM identifier")
    path: str = Field(description="The article path within the ZIM")
    section_index: int = Field(description="The section index to read (0 for intro, 1+ for sections)")


class KiwixSearchInArticleParams(BaseModel):
    """Parameters for kiwix_search_in_article tool."""
    book: str = Field(description="The book/ZIM identifier")
    path: str = Field(description="The article path within the ZIM")
    search_term: str = Field(description="The text to search for within the article (like Ctrl+F)")
    context_chars: int = Field(default=200, ge=50, le=500, description="Characters of context around each match")


class KiwixSuggestParams(BaseModel):
    """Parameters for kiwix_suggest tool."""
    term: str = Field(description="The partial search term for autocomplete")


class ToolCall(BaseModel):
    """Represents an LLM's decision to call a tool."""
    tool: ToolName = Field(description="Which tool to call")
    reasoning: str = Field(description="Why this tool was chosen")
    params: Optional[dict] = Field(default=None, description="Parameters for the tool")


class ToolCallResponse(BaseModel):
    """Response after executing a tool call."""
    tool: str
    success: bool
    result: Optional[Union[list, dict, str]] = None
    error: Optional[str] = None


# ============================================================================
# Kiwix Client (from kiwix_test.py with sync methods)
# ============================================================================

class KiwixClient:
    """Synchronous Kiwix client for tool calling."""
    
    def __init__(self, base_url: str = KIWIX_URL):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(timeout=30.0)
        self._books_cache: list[dict] | None = None
        
    def close(self):
        self.client.close()
        
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.close()
        
    def health_check(self) -> bool:
        """Check if kiwix-serve is running."""
        try:
            response = self.client.get(f"{self.base_url}/")
            return response.status_code == 200
        except Exception:
            return False
    
    def list_books(self) -> list[dict]:
        """
        List available ZIM books from the Kiwix server.
        
        Returns:
            List of dicts with 'name', 'title', 'description', 'articleCount'
        """
        if self._books_cache is not None:
            return self._books_cache
            
        try:
            response = self.client.get(f"{self.base_url}/catalog/v2/entries")
            if response.status_code != 200:
                return []
            
            # Parse OPDS/Atom XML feed
            import xml.etree.ElementTree as ET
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
                
                # Build the full book identifier (name_flavour_date format)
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
                    # Fallback: construct from name and flavour
                    book_id = f"{name}_{flavour}" if flavour else name
                
                books.append({
                    "id": book_id,
                    "name": name,
                    "title": title_el.text if title_el is not None else "",
                    "description": summary_el.text if summary_el is not None else "",
                    "articleCount": int(article_count_el.text) if article_count_el is not None else 0,
                })
            
            self._books_cache = books
            return books
            
        except Exception as e:
            console.print(f"[red]Error listing books: {e}[/red]")
            return []
    
    def _get_default_book(self) -> str:
        """Get the first available book ID, or empty string."""
        books = self.list_books()
        return books[0]["id"] if books else ""
    
    def search(self, query: str, book: str | None = None, limit: int = 5) -> list[dict]:
        """
        Full-text search across ZIM content.
        
        Args:
            query: Search query
            book: Book ID to search in (uses first available if not specified)
            limit: Maximum results
            
        Returns:
            List of search results with title, path, snippet
        """
        try:
            # Use full-text search endpoint which returns HTML
            response = self.client.get(
                f"{self.base_url}/search",
                params={"pattern": query, "count": limit},
            )
            
            if response.status_code != 200:
                return []
            
            # Parse HTML to extract results
            from bs4 import BeautifulSoup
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
                        
                        # Extract book and path from href like /content/book_id/Article_Path
                        path = ""
                        book_from_url = ""
                        if "/content/" in href:
                            parts = href.split("/content/", 1)[-1].split("/", 1)
                            book_from_url = parts[0] if parts else ""
                            path = parts[1] if len(parts) > 1 else ""
                        
                        results.append({
                            "title": title,
                            "book": book_from_url,
                            "path": path,
                            "snippet": snippet[:300] + "..." if len(snippet) > 300 else snippet,
                        })
            
            return results
            
        except Exception as e:
            console.print(f"[red]Search error: {e}[/red]")
            return []
    
    def _fetch_article_html(self, book: str, path: str) -> Optional[str]:
        """Fetch raw HTML for an article."""
        try:
            if path.startswith("/"):
                url = f"{self.base_url}{path}"
            elif book:
                url = f"{self.base_url}/content/{book}/{path}"
            else:
                default_book = self._get_default_book()
                if default_book:
                    url = f"{self.base_url}/content/{default_book}/{path}"
                else:
                    url = f"{self.base_url}/{path}"
            
            response = self.client.get(url)
            response.raise_for_status()
            return response.text
        except Exception as e:
            console.print(f"[red]Article fetch error: {e}[/red]")
            return None
    
    def _parse_article_sections(self, html: str) -> dict:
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
                "total_sections": int
            }
        """
        from bs4 import BeautifulSoup, NavigableString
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
        content = soup.find("div", class_="mw-parser-output") or soup.find("article") or soup.find("body")
        if not content:
            content = soup
        
        # Find all headers
        headers = content.find_all(["h2", "h3", "h4", "h5", "h6"])
        
        sections = []
        
        # Get introduction (content before first h2)
        first_h2 = content.find("h2")
        intro_parts = []
        if first_h2:
            # Get all text elements before first h2
            for element in first_h2.find_all_previous():
                if element == content or element.parent == soup:
                    break
                if element.name == "p":
                    text = element.get_text(strip=True)
                    if text and text not in intro_parts:
                        intro_parts.insert(0, text)  # Insert at beginning since we're going backwards
        
        intro_text = "\n".join(intro_parts)
        sections.append({
            "index": 0,
            "title": "Introduction",
            "level": 0,
            "content": intro_parts,
            "char_count": len(intro_text)
        })
        
        # Process each header and get content until next header of same or higher level
        for i, header in enumerate(headers):
            section_index = i + 1  # 0 is intro
            level = int(header.name[1])
            section_title = header.get_text(strip=True)
            # Clean up Wikipedia edit links
            section_title = section_title.replace("[edit]", "").strip()
            
            # Get content between this header and next header
            section_content = []
            
            # Use find_all_next to get all following elements
            for element in header.find_all_next():
                # Stop at next header of any level
                if element.name in ["h2", "h3", "h4", "h5", "h6"]:
                    break
                # Only get text from paragraph and list elements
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
                "char_count": len(content_text)
            })
        
        # Extract introduction text (first 1500 chars)
        introduction = intro_text[:1500]
        if len(intro_text) > 1500:
            introduction += "..."
        
        # Build section index (without full content)
        section_index_list = []
        for s in sections:
            section_index_list.append({
                "index": s["index"],
                "title": s["title"],
                "level": s["level"],
                "char_count": s["char_count"]
            })
        
        return {
            "title": title,
            "introduction": introduction,
            "sections": section_index_list,
            "total_sections": len(sections),
            "_full_sections": sections  # Keep for section reading
        }
    
    def get_article_outline(self, book: str, path: str) -> Optional[dict]:
        """
        Get article outline with introduction and section index.
        
        Returns:
            {
                "title": "Article Title",
                "introduction": "First ~1500 chars of article intro...",
                "sections": [
                    {"index": 0, "title": "Introduction", "level": 0, "char_count": 2340},
                    {"index": 1, "title": "Medical uses", "level": 2, "char_count": 5230},
                    {"index": 2, "title": "Dosage", "level": 3, "char_count": 1200},
                    ...
                ],
                "total_sections": 15,
                "hint": "Use kiwix_read_article_section to read specific sections"
            }
        """
        html = self._fetch_article_html(book, path)
        if not html:
            return None
        
        parsed = self._parse_article_sections(html)
        
        # Cache the full parsed article for section reading
        cache_key = f"{book}:{path}"
        if not hasattr(self, '_article_cache'):
            self._article_cache = {}
        self._article_cache[cache_key] = parsed
        
        return {
            "title": parsed["title"],
            "introduction": parsed["introduction"],
            "sections": parsed["sections"],
            "total_sections": parsed["total_sections"],
            "hint": "Use kiwix_read_article_section(book, path, section_index) to read a specific section's full content"
        }
    
    def read_article_section(self, book: str, path: str, section_index: int) -> Optional[dict]:
        """
        Read a specific section of an article by index.
        
        Args:
            book: Book identifier
            path: Article path
            section_index: 0 for intro, 1+ for other sections
            
        Returns:
            {
                "section_title": "Section Name",
                "section_index": 2,
                "content": "Full section content...",
                "char_count": 1234,
                "next_section": {"index": 3, "title": "Next Section"} or None
            }
        """
        cache_key = f"{book}:{path}"
        
        # Check cache first
        if hasattr(self, '_article_cache') and cache_key in self._article_cache:
            parsed = self._article_cache[cache_key]
        else:
            # Fetch and parse
            html = self._fetch_article_html(book, path)
            if not html:
                return None
            parsed = self._parse_article_sections(html)
            if not hasattr(self, '_article_cache'):
                self._article_cache = {}
            self._article_cache[cache_key] = parsed
        
        full_sections = parsed.get("_full_sections", [])
        
        # Find the requested section
        target_section = None
        next_section = None
        for i, s in enumerate(full_sections):
            if s["index"] == section_index:
                target_section = s
                if i + 1 < len(full_sections):
                    next_section = {
                        "index": full_sections[i + 1]["index"],
                        "title": full_sections[i + 1]["title"]
                    }
                break
        
        if not target_section:
            return {
                "error": f"Section {section_index} not found. Available sections: 0-{len(full_sections)-1}",
                "available_sections": [{"index": s["index"], "title": s["title"]} for s in full_sections]
            }
        
        content = "\n".join(target_section["content"])
        
        return {
            "section_title": target_section["title"],
            "section_index": target_section["index"],
            "content": content,
            "char_count": len(content),
            "next_section": next_section
        }
    
    def search_in_article(self, book: str, path: str, search_term: str, context_chars: int = 200) -> Optional[dict]:
        """
        Search for text within an article and return matches with surrounding context.
        Like Ctrl+F - helps the LLM find specific information within a large article.
        
        Args:
            book: Book identifier
            path: Article path
            search_term: Text to search for (case-insensitive)
            context_chars: Characters of context around each match
            
        Returns:
            {
                "article_title": "Article Name",
                "search_term": "dosage",
                "matches": [
                    {
                        "match_number": 1,
                        "context": "...text before MATCH text after...",
                        "section_hint": "Found near: Section Name" or null
                    },
                    ...
                ],
                "total_matches": 5,
                "hint": "Use kiwix_read_article_section to read the full section"
            }
        """
        import re
        
        # Fetch and parse article
        cache_key = f"{book}:{path}"
        
        if hasattr(self, '_article_cache') and cache_key in self._article_cache:
            parsed = self._article_cache[cache_key]
        else:
            html = self._fetch_article_html(book, path)
            if not html:
                return None
            parsed = self._parse_article_sections(html)
            if not hasattr(self, '_article_cache'):
                self._article_cache = {}
            self._article_cache[cache_key] = parsed
        
        # Get full text with section markers for context
        full_sections = parsed.get("_full_sections", [])
        
        # Build a combined text with section info
        combined_parts = []
        section_positions = []  # Track (start_pos, section_info) for each section
        
        current_pos = 0
        for section in full_sections:
            section_text = "\n".join(section["content"])
            section_positions.append({
                "start": current_pos,
                "end": current_pos + len(section_text),
                "index": section["index"],
                "title": section["title"]
            })
            combined_parts.append(section_text)
            current_pos += len(section_text) + 1  # +1 for the join newline
        
        combined_text = "\n".join(combined_parts)
        
        # Find all matches (case-insensitive)
        matches = []
        pattern = re.compile(re.escape(search_term), re.IGNORECASE)
        
        for match in pattern.finditer(combined_text):
            match_start = match.start()
            match_end = match.end()
            
            # Calculate context window
            ctx_start = max(0, match_start - context_chars)
            ctx_end = min(len(combined_text), match_end + context_chars)
            
            # Extract context and highlight match
            before = combined_text[ctx_start:match_start]
            matched_text = combined_text[match_start:match_end]
            after = combined_text[match_end:ctx_end]
            
            # Add ellipsis if truncated
            if ctx_start > 0:
                before = "..." + before.lstrip()
            if ctx_end < len(combined_text):
                after = after.rstrip() + "..."
            
            # Find which section this match is in
            section_hint = None
            for sp in section_positions:
                if sp["start"] <= match_start < sp["end"]:
                    section_hint = f"Section {sp['index']}: {sp['title']}"
                    break
            
            matches.append({
                "match_number": len(matches) + 1,
                "context": f"{before}**{matched_text}**{after}",
                "section_hint": section_hint
            })
            
            # Limit to 10 matches to avoid overwhelming
            if len(matches) >= 10:
                break
        
        return {
            "article_title": parsed.get("title", "Unknown"),
            "search_term": search_term,
            "matches": matches,
            "total_matches": len(list(pattern.finditer(combined_text))),
            "hint": "Use kiwix_read_article_section(book, path, section_index) to read the full section containing a match"
        }
    
    def get_article(self, book: str, path: str) -> Optional[str]:
        """
        Retrieve article content from ZIM.
        DEPRECATED: Use get_article_outline + read_article_section for better results.
        """
        try:
            # Build URL - use /content/ prefix for kiwix-serve
            if path.startswith("/"):
                url = f"{self.base_url}{path}"
            elif book:
                url = f"{self.base_url}/content/{book}/{path}"
            else:
                # Try to use default book
                default_book = self._get_default_book()
                if default_book:
                    url = f"{self.base_url}/content/{default_book}/{path}"
                else:
                    url = f"{self.base_url}/{path}"
            
            response = self.client.get(url)
            response.raise_for_status()
            
            # Extract text from HTML (simplified)
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(response.text, "html.parser")
            
            # Remove scripts and styles
            for tag in soup.find_all(["script", "style", "nav", "header", "footer"]):
                tag.decompose()
            
            # Get text content - increased to 8000 chars as fallback
            text = soup.get_text(separator="\n", strip=True)
            return text[:8000] + "..." if len(text) > 8000 else text
            
        except Exception as e:
            console.print(f"[red]Article fetch error: {e}[/red]")
            return None
    
    def suggest(self, term: str, book: str | None = None, limit: int = 10) -> list[dict]:
        """
        Get article title suggestions.
        
        Args:
            term: Search term for autocomplete
            book: Book ID to search in (uses first available if not specified)
            limit: Maximum suggestions
            
        Returns:
            List of dicts with 'title' and 'path'
        """
        try:
            # Use proper book ID for the suggest API
            if not book:
                book = self._get_default_book()
            
            response = self.client.get(
                f"{self.base_url}/suggest",
                params={"content": book, "term": term, "count": limit},
            )
            
            if response.status_code == 200:
                data = response.json()
                results = []
                for item in data:
                    # Skip "pattern" kind entries (the "containing '...'..." entry)
                    if item.get("kind") == "pattern":
                        continue
                    results.append({
                        "title": item.get("value", item.get("label", "")),
                        "path": item.get("path", ""),
                    })
                return results
            return []
        except Exception as e:
            console.print(f"[red]Suggest error: {e}[/red]")
            return []


# ============================================================================
# Tool Calling Implementation
# ============================================================================

class ToolCallingEngine:
    """
    LLM tool calling engine with multiple backends.
    
    Supports:
    1. Instructor library (Pydantic-validated structured output)
    2. Ollama native function calling
    3. Regex fallback for malformed responses
    """
    
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        kiwix_url: str = KIWIX_URL,
    ):
        self.model = model
        self.kiwix = KiwixClient(kiwix_url)
        self.use_instructor = self._check_instructor()
        
    def _check_instructor(self) -> bool:
        """Check if instructor library is available."""
        try:
            import instructor
            return True
        except ImportError:
            console.print("[yellow]instructor library not found, using fallback parsing[/yellow]")
            return False
    
    def _get_tool_decision_prompt(self, query: str) -> str:
        """Build the prompt for tool decision."""
        return f"""You are a helpful assistant with access to a knowledge base via these tools:

AVAILABLE TOOLS:
1. kiwix_search - Search for articles in the knowledge base
   Parameters: query (string), limit (int, default 5)
   
2. kiwix_read_article - Read the full content of a specific article
   Parameters: book (string - the ZIM identifier), path (string - article path)
   
3. kiwix_suggest - Get article title suggestions for a partial term
   Parameters: term (string)

USER QUESTION: {query}

Decide which tool to use (if any) to help answer this question.
If you can answer without tools, use "no_tool_needed".

Respond in this EXACT JSON format:
{{
    "tool": "kiwix_search" | "kiwix_read_article" | "kiwix_suggest" | "no_tool_needed",
    "reasoning": "brief explanation of why",
    "params": {{"param_name": "value"}} or null
}}"""
    
    def _parse_tool_call_with_instructor(self, query: str) -> Optional[ToolCall]:
        """Use instructor for structured output."""
        try:
            import instructor
            from openai import OpenAI
            
            # Create instructor client wrapping Ollama's OpenAI-compatible API
            client = instructor.from_openai(
                OpenAI(
                    base_url="http://localhost:11434/v1",
                    api_key="ollama",  # Ollama doesn't need a real key
                ),
                mode=instructor.Mode.JSON,
            )
            
            tool_call = client.chat.completions.create(
                model=self.model,
                response_model=ToolCall,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that decides which tools to use."},
                    {"role": "user", "content": self._get_tool_decision_prompt(query)},
                ],
            )
            
            return tool_call
            
        except Exception as e:
            console.print(f"[yellow]Instructor parsing failed: {e}[/yellow]")
            return None
    
    def _parse_tool_call_with_ollama(self, query: str) -> Optional[ToolCall]:
        """Use Ollama native for tool decision."""
        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant. Respond ONLY with valid JSON."},
                    {"role": "user", "content": self._get_tool_decision_prompt(query)},
                ],
                format="json",
            )
            
            content = response["message"]["content"]
            data = json.loads(content)
            
            return ToolCall(
                tool=ToolName(data.get("tool", "no_tool_needed")),
                reasoning=data.get("reasoning", ""),
                params=data.get("params"),
            )
            
        except Exception as e:
            console.print(f"[yellow]JSON parsing failed: {e}[/yellow]")
            return None
    
    def _parse_tool_call_with_regex(self, response_text: str) -> Optional[ToolCall]:
        """Fallback regex parsing for malformed JSON."""
        try:
            # Try to find JSON-like structure
            json_match = re.search(r'\{[^{}]*"tool"[^{}]*\}', response_text, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                return ToolCall(
                    tool=ToolName(data.get("tool", "no_tool_needed")),
                    reasoning=data.get("reasoning", ""),
                    params=data.get("params"),
                )
            
            # Try to extract tool name directly
            tool_match = re.search(r'"tool"\s*:\s*"(\w+)"', response_text)
            if tool_match:
                tool_name = tool_match.group(1)
                return ToolCall(
                    tool=ToolName(tool_name) if tool_name in [t.value for t in ToolName] else ToolName.NO_TOOL,
                    reasoning="Extracted via regex fallback",
                    params=None,
                )
            
            return None
            
        except Exception as e:
            console.print(f"[red]Regex parsing failed: {e}[/red]")
            return None
    
    def decide_tool(self, query: str) -> Optional[ToolCall]:
        """
        Determine which tool to call for a given query.
        
        Tries in order:
        1. Instructor (if available)
        2. Ollama JSON mode
        3. Regex fallback
        """
        console.print(f"\n[cyan]Deciding tool for:[/cyan] {query}")
        
        # Try instructor first
        if self.use_instructor:
            console.print("[dim]Trying instructor library...[/dim]")
            result = self._parse_tool_call_with_instructor(query)
            if result:
                console.print("[green]✓ Instructor parsing succeeded[/green]")
                return result
        
        # Try Ollama JSON mode
        console.print("[dim]Trying Ollama JSON mode...[/dim]")
        result = self._parse_tool_call_with_ollama(query)
        if result:
            console.print("[green]✓ Ollama JSON parsing succeeded[/green]")
            return result
        
        # Regex fallback - get raw response and parse
        console.print("[dim]Trying regex fallback...[/dim]")
        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "user", "content": self._get_tool_decision_prompt(query)},
                ],
            )
            result = self._parse_tool_call_with_regex(response["message"]["content"])
            if result:
                console.print("[yellow]✓ Regex fallback succeeded[/yellow]")
                return result
        except Exception:
            pass
        
        console.print("[red]✗ All parsing methods failed[/red]")
        return None
    
    def execute_tool(self, tool_call: ToolCall) -> ToolCallResponse:
        """Execute a tool call and return the result."""
        console.print(f"\n[cyan]Executing tool:[/cyan] {tool_call.tool.value}")
        console.print(f"[dim]Reasoning: {tool_call.reasoning}[/dim]")
        
        if tool_call.tool == ToolName.NO_TOOL:
            return ToolCallResponse(
                tool="no_tool_needed",
                success=True,
                result="No tool needed - can answer directly",
            )
        
        params = tool_call.params or {}
        
        try:
            if tool_call.tool == ToolName.SEARCH:
                results = self.kiwix.search(
                    query=params.get("query", ""),
                    limit=params.get("limit", 5),
                )
                return ToolCallResponse(
                    tool=tool_call.tool.value,
                    success=True,
                    result=results,
                )
            
            elif tool_call.tool == ToolName.READ_ARTICLE:
                content = self.kiwix.get_article(
                    book=params.get("book", ""),
                    path=params.get("path", ""),
                )
                return ToolCallResponse(
                    tool=tool_call.tool.value,
                    success=content is not None,
                    result=content,
                    error=None if content else "Article not found",
                )
            
            elif tool_call.tool == ToolName.SUGGEST:
                suggestions = self.kiwix.suggest(
                    term=params.get("term", ""),
                )
                return ToolCallResponse(
                    tool=tool_call.tool.value,
                    success=True,
                    result=suggestions,
                )
            
            else:
                return ToolCallResponse(
                    tool=tool_call.tool.value,
                    success=False,
                    error=f"Unknown tool: {tool_call.tool}",
                )
                
        except Exception as e:
            return ToolCallResponse(
                tool=tool_call.tool.value,
                success=False,
                error=str(e),
            )
    
    def query_with_tools(self, question: str) -> str:
        """
        Full query pipeline with tool calling.
        
        1. Decide which tool to use
        2. Execute the tool
        3. Generate response with tool results
        """
        start_time = time.time()
        
        # Step 1: Decide tool
        tool_call = self.decide_tool(question)
        
        if tool_call is None:
            console.print("[yellow]Could not determine tool, answering directly[/yellow]")
            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": question}],
            )
            return response["message"]["content"]
        
        # Display tool decision
        console.print(Panel(
            f"[bold]Tool:[/bold] {tool_call.tool.value}\n"
            f"[bold]Reasoning:[/bold] {tool_call.reasoning}\n"
            f"[bold]Params:[/bold] {json.dumps(tool_call.params, indent=2) if tool_call.params else 'None'}",
            title="Tool Decision",
            border_style="cyan",
        ))
        
        # Step 2: Execute tool
        tool_result = self.execute_tool(tool_call)
        
        # Display tool result
        if tool_result.success:
            result_str = json.dumps(tool_result.result, indent=2) if tool_result.result else "None"
            console.print(Panel(
                result_str[:1000] + "..." if len(result_str) > 1000 else result_str,
                title=f"Tool Result: {tool_result.tool}",
                border_style="green",
            ))
        else:
            console.print(f"[red]Tool execution failed: {tool_result.error}[/red]")
        
        # Step 3: Generate response with context
        if tool_call.tool == ToolName.NO_TOOL or not tool_result.success:
            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": question}],
            )
        else:
            context_prompt = f"""Based on the following information from the knowledge base, answer the user's question.

TOOL USED: {tool_result.tool}
TOOL RESULT:
{json.dumps(tool_result.result, indent=2)}

USER QUESTION: {question}

Provide a helpful, accurate answer based on the information above."""

            response = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant with access to a knowledge base."},
                    {"role": "user", "content": context_prompt},
                ],
            )
        
        elapsed = time.time() - start_time
        console.print(f"\n[dim]Total time: {elapsed:.2f}s[/dim]")
        
        return response["message"]["content"]


# ============================================================================
# Testing Functions
# ============================================================================

def test_tool_decision():
    """Test tool decision with various queries."""
    console.print(Panel.fit(
        "[bold]Tool Calling Test[/bold]\n\n"
        "Testing structured output for LLM tool decisions.\n"
        "This validates VS-014 from the vertical slice.",
        title="🔧 Tool Calling",
        border_style="cyan",
    ))
    
    engine = ToolCallingEngine()
    
    # Test queries that should trigger different tools
    test_queries = [
        ("What is amoxicillin used for?", "Should trigger kiwix_search"),
        ("Search for information about water purification", "Should trigger kiwix_search"),
        ("What is 2 + 2?", "Should NOT need a tool"),
        ("Find articles about first aid", "Should trigger kiwix_search"),
    ]
    
    results = []
    
    for query, expected in test_queries:
        console.print(f"\n[bold]═══ Test Query ═══[/bold]")
        console.print(f"Query: [cyan]{query}[/cyan]")
        console.print(f"Expected: [dim]{expected}[/dim]")
        
        tool_call = engine.decide_tool(query)
        
        if tool_call:
            results.append({
                "query": query,
                "tool": tool_call.tool.value,
                "reasoning": tool_call.reasoning,
                "success": True,
            })
        else:
            results.append({
                "query": query,
                "tool": "FAILED",
                "reasoning": "Parsing failed",
                "success": False,
            })
    
    # Summary table
    console.print("\n[bold]═══ Results Summary ═══[/bold]")
    table = Table(show_header=True)
    table.add_column("Query", width=40)
    table.add_column("Tool", width=20)
    table.add_column("Status", width=10)
    
    for r in results:
        status = "[green]✓[/green]" if r["success"] else "[red]✗[/red]"
        table.add_row(r["query"][:40], r["tool"], status)
    
    console.print(table)
    
    success_rate = sum(1 for r in results if r["success"]) / len(results)
    console.print(f"\n[bold]Success rate:[/bold] {success_rate:.0%}")


def interactive_mode():
    """Interactive tool calling test."""
    console.print(Panel.fit(
        "[bold]Interactive Tool Calling[/bold]\n\n"
        "Ask questions and see how the LLM decides which tools to use.\n"
        "Type 'quit' to exit.",
        title="🔧 Tool Calling",
        border_style="cyan",
    ))
    
    engine = ToolCallingEngine()
    
    # Check Kiwix
    if not engine.kiwix.health_check():
        console.print("[yellow]Warning: Kiwix server not available[/yellow]")
        console.print("[dim]Tool execution will fail, but decision testing will work[/dim]")
    else:
        console.print("[green]✓ Kiwix server connected[/green]")
    
    while True:
        try:
            query = console.input("\n[bold green]Ask>[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/dim]")
            break
        
        if not query or query.lower() == "quit":
            break
        
        response = engine.query_with_tools(query)
        
        console.print("\n[bold]Response:[/bold]")
        console.print(Panel(response, border_style="green"))


def main():
    import argparse
    global DEFAULT_MODEL, KIWIX_URL
    
    parser = argparse.ArgumentParser(description="Tool Calling Test (VS-014)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Ollama model name")
    parser.add_argument("--kiwix-url", default=KIWIX_URL, help="Kiwix server URL")
    parser.add_argument("--test", action="store_true", help="Run automated tests")
    parser.add_argument("--query", help="Single query to process")
    
    args = parser.parse_args()
    DEFAULT_MODEL = args.model
    KIWIX_URL = args.kiwix_url
    
    if args.test:
        test_tool_decision()
    elif args.query:
        engine = ToolCallingEngine(model=args.model, kiwix_url=args.kiwix_url)
        response = engine.query_with_tools(args.query)
        console.print("\n[bold]Response:[/bold]")
        console.print(Panel(response, border_style="green"))
    else:
        interactive_mode()


if __name__ == "__main__":
    main()
