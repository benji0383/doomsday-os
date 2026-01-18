"""
RAG Query Test Script
Full RAG pipeline: Query → Hybrid Search → Re-rank → LLM → Response

This validates VS-008, VS-009, VS-011 from the vertical slice tasks.
"""

import time
import sys
from pathlib import Path
from typing import Optional, Iterator

import ollama
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.live import Live
from rich.spinner import Spinner
from rich.table import Table

from search_test import HybridSearcher

console = Console()

# Configuration
DEFAULT_MODEL = "phi3:mini"  # Small model for testing, change as needed
CONTEXT_WINDOW = 4096
MAX_CONTEXT_TOKENS = 2000  # Leave room for response


class RAGQueryEngine:
    """
    RAG query engine combining hybrid search with LLM generation.
    
    Pipeline:
    1. Hybrid search (vector + BM25) with re-ranking
    2. Build context from top chunks
    3. Generate response with Ollama
    4. Stream response with source citations
    """
    
    def __init__(
        self,
        db_path: str | Path,
        model: str = DEFAULT_MODEL,
    ):
        self.searcher = HybridSearcher(db_path=db_path)
        self.model = model
        
        # System prompt for grounded responses
        self.system_prompt = """You are a survival knowledge assistant. Your purpose is to provide accurate, helpful information from the knowledge base provided to you.

IMPORTANT RULES:
1. ONLY use information from the provided context to answer questions
2. If the context doesn't contain relevant information, say "I don't have information about that in my knowledge base"
3. Always cite your sources by mentioning the article title
4. Be concise but complete - lives may depend on accuracy
5. For medical information, always recommend consulting a professional when possible
6. If multiple sources conflict, mention the discrepancy

Format your response clearly with:
- Direct answer first
- Supporting details from sources
- Source citations at the end"""

    def _check_ollama(self) -> bool:
        """Check if Ollama is running and model is available."""
        try:
            models = ollama.list()
            model_names = [m['name'] for m in models.get('models', [])]
            
            # Check for exact match or partial match
            for name in model_names:
                if self.model in name or name.startswith(self.model.split(':')[0]):
                    console.print(f"[green]✓ Ollama model available: {name}[/green]")
                    return True
            
            console.print(f"[yellow]Model '{self.model}' not found. Available models:[/yellow]")
            for name in model_names:
                console.print(f"  • {name}")
            console.print(f"\n[dim]Pull with: ollama pull {self.model}[/dim]")
            return False
            
        except Exception as e:
            console.print(f"[red]Error connecting to Ollama: {e}[/red]")
            console.print("[dim]Make sure Ollama is running: ollama serve[/dim]")
            return False
    
    def _build_context(self, search_results: list[dict]) -> str:
        """Build context string from search results."""
        context_parts = []
        
        for i, result in enumerate(search_results, 1):
            title = result.get("title", "Unknown")
            source = result.get("source_zim", "unknown")
            text = result["text"]
            
            context_parts.append(f"[Source {i}: {title} ({source})]\n{text}")
        
        return "\n\n---\n\n".join(context_parts)
    
    def _build_prompt(self, query: str, context: str) -> str:
        """Build the full prompt for the LLM."""
        return f"""Based on the following knowledge base excerpts, answer the user's question.

KNOWLEDGE BASE:
{context}

USER QUESTION: {query}

Provide a helpful, accurate answer based ONLY on the information above. Cite sources."""
    
    def query(
        self,
        question: str,
        stream: bool = True,
        show_sources: bool = True,
    ) -> str:
        """
        Execute a RAG query.
        
        Args:
            question: User's question
            stream: Whether to stream the response
            show_sources: Whether to display source chunks
            
        Returns:
            The generated response
        """
        total_start = time.time()
        
        # Check Ollama
        if not self._check_ollama():
            return "Error: Ollama not available"
        
        console.print(f"\n[bold cyan]Question:[/bold cyan] {question}\n")
        
        # 1. Retrieve relevant chunks
        console.print("[dim]Searching knowledge base...[/dim]")
        search_start = time.time()
        search_results = self.searcher.hybrid_search(question, use_reranking=True)
        search_time = time.time() - search_start
        
        if not search_results:
            console.print("[yellow]No relevant information found in knowledge base.[/yellow]")
            return "I couldn't find relevant information in my knowledge base for that question."
        
        console.print(f"[dim]Found {len(search_results)} relevant chunks in {search_time:.2f}s[/dim]")
        
        # Show sources if requested
        if show_sources:
            console.print("\n[bold]Sources:[/bold]")
            for i, result in enumerate(search_results, 1):
                title = result.get("title", "Unknown")[:50]
                search_type = result.get("_search_type", "?")
                console.print(f"  {i}. {title} [dim]({search_type})[/dim]")
            console.print()
        
        # 2. Build context
        context = self._build_context(search_results)
        prompt = self._build_prompt(question, context)
        
        # 3. Generate response
        console.print("[bold]Answer:[/bold]\n")
        
        llm_start = time.time()
        
        if stream:
            response_text = self._stream_response(prompt)
        else:
            response_text = self._generate_response(prompt)
            console.print(Markdown(response_text))
        
        llm_time = time.time() - llm_start
        total_time = time.time() - total_start
        
        # Print timing stats
        console.print(f"\n[dim]─── Timing ───[/dim]")
        console.print(f"[dim]  Search + Rerank: {search_time:.2f}s[/dim]")
        console.print(f"[dim]  LLM Generation:  {llm_time:.2f}s[/dim]")
        console.print(f"[dim]  Total:           {total_time:.2f}s[/dim]")
        
        return response_text
    
    def _generate_response(self, prompt: str) -> str:
        """Generate response without streaming."""
        response = ollama.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
        )
        return response["message"]["content"]
    
    def _stream_response(self, prompt: str) -> str:
        """Generate response with streaming output."""
        response_text = ""
        
        stream = ollama.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
            stream=True,
        )
        
        for chunk in stream:
            content = chunk["message"]["content"]
            response_text += content
            console.print(content, end="", highlight=False)
        
        console.print()  # Final newline
        return response_text


