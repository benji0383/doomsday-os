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
    """Test reading a specific article (old method)."""
    console.print(f"\n[bold cyan]═══ Test 4: Read Article (Legacy) ═══[/bold cyan]")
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
    
    # Show preview
    preview = content[:500]
    console.print(Panel(preview + "\n..." if len(content) > 500 else preview, 
                       title="Article Preview (first 500 chars)"))
    
    return content


def test_article_outline(client: KiwixClient, book: str, path: str) -> dict:
    """Test getting article outline with sections."""
    console.print(f"\n[bold cyan]═══ Test 4b: Article Outline (NEW) ═══[/bold cyan]")
    console.print(f"[dim]Book: {book}[/dim]")
    console.print(f"[dim]Path: {path}[/dim]")
    
    outline = client.get_article_outline(book=book, path=path)
    
    if not outline:
        console.print("[yellow]⚠ Article not found[/yellow]")
        return {}
    
    console.print(f"[green]✓ Article: {outline.get('title', 'Unknown')}[/green]")
    console.print(f"[green]✓ Total sections: {outline.get('total_sections', 0)}[/green]")
    
    # Show introduction preview
    intro = outline.get('introduction', '')
    console.print(Panel(intro[:800] + "..." if len(intro) > 800 else intro,
                       title="Introduction Preview"))
    
    # Show section index
    console.print("\n[bold]Section Index:[/bold]")
    for s in outline.get('sections', []):
        indent = "  " * max(0, s.get('level', 0) - 1)
        console.print(f"  {indent}[cyan]{s.get('index')}.[/cyan] {s.get('title')} [dim]({s.get('char_count')} chars)[/dim]")
    
    return outline


def test_read_section(client: KiwixClient, book: str, path: str, section_index: int, section_title: str = "") -> dict:
    """Test reading a specific section."""
    console.print(f"\n[bold cyan]═══ Test 4c: Read Section {section_index} ═══[/bold cyan]")
    console.print(f"[dim]Looking for: {section_title or f'Section {section_index}'}[/dim]")
    
    section = client.read_article_section(book=book, path=path, section_index=section_index)
    
    if not section:
        console.print("[yellow]⚠ Section not found[/yellow]")
        return {}
    
    if "error" in section:
        console.print(f"[yellow]⚠ {section.get('error')}[/yellow]")
        return section
    
    console.print(f"[green]✓ Section: {section.get('section_title')}[/green]")
    console.print(f"[green]✓ Content: {section.get('char_count')} chars (NO TRUNCATION!)[/green]")
    
    content = section.get('content', '')
    console.print(Panel(content[:2000] + "..." if len(content) > 2000 else content,
                       title=f"Section Content: {section.get('section_title')}"))
    
    if section.get('next_section'):
        console.print(f"[dim]Next section: {section['next_section'].get('index')}. {section['next_section'].get('title')}[/dim]")
    
    return section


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


