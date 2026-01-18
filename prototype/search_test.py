"""
Hybrid Search Test Script
Tests vector search + BM25 full-text search + cross-encoder re-ranking.

This validates VS-006, VS-007, VS-010 from the vertical slice tasks.
"""

import time
from pathlib import Path
from typing import Optional

import lancedb
from fastembed import TextEmbedding
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

# Configuration
EMBEDDING_MODEL = "nomic-ai/nomic-embed-text-v1.5"
RERANKER_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"  # Cross-encoder for re-ranking

# Search parameters
VECTOR_K = 15  # Vector search top-k
BM25_K = 15    # BM25 search top-k
RERANK_TOP = 5 # Final results after re-ranking


class HybridSearcher:
    """
    Hybrid search combining vector similarity and BM25 full-text search.
    
    Pipeline:
    1. Vector search (semantic similarity) → top 15
    2. BM25 search (exact term matching) → top 15
    3. Merge results with RRF (Reciprocal Rank Fusion)
    4. Re-rank with cross-encoder → top 5
    """
    
    def __init__(self, db_path: str | Path, table_name: str = "knowledge"):
        self.db_path = Path(db_path)
        self.table_name = table_name
        
        self.embedder: Optional[TextEmbedding] = None
        self.reranker = None
        self.db = None
        self.table = None
        
    def _init_embedder(self):
        """Initialize embedding model for query encoding."""
        if self.embedder is None:
            console.print(f"[dim]Loading embedding model...[/dim]")
            self.embedder = TextEmbedding(model_name=EMBEDDING_MODEL)
            
    def _init_reranker(self):
        """Initialize cross-encoder for re-ranking."""
        if self.reranker is None:
            console.print(f"[dim]Loading re-ranker model...[/dim]")
            try:
                from fastembed import TextEmbedding
                from fastembed.rerank.cross_encoder import TextCrossEncoder
                self.reranker = TextCrossEncoder(model_name=RERANKER_MODEL)
            except Exception as e:
                console.print(f"[yellow]Warning: Could not load re-ranker: {e}[/yellow]")
                console.print("[yellow]  Continuing without re-ranking[/yellow]")
                self.reranker = None
                
    def _init_database(self):
        """Connect to the vector database."""
        if self.db is None:
            self.db = lancedb.connect(str(self.db_path))
            self.table = self.db.open_table(self.table_name)
            console.print(f"[dim]Connected to database: {self.table.count_rows()} chunks[/dim]")
            
    def embed_query(self, query: str) -> list[float]:
        """Embed a search query."""
        self._init_embedder()
        embeddings = list(self.embedder.embed([query]))
        return embeddings[0].tolist()
    
    def vector_search(self, query: str, k: int = VECTOR_K) -> list[dict]:
        """Perform vector similarity search."""
        self._init_database()
        
        query_embedding = self.embed_query(query)
        
        results = (
            self.table
            .search(query_embedding)
            .limit(k)
            .to_list()
        )
        
        # Add search type marker
        for r in results:
            r["_search_type"] = "vector"
            
        return results
    
    def bm25_search(self, query: str, k: int = BM25_K) -> list[dict]:
        """Perform BM25 full-text search."""
        self._init_database()
        
        try:
            results = (
                self.table
                .search(query, query_type="fts")
                .limit(k)
                .to_list()
            )
            
            for r in results:
                r["_search_type"] = "bm25"
                
            return results
            
        except Exception as e:
            console.print(f"[yellow]BM25 search failed: {e}[/yellow]")
            return []
    
    def _reciprocal_rank_fusion(
        self,
        vector_results: list[dict],
        bm25_results: list[dict],
        k: int = 60,  # RRF constant
    ) -> list[dict]:
        """
        Merge results using Reciprocal Rank Fusion.
        
        RRF score = Σ 1/(k + rank_i) for each result list
        This gives a balanced fusion that doesn't require score normalization.
        """
        # Score each unique document
        doc_scores: dict[str, float] = {}
        doc_data: dict[str, dict] = {}
        
        # Process vector results
        for rank, result in enumerate(vector_results):
            doc_id = f"{result['source_zim']}:{result['path']}:{result['chunk_index']}"
            score = 1.0 / (k + rank + 1)
            doc_scores[doc_id] = doc_scores.get(doc_id, 0) + score
            doc_data[doc_id] = result
            
        # Process BM25 results
        for rank, result in enumerate(bm25_results):
            doc_id = f"{result['source_zim']}:{result['path']}:{result['chunk_index']}"
            score = 1.0 / (k + rank + 1)
            doc_scores[doc_id] = doc_scores.get(doc_id, 0) + score
            if doc_id not in doc_data:
                doc_data[doc_id] = result
            else:
                # Mark as found by both
                doc_data[doc_id]["_search_type"] = "both"
                
        # Sort by fused score
        sorted_docs = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)
        
        results = []
        for doc_id, score in sorted_docs:
            doc = doc_data[doc_id].copy()
            doc["_rrf_score"] = score
            results.append(doc)
            
        return results
    
    def rerank(self, query: str, documents: list[dict], top_k: int = RERANK_TOP) -> list[dict]:
        """Re-rank documents using cross-encoder."""
        self._init_reranker()
        
        if self.reranker is None or len(documents) == 0:
            return documents[:top_k]
        
        texts = [doc["text"] for doc in documents]
        
        start = time.time()
        
        # Cross-encoder scoring
        scores = list(self.reranker.rerank(query, texts, top_k=len(texts)))
        
        elapsed = time.time() - start
        console.print(f"[dim]Re-ranking took {elapsed:.2f}s for {len(texts)} chunks[/dim]")
        
        # Sort by re-ranker score
        reranked = []
        for score_obj in scores:
            idx = score_obj["index"]
            doc = documents[idx].copy()
            doc["_rerank_score"] = score_obj["score"]
            reranked.append(doc)
            
        # Sort by score descending and take top_k
        reranked.sort(key=lambda x: x["_rerank_score"], reverse=True)
        return reranked[:top_k]
    
    def hybrid_search(
        self,
        query: str,
        use_reranking: bool = True,
    ) -> list[dict]:
        """
        Full hybrid search pipeline.
        
        1. Vector search → top 15
        2. BM25 search → top 15  
        3. RRF merge → combined ranking
        4. Cross-encoder re-rank → top 5
        """
        console.print(f"\n[bold cyan]Query:[/bold cyan] {query}\n")
        
        # Vector search
        start = time.time()
        vector_results = self.vector_search(query, k=VECTOR_K)
        vector_time = time.time() - start
        console.print(f"[dim]Vector search: {len(vector_results)} results in {vector_time:.3f}s[/dim]")
        
        # BM25 search
        start = time.time()
        bm25_results = self.bm25_search(query, k=BM25_K)
        bm25_time = time.time() - start
        console.print(f"[dim]BM25 search: {len(bm25_results)} results in {bm25_time:.3f}s[/dim]")
        
        # Merge with RRF
        merged = self._reciprocal_rank_fusion(vector_results, bm25_results)
        console.print(f"[dim]RRF merged: {len(merged)} unique results[/dim]")
        
        # Re-rank
        if use_reranking and len(merged) > 0:
            # Take top candidates for re-ranking (limit for speed)
            candidates = merged[:20]
            final_results = self.rerank(query, candidates, top_k=RERANK_TOP)
        else:
            final_results = merged[:RERANK_TOP]
            
        return final_results


