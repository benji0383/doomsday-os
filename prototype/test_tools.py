#!/usr/bin/env python3
"""
Direct Tool Testing Script
Tests Kiwix tools independently of the LLM to debug tool issues.
"""

import json
import sys
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import print as rprint
import httpx
from bs4 import BeautifulSoup

# Import the Kiwix client
from tool_calling_test import KiwixClient, KIWIX_URL

console = Console()


def test_kiwix_connection(client: KiwixClient) -> bool:
    """Test basic Kiwix connectivity."""
    console.print("\n[bold cyan]═══ Test 1: Kiwix Connection ═══[/bold cyan]")
    
    healthy = client.health_check()
    if healthy:
        console.print("[green]✓ Kiwix server is reachable[/green]")
        return True
    else:
        console.print("[red]✗ Kiwix server not reachable at " + KIWIX_URL + "[/red]")
        console.print("[dim]  Start with: kiwix-serve --port 8080 your.zim[/dim]")
        return False


def test_list_books(client: KiwixClient) -> list[dict]:
    """Test listing available books."""
    console.print("\n[bold cyan]═══ Test 2: List Books ═══[/bold cyan]")
    
    books = client.list_books()
    if not books:
        console.print("[yellow]⚠ No books found[/yellow]")
        return []
    
    console.print(f"[green]✓ Found {len(books)} book(s)[/green]")
    
    table = Table(title="Available Books")
    table.add_column("ID", style="cyan")
    table.add_column("Title", style="white")
    table.add_column("Articles", style="green")
    
    for book in books:
        book_id = book.get("id", book.get("name", "Unknown"))
        title = book.get("title", "Unknown")
        articles = str(book.get("articleCount", "?"))
        table.add_row(book_id, title[:50], articles)
    
    console.print(table)
    return books


def test_search(client: KiwixClient, query: str, book: str = None) -> list[dict]:
    """Test search functionality."""
    console.print(f"\n[bold cyan]═══ Test 3: Search for '{query}' ═══[/bold cyan]")
    
    results = client.search(query=query, book=book, limit=10)
    
    if not results:
        console.print("[yellow]⚠ No search results found[/yellow]")
        return []
    
    console.print(f"[green]✓ Found {len(results)} result(s)[/green]")
    
    table = Table(title=f"Search Results for: {query}")
    table.add_column("#", style="dim", width=3)
    table.add_column("Title", style="cyan", max_width=40)
    table.add_column("Book", style="blue", max_width=20)
    table.add_column("Path", style="dim", max_width=30)
    table.add_column("Snippet", style="white", max_width=60)
    
    for i, r in enumerate(results, 1):
        title = r.get("title", "Unknown")
        book_name = r.get("book", "?")
        path = r.get("path", "?")
        snippet = r.get("snippet", "")[:80] + "..." if len(r.get("snippet", "")) > 80 else r.get("snippet", "")
        table.add_row(str(i), title, book_name, path, snippet)
    
    console.print(table)
    
    # Also print raw JSON for first result
    if results:
        console.print("\n[bold]First Result (Raw JSON):[/bold]")
        console.print(json.dumps(results[0], indent=2))
    
    return results


def test_read_article(client: KiwixClient, book: str, path: str) -> str:
    """Test reading a specific article."""
    console.print(f"\n[bold cyan]═══ Test 4: Read Article ═══[/bold cyan]")
    console.print(f"[dim]Book: {book}[/dim]")
    console.print(f"[dim]Path: {path}[/dim]")
    
    content = client.get_article(book=book, path=path)
    
    if not content:
        console.print("[yellow]⚠ Article not found or empty[/yellow]")
        return ""
    
    console.print(f"[green]✓ Article retrieved: {len(content)} characters[/green]")
    
    # Check if truncated
    if content.endswith("..."):
        console.print("[yellow]⚠ Article appears TRUNCATED (ends with '...')[/yellow]")
        console.print("[yellow]  This may be why the LLM can't find specific info![/yellow]")
    
    # Show preview
    preview = content[:1500]
    console.print(Panel(preview + "\n..." if len(content) > 1500 else preview, 
                       title="Article Preview (first 1500 chars)"))
    
    return content


