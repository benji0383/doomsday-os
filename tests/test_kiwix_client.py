"""
Tests for the Doomsday OS Kiwix client.

These tests require a running kiwix-serve instance on localhost:8080.
"""

import pytest

from doomsday.runtime.kiwix_client import (
    KiwixClient,
    ArticleOutline,
    Book,
    SearchResult,
    SectionContent,
    TextMatch,
)


# Mark all tests in this module as requiring kiwix
pytestmark = pytest.mark.kiwix


class TestKiwixClientConnection:
    """Tests for basic Kiwix client connectivity."""
    
    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test that health check works when server is running."""
        async with KiwixClient() as client:
            is_healthy = await client.health_check()
            assert is_healthy, "Kiwix server should be running on localhost:8080"
    
    @pytest.mark.asyncio
    async def test_health_check_bad_url(self):
        """Test that health check fails for bad URL."""
        async with KiwixClient(base_url="http://localhost:99999") as client:
            is_healthy = await client.health_check()
            assert not is_healthy


class TestKiwixClientBooks:
    """Tests for book listing functionality."""
    
    @pytest.mark.asyncio
    async def test_list_books(self):
        """Test listing available books."""
        async with KiwixClient() as client:
            books = await client.list_books()
            
            assert isinstance(books, list)
            assert len(books) > 0, "Should have at least one book loaded"
            
            # Check first book structure
            book = books[0]
            assert isinstance(book, Book)
            assert book.id  # Should have an ID
            assert book.title  # Should have a title
    
    @pytest.mark.asyncio
    async def test_list_books_caching(self):
        """Test that book list is cached."""
        async with KiwixClient() as client:
            books1 = await client.list_books()
            books2 = await client.list_books()
            
            # Should return same cached object
            assert books1 is books2
            
            # Force refresh should return new list
            books3 = await client.list_books(force_refresh=True)
            assert books1 is not books3


class TestKiwixClientSearch:
    """Tests for search functionality."""
    
    @pytest.mark.asyncio
    async def test_search_returns_results(self):
        """Test that search returns results."""
        async with KiwixClient() as client:
            # Search for a common medical term
            results = await client.search("medicine")
            
            assert isinstance(results, list)
            # Medicine should definitely return results from a medical wiki
            assert len(results) > 0, "Search for 'medicine' should return results"
    
    @pytest.mark.asyncio
    async def test_search_result_structure(self):
        """Test that search results have correct structure."""
        async with KiwixClient() as client:
            results = await client.search("drug", limit=1)
            
            if results:
                result = results[0]
                assert isinstance(result, SearchResult)
                assert result.title
                assert result.book
                assert result.path
    
    @pytest.mark.asyncio
    async def test_search_limit(self):
        """Test that search respects limit parameter."""
        async with KiwixClient() as client:
            results = await client.search("treatment", limit=3)
            
            assert len(results) <= 3
    
    @pytest.mark.asyncio
    async def test_search_no_results(self):
        """Test search that returns no results."""
        async with KiwixClient() as client:
            # Very unlikely search term
            results = await client.search("xyzzy12345qwerty98765")
            
            assert isinstance(results, list)
            assert len(results) == 0


class TestKiwixClientArticle:
    """Tests for article retrieval."""
    
    @pytest.mark.asyncio
    async def test_get_article(self):
        """Test getting an article's HTML content."""
        async with KiwixClient() as client:
            # First search to get a valid article path
            results = await client.search("aspirin", limit=1)
            
            if not results:
                pytest.skip("No search results for 'aspirin'")
            
            result = results[0]
            html = await client.get_article(result.book, result.path)
            
            assert html is not None
            assert len(html) > 0
            assert "<" in html  # Should contain HTML tags
    
    @pytest.mark.asyncio
    async def test_get_article_not_found(self):
        """Test getting a non-existent article."""
        async with KiwixClient() as client:
            books = await client.list_books()
            if not books:
                pytest.skip("No books available")
            
            html = await client.get_article(books[0].id, "nonexistent_article_12345")
            
            # Should return None or empty for missing article
            # (behavior depends on kiwix-serve error handling)
            # Just check it doesn't crash


class TestKiwixClientOutline:
    """Tests for article outline functionality."""
    
    @pytest.mark.asyncio
    async def test_get_article_outline(self):
        """Test getting an article outline."""
        async with KiwixClient() as client:
            # Search for an article with sections
            results = await client.search("diabetes", limit=1)
            
            if not results:
                pytest.skip("No search results for 'diabetes'")
            
            result = results[0]
            outline = await client.get_article_outline(result.book, result.path)
            
            assert outline is not None
            assert isinstance(outline, ArticleOutline)
            assert outline.title
            # Wikipedia articles typically have sections


class TestKiwixClientSection:
    """Tests for section reading functionality."""
    
    @pytest.mark.asyncio
    async def test_read_introduction(self):
        """Test reading the introduction section."""
        async with KiwixClient() as client:
            results = await client.search("ibuprofen", limit=1)
            
            if not results:
                pytest.skip("No search results for 'ibuprofen'")
            
            result = results[0]
            section = await client.read_article_section(result.book, result.path, 0)
            
            assert section is not None
            assert isinstance(section, SectionContent)
            assert section.title == "Introduction"
            assert section.level == 0


class TestKiwixClientSearchInArticle:
    """Tests for in-article search functionality."""
    
    @pytest.mark.asyncio
    async def test_search_in_article(self):
        """Test searching for text within an article."""
        async with KiwixClient() as client:
            results = await client.search("acetaminophen", limit=1)
            
            if not results:
                pytest.skip("No search results for 'acetaminophen'")
            
            result = results[0]
            matches = await client.search_in_article(
                result.book,
                result.path,
                "pain",
            )
            
            assert isinstance(matches, list)
            # Acetaminophen article should mention pain
            if matches:
                match = matches[0]
                assert isinstance(match, TextMatch)
                assert "pain" in match.context.lower()
    
    @pytest.mark.asyncio
    async def test_search_in_article_no_matches(self):
        """Test searching for text that doesn't exist."""
        async with KiwixClient() as client:
            results = await client.search("aspirin", limit=1)
            
            if not results:
                pytest.skip("No search results for 'aspirin'")
            
            result = results[0]
            matches = await client.search_in_article(
                result.book,
                result.path,
                "xyzzy12345qwerty",
            )
            
            assert isinstance(matches, list)
            assert len(matches) == 0