def test_search_in_article(client: KiwixClient, book: str, path: str, search_term: str) -> dict:
    """Test searching for text within an article (like Ctrl+F)."""
    console.print(f"\n[bold cyan]═══ Test 6: Search in Article for '{search_term}' ═══[/bold cyan]")
    console.print(f"[dim]Book: {book}[/dim]")
    console.print(f"[dim]Path: {path}[/dim]")
    
    result = client.search_in_article(book=book, path=path, search_term=search_term, context_chars=200)
    
    if not result:
        console.print("[yellow]⚠ Article not found[/yellow]")
        return {}
    
    console.print(f"[green]✓ Article: {result.get('article_title', 'Unknown')}[/green]")
    console.print(f"[green]✓ Found: {result.get('total_matches', 0)} matches for '{search_term}'[/green]")
    
    matches = result.get('matches', [])
    if matches:
        console.print(f"\n[bold]Match Results ({len(matches)} shown):[/bold]")
        for m in matches:
            section = m.get('section_hint', 'Unknown section')
            console.print(f"\n  [cyan]Match #{m['match_number']}[/cyan] - [dim]{section}[/dim]")
            # Show context with highlighting preserved
            context = m.get('context', '')
            console.print(Panel(context, title=f"Context", border_style="dim"))
    else:
        console.print("[yellow]No matches found in article[/yellow]")
    
    if result.get('hint'):
        console.print(f"\n[dim]Hint: {result.get('hint')}[/dim]")
    
    return result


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
            
            # Find the article that matches the main query term
            main_term = test_query.split()[0].lower()
            target_result = None
            for r in search_results:
                if r.get("title", "").lower() == main_term:
                    target_result = r
                    console.print(f"\n[bold yellow]Found exact match article: {r['title']}[/bold yellow]")
                    break
            
            if not target_result:
                target_result = first_result
                console.print(f"\n[bold yellow]Using first result: {target_result['title']}[/bold yellow]")
            
            article_book = target_result.get("book", first_book)
            article_path = target_result.get("path", "")
            
            if article_path:
                # Test NEW method: get outline first
                outline = test_article_outline(client, article_book, article_path)
                
                if outline and outline.get('sections'):
                    # Look for relevant sections based on query
                    query_words = test_query.lower().split()
                    relevant_sections = []
                    for s in outline.get('sections', []):
                        title_lower = s.get('title', '').lower()
                        if any(w in title_lower for w in query_words):
                            relevant_sections.append(s)
                        # Also look for common medical sections
                        if any(x in title_lower for x in ['dosage', 'dose', 'administration', 'medical use', 'dosing']):
                            if s not in relevant_sections:
                                relevant_sections.append(s)
                    
                    if relevant_sections:
                        console.print(f"\n[bold green]✓ Found {len(relevant_sections)} relevant section(s)![/bold green]")
                        for s in relevant_sections:
                            test_read_section(client, article_book, article_path, s['index'], s['title'])
                    else:
                        console.print("\n[yellow]No sections matching query words found[/yellow]")
                        console.print("[dim]Reading section 1 as example...[/dim]")
                        if len(outline.get('sections', [])) > 1:
                            test_read_section(client, article_book, article_path, 1)
                
                # Also test legacy method for comparison
                console.print("\n[dim]--- Legacy method comparison ---[/dim]")
                test_read_article(client, article_book, article_path)
                
                # Test NEW: Search within article (like Ctrl+F)
                console.print("\n[dim]--- NEW: Search in article (Ctrl+F style) ---[/dim]")
                # Try searching for relevant terms
                search_terms = ["mg", "dose", "dosage", "adult", "maximum"]
                for term in search_terms:
                    result = test_search_in_article(client, article_book, article_path, term)
                    if result and result.get('total_matches', 0) > 0:
                        break  # Found matches, no need to try more terms
        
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
                console.print("[green]• Results include exact match article[/green]")
            else:
                console.print("[yellow]• Results may not include exact match[/yellow]")
            
            console.print("[green]• NEW: Article outline tool provides section index[/green]")
            console.print("[green]• NEW: Section reader provides FULL content[/green]")
        else:
            console.print("[red]• Search returned no results - LLM has no data to work with![/red]")
        
        # Final summary
        console.print("\n" + "═" * 60)
        console.print("[bold]TOOL WORKFLOW (think like a human):[/bold]")
        console.print("┌───────────────────────────────────────────────────────────────┐")
        console.print("│ 1. kiwix_search(query) → Find relevant articles              │")
        console.print("│ 2. kiwix_get_article_outline(book, path)                     │")
        console.print("│    → Get intro + section index (no truncation!)              │")
        console.print("│ 3. kiwix_read_article_section(book, path, index)             │")
        console.print("│    → Read specific section fully (no truncation!)            │")
        console.print("│ 4. kiwix_search_in_article(book, path, term)                 │")
        console.print("│    → Find specific text like Ctrl+F (shows context!)         │")
        console.print("│                                                              │")
        console.print("│ The LLM can now reason like a human:                         │")
        console.print("│ • Browse section titles to find relevant info                │")
        console.print("│ • Use Ctrl+F style search for specific terms (mg, dose...)   │")
        console.print("│ • Read full sections with NO truncation                      │")
        console.print("│ • Follow section hints from search matches                   │")
        console.print("└───────────────────────────────────────────────────────────────┘")
        
        return 0
        
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