def display_results(results: list[dict], show_text: bool = True):
    """Pretty-print search results."""
    table = Table(title="Search Results", show_header=True, show_lines=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("Title", style="cyan", width=30)
    table.add_column("Source", style="green", width=15)
    table.add_column("Found By", style="yellow", width=10)
    table.add_column("Score", style="magenta", width=8)
    
    for i, result in enumerate(results, 1):
        search_type = result.get("_search_type", "?")
        score = result.get("_rerank_score", result.get("_rrf_score", 0))
        
        table.add_row(
            str(i),
            result.get("title", "?")[:30],
            result.get("source_zim", "?"),
            search_type,
            f"{score:.4f}",
        )
    
    console.print(table)
    
    if show_text:
        console.print("\n[bold]Result Details:[/bold]\n")
        for i, result in enumerate(results, 1):
            text_preview = result["text"][:500] + "..." if len(result["text"]) > 500 else result["text"]
            console.print(Panel(
                text_preview,
                title=f"[{i}] {result.get('title', 'Unknown')}",
                subtitle=f"[dim]{result.get('source_zim', '')} / {result.get('path', '')}[/dim]",
                border_style="blue",
            ))


def compare_search_methods(searcher: HybridSearcher, query: str):
    """Compare vector-only, BM25-only, and hybrid search."""
    console.print(f"\n[bold]═══ Search Method Comparison ═══[/bold]\n")
    console.print(f"Query: [cyan]{query}[/cyan]\n")
    
    # Vector only
    console.print("[bold yellow]1. Vector Search Only[/bold yellow]")
    vector_results = searcher.vector_search(query, k=5)
    for i, r in enumerate(vector_results, 1):
        console.print(f"  {i}. {r['title'][:50]}")
    
    # BM25 only
    console.print("\n[bold yellow]2. BM25 Search Only[/bold yellow]")
    bm25_results = searcher.bm25_search(query, k=5)
    for i, r in enumerate(bm25_results, 1):
        console.print(f"  {i}. {r['title'][:50]}")
    
    # Hybrid
    console.print("\n[bold yellow]3. Hybrid Search (Vector + BM25 + Re-rank)[/bold yellow]")
    hybrid_results = searcher.hybrid_search(query, use_reranking=True)
    for i, r in enumerate(hybrid_results, 1):
        search_type = r.get("_search_type", "?")
        console.print(f"  {i}. {r['title'][:50]} [dim]({search_type})[/dim]")


def main():
    """Interactive search testing."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Test hybrid search")
    parser.add_argument("--db-path", default="./doomsday_vectors", help="Vector database path")
    parser.add_argument("--query", help="Single query to run")
    parser.add_argument("--compare", action="store_true", help="Compare search methods")
    parser.add_argument("--no-rerank", action="store_true", help="Disable re-ranking")
    
    args = parser.parse_args()
    
    searcher = HybridSearcher(db_path=args.db_path)
    
    if args.query:
        if args.compare:
            compare_search_methods(searcher, args.query)
        else:
            results = searcher.hybrid_search(args.query, use_reranking=not args.no_rerank)
            display_results(results)
    else:
        # Interactive mode
        console.print("[bold]Hybrid Search Test[/bold]")
        console.print("Enter queries to search, 'compare <query>' to compare methods, or 'quit' to exit.\n")
        
        # Test queries from the spec
        test_queries = [
            "Amoxicillin dosage for adults",
            "How to purify water in the wilderness",
            "Treating a deep wound",
            "Symptoms of dehydration",
            "Building a shelter in cold weather",
        ]
        
        console.print("[dim]Suggested test queries:[/dim]")
        for q in test_queries:
            console.print(f"  • {q}")
        console.print()
        
        while True:
            try:
                query = console.input("[bold cyan]Search>[/bold cyan] ").strip()
            except (EOFError, KeyboardInterrupt):
                break
                
            if not query:
                continue
            if query.lower() == "quit":
                break
                
            if query.lower().startswith("compare "):
                compare_search_methods(searcher, query[8:])
            else:
                results = searcher.hybrid_search(query, use_reranking=not args.no_rerank)
                display_results(results)


if __name__ == "__main__":
    main()
