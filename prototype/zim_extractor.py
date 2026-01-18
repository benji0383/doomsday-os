"""
ZIM File Text Extractor
Extracts article text from ZIM files using libzim.

Usage:
    from zim_extractor import ZimExtractor
    
    with ZimExtractor("path/to/file.zim") as zim:
        for article in zim.iter_articles():
            print(article["title"], len(article["text"]))
"""

import re
from pathlib import Path
from typing import Iterator, Optional
from dataclasses import dataclass

from bs4 import BeautifulSoup
import html2text
from libzim.reader import Archive
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

console = Console()


@dataclass
class Article:
    """Represents an extracted article from a ZIM file."""
    title: str
    path: str
    text: str
    source_zim: str
    word_count: int


class ZimExtractor:
    """
    Extracts text content from ZIM archives.
    
    Uses libzim for reading and BeautifulSoup/html2text for HTML→text conversion.
    Streams articles without extracting entire ZIM to disk.
    """
    
    def __init__(self, zim_path: str | Path):
        self.zim_path = Path(zim_path)
        self.archive: Optional[Archive] = None
        self._html2text = html2text.HTML2Text()
        self._html2text.ignore_links = False
        self._html2text.ignore_images = True
        self._html2text.ignore_emphasis = False
        self._html2text.body_width = 0  # Don't wrap text
        
    def __enter__(self):
        self.open()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        
    def open(self):
        """Open the ZIM archive."""
        if not self.zim_path.exists():
            raise FileNotFoundError(f"ZIM file not found: {self.zim_path}")
        self.archive = Archive(str(self.zim_path))
        console.print(f"[green]Opened ZIM:[/green] {self.zim_path.name}")
        console.print(f"[dim]  Entry count: {self.archive.entry_count}[/dim]")
        console.print(f"[dim]  Article count: {self.archive.article_count}[/dim]")
        
    def close(self):
        """Close the ZIM archive."""
        self.archive = None
        
    @property
    def article_count(self) -> int:
        """Return the number of articles in the ZIM."""
        if self.archive is None:
            raise RuntimeError("ZIM not opened")
        return self.archive.article_count
    
    def _clean_html(self, html_content: str) -> str:
        """
        Convert HTML to clean text.
        
        Uses BeautifulSoup to remove scripts/styles, then html2text for conversion.
        """
        # Parse HTML
        soup = BeautifulSoup(html_content, "html.parser")
        
        # Remove unwanted elements
        for element in soup.find_all(["script", "style", "nav", "header", "footer", "aside"]):
            element.decompose()
            
        # Remove navigation/sidebar divs common in Wikipedia
        for div in soup.find_all("div", class_=re.compile(r"(nav|sidebar|toc|mw-jump|mw-navigation)")):
            div.decompose()
            
        # Convert to text
        text = self._html2text.handle(str(soup))
        
        # Clean up whitespace
        text = re.sub(r'\n{3,}', '\n\n', text)  # Max 2 newlines
        text = re.sub(r'[ \t]+', ' ', text)  # Collapse horizontal whitespace
        text = text.strip()
        
        return text
    
    def _is_content_article(self, entry) -> bool:
        """Check if entry is a content article (not redirect, metadata, etc.)."""
        try:
            # Skip redirects
            if entry.is_redirect:
                return False
            
            # Get the item
            item = entry.get_item()
            
            # Check mimetype - we want HTML articles
            mimetype = item.mimetype
            if "html" not in mimetype.lower():
                return False
            
            # Skip special pages
            path = entry.path
            if any(prefix in path for prefix in ["User:", "Talk:", "Wikipedia:", "File:", "Template:", "Category:", "Portal:", "Help:", "Special:"]):
                return False
                
            return True
            
        except Exception:
            return False
    
    def iter_articles(
        self,
        min_words: int = 50,
        show_progress: bool = True
    ) -> Iterator[Article]:
        """
        Iterate over all content articles in the ZIM.
        
        Args:
            min_words: Minimum word count to include article
            show_progress: Show progress bar
            
        Yields:
            Article objects with extracted text
        """
        if self.archive is None:
            raise RuntimeError("ZIM not opened. Use context manager or call open().")
        
        source_zim = self.zim_path.stem
        
        # Get all entries
        all_entries = list(self.archive.iter_by_path())
        
        if show_progress:
            progress = Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            )
            with progress:
                task = progress.add_task(
                    f"[cyan]Extracting articles from {self.zim_path.name}...",
                    total=len(all_entries)
                )
                
                for entry in all_entries:
                    progress.advance(task)
                    
                    if not self._is_content_article(entry):
                        continue
                    
                    try:
                        item = entry.get_item()
                        content = bytes(item.content).decode("utf-8", errors="ignore")
                        text = self._clean_html(content)
                        
                        word_count = len(text.split())
                        if word_count < min_words:
                            continue
                        
                        yield Article(
                            title=entry.title,
                            path=entry.path,
                            text=text,
                            source_zim=source_zim,
                            word_count=word_count,
                        )
                        
                    except Exception as e:
                        console.print(f"[yellow]Warning: Failed to process {entry.path}: {e}[/yellow]")
                        continue
        else:
            for entry in all_entries:
                if not self._is_content_article(entry):
                    continue
                
                try:
                    item = entry.get_item()
                    content = bytes(item.content).decode("utf-8", errors="ignore")
                    text = self._clean_html(content)
                    
                    word_count = len(text.split())
                    if word_count < min_words:
                        continue
                    
                    yield Article(
                        title=entry.title,
                        path=entry.path,
                        text=text,
                        source_zim=source_zim,
                        word_count=word_count,
                    )
                    
                except Exception:
                    continue


def main():
    """Test the ZIM extractor."""
    import sys
    
    if len(sys.argv) < 2:
        console.print("[red]Usage: python zim_extractor.py <path_to_zim>[/red]")
        console.print("\nExample ZIM files to download:")
        console.print("  - wikipedia_en_medicine_maxi (medical content, ~2GB)")
        console.print("  - wikipedia_en_simple_all (simple English, ~1GB)")
        console.print("  - wikibooks_en_all (how-to content)")
        console.print("\nDownload from: https://download.kiwix.org/zim/")
        sys.exit(1)
    
    zim_path = sys.argv[1]
    
    with ZimExtractor(zim_path) as extractor:
        article_count = 0
        total_words = 0
        
        console.print("\n[bold]Sample articles:[/bold]\n")
        
        for article in extractor.iter_articles(min_words=100):
            article_count += 1
            total_words += article.word_count
            
            # Print first 5 articles as samples
            if article_count <= 5:
                console.print(f"[bold]{article.title}[/bold]")
                console.print(f"  Path: {article.path}")
                console.print(f"  Words: {article.word_count}")
                console.print(f"  Preview: {article.text[:200]}...")
                console.print()
        
        console.print(f"\n[green]Extraction complete![/green]")
        console.print(f"  Total articles: {article_count:,}")
        console.print(f"  Total words: {total_words:,}")
        console.print(f"  Avg words/article: {total_words // max(article_count, 1):,}")


if __name__ == "__main__":
    main()