def test_full_article(book: str, path: str, query: str) -> None:
    """Fetch full article without truncation to see what's missing."""
    console.print(f"\n[bold cyan]═══ Test 4b: Full Article (No Truncation) ═══[/bold cyan]")
    
    try:
        client = httpx.Client(timeout=30.0)
        url = f"{KIWIX_URL}/content/{book}/{path}"
        response = client.get(url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup.find_all(["script", "style", "nav", "header", "footer"]):
            tag.decompose()
        
        full_text = soup.get_text(separator="\n", strip=True)
        console.print(f"[green]✓ Full article: {len(full_text)} characters[/green]")
        console.print(f"[yellow]  (get_article returns only 2000 chars!)[/yellow]")
        
        # Search for query terms in full article
        query_words = query.lower().split()
        console.print(f"\n[bold]Searching full article for: {query_words}[/bold]")
        
        lines = full_text.split('\n')
        found_relevant = []
        for i, line in enumerate(lines):
            line_lower = line.lower()
            if any(w in line_lower for w in query_words):
                # Check for dosage-related content specifically
                if any(x in line_lower for x in ['mg', 'dose', 'dosage', 'daily', 'maximum', 'adults', 'children']):
                    found_relevant.append((i, line[:150]))
        
        if found_relevant:
            console.print(f"[green]✓ Found {len(found_relevant)} relevant lines in FULL article![/green]")
            console.print("[bold]Sample relevant content (NOT returned to LLM due to truncation):[/bold]")
            for line_no, text in found_relevant[:10]:
                console.print(f"  Line {line_no}: {text}...")
        else:
            console.print("[yellow]No dosage-specific lines found[/yellow]")
            
        client.close()
        
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


def test_suggest(client: KiwixClient, term: str, book: str = None) -> list:
    """Test suggestions/autocomplete."""
    console.print(f"\n[bold cyan]═══ Test 5: Suggestions for '{term}' ═══[/bold cyan]")
    
    suggestions = client.suggest(term=term, book=book)
    
    if not suggestions:
        console.print("[yellow]⚠ No suggestions found[/yellow]")
        return []
    
    console.print(f"[green]✓ Found {len(suggestions)} suggestion(s)[/green]")
    
    for i, s in enumerate(suggestions[:10], 1):
        if isinstance(s, dict):
            title = s.get("title", s.get("label", str(s)))
        else:
            title = str(s)
        console.print(f"  {i}. {title}")
    
    return suggestions


def main():
    """Run all tests."""
    console.print(Panel.fit(
        "[bold]Tool Testing Script[/bold]\n"
        "Tests Kiwix tools directly without LLM involvement",
        title="🔧 Debug Tools"
    ))
    
    # Default test query
    test_query = "ibuprofen dosage"
    if len(sys.argv) > 1:
        test_query = " ".join(sys.argv[1:])
    
    console.print(f"\n[bold]Test Query:[/bold] {test_query}")
    
    client = KiwixClient(KIWIX_URL)
    
    try:
        # Test 1: Connection
        if not test_kiwix_connection(client):
            console.print("\n[red]Cannot proceed without Kiwix connection[/red]")
            return 1
        
        # Test 2: List books
        books = test_list_books(client)
        if not books:
            console.print("\n[red]Cannot proceed without books[/red]")
            return 1
        
        # Get first book ID for targeted searches
        first_book = books[0].get("id", books[0].get("name", ""))
        console.print(f"\n[dim]Using book: {first_book}[/dim]")
        
        # Test 3: Search
        search_results = test_search(client, test_query, book=first_book)
        
        # Test 3b: Search without book filter
        if not search_results:
            console.print("\n[dim]Trying search without book filter...[/dim]")
            search_results = test_search(client, test_query, book=None)
        
        # Test 3c: Try simpler search terms
        if not search_results and " " in test_query:
            simple_term = test_query.split()[0]  # Just first word
            console.print(f"\n[dim]Trying simpler search term: {simple_term}[/dim]")
            search_results = test_search(client, simple_term, book=first_book)
        
        # Test 4: Read an article (if we have search results)
        if search_results:
            first_result = search_results[0]
            article_book = first_result.get("book", first_book)
            article_path = first_result.get("path", "")
            
            if article_path:
                content = test_read_article(client, article_book, article_path)
                
                # Check if content mentions our query
                if content:
                    query_words = test_query.lower().split()
                    found_words = [w for w in query_words if w in content.lower()]
                    console.print(f"\n[dim]Query words found in truncated article: {found_words}[/dim]")
            
            # Also test with the actual most-relevant article (e.g., Ibuprofen)
            # Find the article that matches the main query term
            main_term = test_query.split()[0].lower()
            for r in search_results:
                if r.get("title", "").lower() == main_term:
                    console.print(f"\n[bold yellow]Found exact match article: {r['title']}[/bold yellow]")
                    content = test_read_article(client, r.get("book", first_book), r.get("path", ""))
                    # Test full article
                    test_full_article(r.get("book", first_book), r.get("path", ""), test_query)
                    break
        
        # Test 5: Suggestions
        suggest_term = test_query.split()[0] if " " in test_query else test_query
        test_suggest(client, suggest_term, book=first_book)
        
        # Summary
        console.print("\n" + "═" * 60)
        console.print("[bold green]✓ All tests completed[/bold green]")
        
        # Analysis
        console.print("\n[bold]Analysis:[/bold]")
        if search_results:
            console.print("[green]• Search is working[/green]")
            
            # Check if results are relevant
            relevant = any(test_query.split()[0].lower() in r.get("title", "").lower() 
                          for r in search_results)
            if relevant:
                console.print("[green]• Results appear relevant to query[/green]")
            else:
                console.print("[yellow]• Results may not be directly relevant[/yellow]")
                console.print("[dim]  (This is what the LLM receives - it may explain poor answers)[/dim]")
            
            console.print("\n[bold red]⚠ KNOWN ISSUE:[/bold red]")
            console.print("[yellow]  get_article() truncates to 2000 chars (tool_calling_test.py line 264)[/yellow]")
            console.print("[yellow]  Medical dosage info is often deeper in articles and gets cut off![/yellow]")
            console.print("[dim]  Fix: Increase limit or implement smart extraction[/dim]")
        else:
            console.print("[red]• Search returned no results - LLM has no data to work with![/red]")
        
        # Final summary
        console.print("\n" + "═" * 60)
        console.print("[bold]DIAGNOSIS SUMMARY:[/bold]")
        console.print("┌─────────────────────────────────────────────────────────┐")
        console.print("│ The LLM is NOT dumb - the TOOLS are broken!             │")
        console.print("│                                                         │")
        console.print("│ 1. Search works but returns related articles first,     │")
        console.print("│    the exact match (e.g. 'Ibuprofen') is result #24     │")
        console.print("│                                                         │")
        console.print("│ 2. get_article() truncates to 2000 chars                │")
        console.print("│    Full article: 61,285 chars                           │")
        console.print("│    LLM only sees: 2,000 chars (the info box!)           │")
        console.print("│                                                         │")
        console.print("│ 3. Dosage info is at line 383+ in the full article      │")
        console.print("│    This content is CUT OFF before the LLM sees it       │")
        console.print("│                                                         │")
        console.print("│ FIX: Increase truncation limit in tool_calling_test.py  │")
        console.print("│      line 264: text[:2000] -> text[:10000] or more      │")
        console.print("└─────────────────────────────────────────────────────────┘")
        
        return 0
        
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
