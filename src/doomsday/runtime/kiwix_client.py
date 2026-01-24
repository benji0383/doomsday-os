"""
Kiwix API client for the Doomsday OS runtime.

Provides async access to kiwix-serve for searching and reading articles.

Features:
- Connection pooling for efficient resource usage
- Automatic retries with exponential backoff
- Health check monitoring
"""

import asyncio
import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any, TypeVar

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Type variable for generic retry function
T = TypeVar("T")


@dataclass
class SearchResult:
    """A search result from Kiwix."""

    title: str
    book: str
    path: str
    snippet: str


@dataclass
class Book:
    """A ZIM book served by Kiwix."""

    id: str
    name: str
    title: str
    description: str
    article_count: int


@dataclass
class ArticleSection:
    """A section in an article."""

    index: int
    title: str
    level: int
    char_count: int


@dataclass
class ArticleOutline:
    """Outline of an article showing structure."""

    title: str
    introduction: str
    sections: list[ArticleSection]
    total_sections: int


@dataclass
class SectionContent:
    """Content of a specific section."""

    title: str
    level: int
    content: str


@dataclass
class TextMatch:
    """A text match found in an article."""

    section_title: str
    context: str
    match_position: int


class KiwixClient:
    """
    Async client for the Kiwix API.
    
    Connects to kiwix-serve to search and retrieve articles
    from ZIM files.
    
    Features:
    - Connection pooling with configurable limits
    - Automatic retries with exponential backoff
    - Caching for book list
    """

    # Default retry settings
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_RETRY_DELAY = 0.5  # seconds
    DEFAULT_RETRY_BACKOFF = 2.0  # exponential backoff multiplier
    
    # Connection pool defaults
    DEFAULT_MAX_CONNECTIONS = 10
    DEFAULT_MAX_KEEPALIVE_CONNECTIONS = 5

    def __init__(
        self,
        base_url: str = "http://localhost:8080",
        timeout: float = 30.0,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
        retry_backoff: float = DEFAULT_RETRY_BACKOFF,
        max_connections: int = DEFAULT_MAX_CONNECTIONS,
        max_keepalive_connections: int = DEFAULT_MAX_KEEPALIVE_CONNECTIONS,
    ):
        """
        Initialize the Kiwix client.
        
        Args:
            base_url: Base URL of the kiwix-serve instance
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts for transient failures
            retry_delay: Initial delay between retries in seconds
            retry_backoff: Multiplier for exponential backoff
            max_connections: Maximum concurrent connections
            max_keepalive_connections: Maximum keep-alive connections
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.retry_backoff = retry_backoff
        self.max_connections = max_connections
        self.max_keepalive_connections = max_keepalive_connections
        self._books_cache: list[Book] | None = None
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client with connection pooling."""
        if self._client is None or self._client.is_closed:
            # Configure connection pool limits
            limits = httpx.Limits(
                max_connections=self.max_connections,
                max_keepalive_connections=self.max_keepalive_connections,
            )
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                limits=limits,
            )
        return self._client

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> httpx.Response:
        """
        Make an HTTP request with automatic retries.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            url: Request URL
            **kwargs: Additional arguments for httpx request
            
        Returns:
            HTTP response
            
        Raises:
            httpx.HTTPError: If all retries fail
        """
        client = await self._get_client()
        last_exception: Exception | None = None
        delay = self.retry_delay
        
        for attempt in range(self.max_retries + 1):
            try:
                response = await client.request(method, url, **kwargs)
                # Success - return response
                return response
            except (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
                httpx.NetworkError,
            ) as e:
                last_exception = e
                if attempt < self.max_retries:
                    logger.warning(
                        f"Request to {url} failed (attempt {attempt + 1}/{self.max_retries + 1}): {e}. "
                        f"Retrying in {delay:.1f}s..."
                    )
                    await asyncio.sleep(delay)
                    delay *= self.retry_backoff
                else:
                    logger.error(
                        f"Request to {url} failed after {self.max_retries + 1} attempts: {e}"
                    )
            except Exception as e:
                # Non-retryable error
                logger.error(f"Request to {url} failed with non-retryable error: {e}")
                raise
        
        # All retries exhausted
        if last_exception:
            raise last_exception
        raise httpx.HTTPError(f"Request to {url} failed after {self.max_retries + 1} attempts")

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "KiwixClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        await self.close()

    async def health_check(self) -> bool:
        """
        Check if kiwix-serve is running.
        
        Note: Does NOT use retry logic - for quick health checks.
        
        Returns:
            True if the server is accessible
        """
        try:
            client = await self._get_client()
            response = await client.get(f"{self.base_url}/")
            return response.status_code == 200
        except Exception:
            return False

    async def list_books(self, force_refresh: bool = False) -> list[Book]:
        """
        List available ZIM books from the server.
        
        Args:
            force_refresh: Force refresh of cached books list
            
        Returns:
            List of available books
        """
        if self._books_cache is not None and not force_refresh:
            return self._books_cache

        try:
            response = await self._request_with_retry(
                "GET",
                f"{self.base_url}/catalog/v2/entries",
            )

            if response.status_code != 200:
                return []

            # Parse OPDS/Atom XML feed
            root = ET.fromstring(response.text)
            ns = {
                'atom': 'http://www.w3.org/2005/Atom',
            }

            books = []
            for entry in root.findall('atom:entry', ns):
                name_el = entry.find('name')
                flavour_el = entry.find('flavour')
                title_el = entry.find('atom:title', ns)
                summary_el = entry.find('atom:summary', ns)
                article_count_el = entry.find('articleCount')

                # Find the content link to get exact book ID
                book_id = ""
                for link in entry.findall('atom:link', ns):
                    href = link.get('href', '')
                    if '/content/' in href:
                        book_id = href.split('/content/')[-1]
                        break

                # Fallback: construct from name and flavour
                if not book_id:
                    name = name_el.text if name_el is not None else ""
                    flavour = flavour_el.text if flavour_el is not None else ""
                    book_id = f"{name}_{flavour}" if flavour else name

                books.append(Book(
                    id=book_id,
                    name=name_el.text if name_el is not None else "",
                    title=title_el.text if title_el is not None else "",
                    description=summary_el.text if summary_el is not None else "",
                    article_count=int(article_count_el.text) if article_count_el is not None else 0,
                ))

            self._books_cache = books
            return books

        except Exception:
            return []

    async def _get_default_book_id(self) -> str:
        """Get the first available book ID."""
        books = await self.list_books()
        return books[0].id if books else ""

    async def search(
        self,
        query: str,
        book: str | None = None,
        limit: int = 5,
    ) -> list[SearchResult]:
        """
        Full-text search across ZIM content.
        
        Args:
            query: Search query
            book: Book ID to search in (uses all books if not specified)
            limit: Maximum results to return
            
        Returns:
            List of search results
        """
        try:
            params: dict[str, Any] = {"pattern": query, "count": limit}

            response = await self._request_with_retry(
                "GET",
                f"{self.base_url}/search",
                params=params,
            )

            if response.status_code != 200:
                return []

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
                        book_from_url = ""
                        if "/content/" in href:
                            parts = href.split("/content/", 1)[-1].split("/", 1)
                            book_from_url = parts[0] if parts else ""
                            path = parts[1] if len(parts) > 1 else ""

                        # Truncate snippet if too long
                        if len(snippet) > 300:
                            snippet = snippet[:300] + "..."

                        results.append(SearchResult(
                            title=title,
                            book=book_from_url,
                            path=path,
                            snippet=snippet,
                        ))

            # Kiwix may return more results than requested, truncate to limit
            return results[:limit]

        except Exception:
            return []

    async def get_article(self, book: str, path: str) -> str | None:
        """
        Get the full HTML content of an article.
        
        Args:
            book: Book ID
            path: Article path within the book
            
        Returns:
            Article HTML or None if not found
        """
        try:
            if path.startswith("/"):
                url = f"{self.base_url}{path}"
            elif book:
                url = f"{self.base_url}/content/{book}/{path}"
            else:
                default_book = await self._get_default_book_id()
                if default_book:
                    url = f"{self.base_url}/content/{default_book}/{path}"
                else:
                    return None

            response = await self._request_with_retry("GET", url)

            if response.status_code != 200:
                return None

            return response.text

        except Exception:
            return None

    async def get_article_outline(
        self,
        book: str,
        path: str,
    ) -> ArticleOutline | None:
        """
        Get the outline of an article showing its structure.
        
        Args:
            book: Book ID
            path: Article path
            
        Returns:
            ArticleOutline with title, introduction, and section list
        """
        html = await self.get_article(book, path)
        if html is None:
            return None

        return self._parse_article_to_outline(html)

    def _parse_article_to_outline(self, html: str) -> ArticleOutline:
        """Parse HTML article into an outline structure."""
        soup = BeautifulSoup(html, "html.parser")

        # Remove scripts, styles, nav elements
        for tag in soup.find_all(["script", "style", "nav", "header", "footer"]):
            tag.decompose()

        # Get article title - try multiple methods
        title = ""
        # Method 1: h1 with class "mw-first-heading" (modern Wikipedia)
        title_tag = soup.find("h1", class_="mw-first-heading")
        if title_tag:
            title = title_tag.get_text(strip=True)

        # Method 2: span with class "mw-page-title-main"
        if not title:
            title_tag = soup.find("span", class_="mw-page-title-main")
            if title_tag:
                title = title_tag.get_text(strip=True)

        # Method 3: Regular h1
        if not title:
            title_tag = soup.find("h1")
            if title_tag:
                title = title_tag.get_text(strip=True)

        # Method 4: Title tag
        if not title:
            title_tag = soup.find("title")
            if title_tag:
                title = title_tag.get_text(strip=True)
                # Remove Wikipedia suffix if present
                if " - Wikipedia" in title:
                    title = title.replace(" - Wikipedia", "")

        # Find the main content area
        content = (
            soup.find("div", class_="mw-parser-output")
            or soup.find("article")
            or soup.find("body")
            or soup
        )

        # Get introduction (content before first h2)
        first_h2 = content.find("h2")
        intro_parts = []

        if first_h2:
            for element in content.find_all(["p"], recursive=False):
                if first_h2 in element.find_all_next():
                    text = element.get_text(strip=True)
                    if text:
                        intro_parts.append(text)
                else:
                    break

        # Alternative: get paragraphs before first header
        if not intro_parts:
            for child in content.children:
                if hasattr(child, 'name'):
                    if child.name in ["h2", "h3", "h4", "h5", "h6"]:
                        break
                    if child.name == "p":
                        text = child.get_text(strip=True)
                        if text:
                            intro_parts.append(text)

        intro_text = "\n".join(intro_parts)
        # Truncate introduction
        if len(intro_text) > 1500:
            intro_text = intro_text[:1500] + "..."

        # Find all section headers
        headers = content.find_all(["h2", "h3", "h4", "h5", "h6"])
        sections = []

        for i, header in enumerate(headers):
            section_title = header.get_text(strip=True)
            # Clean up Wikipedia edit links
            section_title = section_title.replace("[edit]", "").strip()

            level = int(header.name[1])

            # Estimate section content size
            char_count = 0
            for element in header.find_all_next():
                if element.name in ["h2", "h3", "h4", "h5", "h6"]:
                    break
                if element.name in ["p", "li", "dd", "dt"]:
                    char_count += len(element.get_text(strip=True))

            sections.append(ArticleSection(
                index=i + 1,  # 0 would be introduction
                title=section_title,
                level=level,
                char_count=char_count,
            ))

        return ArticleOutline(
            title=title,
            introduction=intro_text,
            sections=sections,
            total_sections=len(sections),
        )

    async def read_article_section(
        self,
        book: str,
        path: str,
        section_index: int,
    ) -> SectionContent | None:
        """
        Read a specific section of an article.
        
        Args:
            book: Book ID
            path: Article path
            section_index: Section index (0 = introduction)
            
        Returns:
            SectionContent with the text
        """
        html = await self.get_article(book, path)
        if html is None:
            return None

        return self._extract_section(html, section_index)

    def _extract_section(self, html: str, section_index: int) -> SectionContent | None:
        """Extract a specific section from article HTML."""
        soup = BeautifulSoup(html, "html.parser")

        # Remove scripts, styles
        for tag in soup.find_all(["script", "style", "nav", "header", "footer"]):
            tag.decompose()

        content = (
            soup.find("div", class_="mw-parser-output")
            or soup.find("article")
            or soup.find("body")
            or soup
        )

        # Index 0 = introduction
        if section_index == 0:
            intro_parts = []
            for child in content.children:
                if hasattr(child, 'name'):
                    if child.name in ["h2", "h3", "h4", "h5", "h6"]:
                        break
                    if child.name in ["p", "ul", "ol", "dl"]:
                        intro_parts.append(child.get_text(strip=True))

            return SectionContent(
                title="Introduction",
                level=0,
                content="\n\n".join(intro_parts),
            )

        # Find the requested section header
        headers = content.find_all(["h2", "h3", "h4", "h5", "h6"])

        if section_index < 1 or section_index > len(headers):
            return None

        header = headers[section_index - 1]
        section_title = header.get_text(strip=True).replace("[edit]", "").strip()
        level = int(header.name[1])

        # Get content until next header
        content_parts = []
        for element in header.find_all_next():
            if element.name in ["h2", "h3", "h4", "h5", "h6"]:
                break
            if element.name in ["p", "li", "dd", "dt", "pre", "code"]:
                text = element.get_text(strip=True)
                if text:
                    content_parts.append(text)

        return SectionContent(
            title=section_title,
            level=level,
            content="\n\n".join(content_parts),
        )

    async def search_in_article(
        self,
        book: str,
        path: str,
        search_term: str,
        context_chars: int = 200,
    ) -> list[TextMatch]:
        """
        Search for specific text within an article.
        
        Args:
            book: Book ID
            path: Article path
            search_term: Text to search for
            context_chars: Characters of context around each match
            
        Returns:
            List of matches with surrounding context
        """
        html = await self.get_article(book, path)
        if html is None:
            return []

        soup = BeautifulSoup(html, "html.parser")

        # Remove scripts, styles
        for tag in soup.find_all(["script", "style"]):
            tag.decompose()

        content = (
            soup.find("div", class_="mw-parser-output")
            or soup.find("article")
            or soup.find("body")
            or soup
        )

        # Get full text content
        full_text = content.get_text()
        search_lower = search_term.lower()
        text_lower = full_text.lower()

        matches = []
        pos = 0

        while True:
            idx = text_lower.find(search_lower, pos)
            if idx == -1:
                break

            # Get context around the match
            start = max(0, idx - context_chars)
            end = min(len(full_text), idx + len(search_term) + context_chars)
            context = full_text[start:end].strip()

            # Add ellipsis if truncated
            if start > 0:
                context = "..." + context
            if end < len(full_text):
                context = context + "..."

            # Try to determine which section this is in
            # (simplified - just use position in text)
            section_title = "Article content"

            matches.append(TextMatch(
                section_title=section_title,
                context=context,
                match_position=idx,
            ))

            pos = idx + 1

            # Limit matches
            if len(matches) >= 10:
                break

        return matches