def run_benchmark(engine: RAGQueryEngine, queries: list[str]):
    """Run benchmark on multiple queries."""
    console.print("\n[bold]═══ RAG Benchmark ═══[/bold]\n")
    
    results = []
    
    for query in queries:
        console.print(f"\n[cyan]Query:[/cyan] {query}")
        
        start = time.time()
        response = engine.query(query, stream=False, show_sources=False)
        elapsed = time.time() - start
        
        results.append({
            "query": query,
            "time": elapsed,
            "response_length": len(response),
        })
        
        console.print(f"[dim]Time: {elapsed:.2f}s, Response: {len(response)} chars[/dim]")
    
    # Summary table
    console.print("\n[bold]Benchmark Summary[/bold]")
    table = Table(show_header=True)
    table.add_column("Query", width=40)
    table.add_column("Time (s)", justify="right")
    table.add_column("Response", justify="right")
    
    total_time = 0
    for r in results:
        table.add_row(
            r["query"][:40],
            f"{r['time']:.2f}",
            f"{r['response_length']}",
        )
        total_time += r["time"]
    
    table.add_row("─" * 40, "─" * 8, "─" * 8, style="dim")
    table.add_row("Average", f"{total_time/len(results):.2f}", "", style="bold")
    
    console.print(table)


def main():
    """Interactive RAG query interface."""
    import argparse
    
    parser = argparse.ArgumentParser(description="RAG Query Test")
    parser.add_argument("--db-path", default="./doomsday_vectors", help="Vector database path")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Ollama model name")
    parser.add_argument("--query", help="Single query to run")
    parser.add_argument("--benchmark", action="store_true", help="Run benchmark queries")
    parser.add_argument("--no-stream", action="store_true", help="Disable streaming")
    
    args = parser.parse_args()
    
    engine = RAGQueryEngine(db_path=args.db_path, model=args.model)
    
    if args.benchmark:
        benchmark_queries = [
            "What is the dosage of amoxicillin for adults?",
            "How do I treat a severe burn?",
            "What are the symptoms of dehydration?",
            "How to purify water without modern equipment?",
            "How do I perform CPR?",
        ]
        run_benchmark(engine, benchmark_queries)
        return
    
    if args.query:
        engine.query(args.query, stream=not args.no_stream)
        return
    
    # Interactive mode
    console.print(Panel.fit(
        "[bold]Doomsday OS - RAG Query Test[/bold]\n\n"
        f"Model: {args.model}\n"
        f"Database: {args.db_path}\n\n"
        "Type your questions, or 'quit' to exit.\n"
        "Use 'benchmark' to run test queries.",
        title="🧠 RAG Engine",
        border_style="cyan",
    ))
    
    while True:
        try:
            query = console.input("\n[bold green]Ask>[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/dim]")
            break
        
        if not query:
            continue
        if query.lower() == "quit":
            break
        if query.lower() == "benchmark":
            benchmark_queries = [
                "What is the dosage of amoxicillin for adults?",
                "How do I treat a severe burn?",
                "What are the symptoms of dehydration?",
            ]
            run_benchmark(engine, benchmark_queries)
            continue
        
        engine.query(query, stream=not args.no_stream)


if __name__ == "__main__":
    main()
