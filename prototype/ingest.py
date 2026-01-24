"""
Ingestion Pipeline
Full pipeline: ZIM → Text → Chunks → Embeddings → LanceDB (with FTS)

This is the main ingestion script that validates the vertical slice.
"""

import sys
import time
from pathlib import Path
from typing import Optional
from dataclasses import asdict

import lancedb
import pyarrow as pa
from fastembed import TextEmbedding
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn
from rich.table import Table

from zim_extractor import ZimExtractor
from chunker import TextChunker, Chunk

console = Console()

# Configuration
EMBEDDING_MODEL = "nomic-ai/nomic-embed-text-v1.5"
EMBEDDING_DIM = 768  # nomic-embed-text-v1.5 dimension
CHUNK_SIZE = 512
CHUNK_OVERLAP = 64
MIN_CHUNK_SIZE = 100
BATCH_SIZE = 4  # Embedding batch size (small for 8GB VRAM)


class IngestPipeline:
    """
    Full ingestion pipeline from ZIM to vector database.
    
    Processes ZIM files in a streaming fashion to minimize memory usage.
    Uses GPU acceleration for embeddings when available.
    """
    
    def __init__(
        self,
        db_path: str | Path = "./doomsday_vectors",
        table_name: str = "knowledge",
    ):
        self.db_path = Path(db_path)
        self.table_name = table_name
        
        self.chunker = TextChunker(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            min_chunk_size=MIN_CHUNK_SIZE,
        )
        
        self.embedder: Optional[TextEmbedding] = None
        self.db: Optional[lancedb.DBConnection] = None
        self.table = None
        
        # Stats
        self.stats = {
            "articles_processed": 0,
            "chunks_created": 0,
            "embeddings_generated": 0,
            "total_tokens": 0,
        }
        
    def _init_embedder(self):
        """Initialize the embedding model."""
        console.print(f"\n[cyan]Loading embedding model: {EMBEDDING_MODEL}[/cyan]")
        start = time.time()
        
        # Determine best available provider for ONNX runtime
        providers = ["CPUExecutionProvider"]
        gpu_status = "Using CPU"
        try:
            import onnxruntime as ort
            available = ort.get_available_providers()
            if "CUDAExecutionProvider" in available:
                providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
                gpu_status = "CUDA enabled"
            elif "CoreMLExecutionProvider" in available:
                providers = ["CoreMLExecutionProvider", "CPUExecutionProvider"]
                gpu_status = "CoreML (Apple) enabled"
        except ImportError:
            pass
        
        self.embedder = TextEmbedding(
            model_name=EMBEDDING_MODEL,
            providers=providers,
        )
        
        elapsed = time.time() - start
        console.print(f"[green]✓ Model loaded in {elapsed:.2f}s[/green]")
        console.print(f"[{'green' if 'enabled' in gpu_status else 'yellow'}]  {gpu_status}[/{'green' if 'enabled' in gpu_status else 'yellow'}]")
            
    def _init_database(self):
        """Initialize LanceDB with FTS support."""
        console.print(f"\n[cyan]Initializing vector database at {self.db_path}[/cyan]")
        
        self.db = lancedb.connect(str(self.db_path))
        
        # Check if table exists
        if self.table_name in self.db.list_tables():
            console.print(f"[yellow]Table '{self.table_name}' exists. Appending data.[/yellow]")
            self.table = self.db.open_table(self.table_name)
        else:
            console.print(f"[dim]Creating new table '{self.table_name}'[/dim]")
            # Will create table on first insert
            self.table = None
            
    def _create_table_with_fts(self, first_batch: list[dict]):
        """Create the table with first batch and enable FTS."""
        self.table = self.db.create_table(
            self.table_name,
            data=first_batch,
            mode="overwrite",
        )
        
        # Create Full-Text Search index on text field
        console.print("[dim]Creating FTS index (Tantivy)...[/dim]")
        try:
            self.table.create_fts_index("text", replace=True)
            console.print("[green]✓ FTS index created[/green]")
        except Exception as e:
            console.print(f"[yellow]Warning: FTS index creation failed: {e}[/yellow]")
            console.print("[yellow]  BM25 search will not be available[/yellow]")
            
    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a batch of texts."""
        if self.embedder is None:
            raise RuntimeError("Embedder not initialized")
        
        # fastembed returns a generator, convert to list
        # Use small batch_size for GPU memory efficiency
        # Process in sub-batches to avoid VRAM exhaustion
        all_embeddings = []
        for i in range(0, len(texts), BATCH_SIZE):
            sub_batch = texts[i:i + BATCH_SIZE]
            embeddings = list(self.embedder.embed(sub_batch, batch_size=BATCH_SIZE))
            all_embeddings.extend([emb.tolist() for emb in embeddings])
        return all_embeddings
    
    def _chunks_to_records(
        self,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> list[dict]:
        """Convert chunks and embeddings to database records."""
        records = []
        for chunk, embedding in zip(chunks, embeddings):
            record = {
                "text": chunk.text,
                "vector": embedding,
                "title": chunk.source_title,
                "path": chunk.source_path,
                "source_zim": chunk.source_zim,
                "chunk_index": chunk.chunk_index,
                "token_count": chunk.token_count,
            }
            records.append(record)
        return records
    
    def ingest_zim(self, zim_path: str | Path, max_articles: Optional[int] = None):
        """
        Ingest a ZIM file into the vector database.
        
        Args:
            zim_path: Path to the ZIM file
            max_articles: Maximum articles to process (for testing)
        """
        zim_path = Path(zim_path)
        
        console.print(f"\n[bold cyan]═══ Ingesting: {zim_path.name} ═══[/bold cyan]\n")
        
        # Initialize components
        self._init_embedder()
        self._init_database()
        
        start_time = time.time()
        
        # Process ZIM file
        with ZimExtractor(zim_path) as extractor:
            total_articles = min(extractor.article_count, max_articles or float('inf'))
            
            chunk_batch: list[Chunk] = []
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                TimeElapsedColumn(),
                console=console,
            ) as progress:
                
                article_task = progress.add_task(
                    "[cyan]Processing articles...",
                    total=total_articles if max_articles else None,
                )
                
                for i, article in enumerate(extractor.iter_articles(show_progress=False)):
                    if max_articles and i >= max_articles:
                        break
                    
                    # Chunk the article
                    for chunk in self.chunker.chunk_text(
                        article.text,
                        source_title=article.title,
                        source_path=article.path,
                        source_zim=article.source_zim,
                    ):
                        chunk_batch.append(chunk)
                        self.stats["chunks_created"] += 1
                        self.stats["total_tokens"] += chunk.token_count
                        
                        # Process batch when full
                        if len(chunk_batch) >= BATCH_SIZE:
                            self._process_chunk_batch(chunk_batch)
                            chunk_batch = []
                    
                    self.stats["articles_processed"] += 1
                    progress.update(article_task, advance=1)
                    progress.update(
                        article_task,
                        description=f"[cyan]Processing... ({self.stats['chunks_created']} chunks)",
                    )
                
                # Process remaining chunks
                if chunk_batch:
                    self._process_chunk_batch(chunk_batch)
        
        elapsed = time.time() - start_time
        
        # Print stats
        self._print_stats(elapsed)
        
    def _process_chunk_batch(self, chunks: list[Chunk]):
        """Process a batch of chunks: embed and store."""
        texts = [c.text for c in chunks]
        
        # Generate embeddings
        embeddings = self._embed_batch(texts)
        self.stats["embeddings_generated"] += len(embeddings)
        
        # Create records
        records = self._chunks_to_records(chunks, embeddings)
        
        # Store in database
        if self.table is None:
            self._create_table_with_fts(records)
        else:
            self.table.add(records)
            
    def _print_stats(self, elapsed: float):
        """Print ingestion statistics."""
        console.print("\n")
        
        table = Table(title="Ingestion Statistics", show_header=True)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green", justify="right")
        
        table.add_row("Articles processed", f"{self.stats['articles_processed']:,}")
        table.add_row("Chunks created", f"{self.stats['chunks_created']:,}")
        table.add_row("Embeddings generated", f"{self.stats['embeddings_generated']:,}")
        table.add_row("Total tokens", f"{self.stats['total_tokens']:,}")
        table.add_row("Time elapsed", f"{elapsed:.2f}s")
        table.add_row("Chunks/second", f"{self.stats['chunks_created'] / elapsed:.1f}")
        
        # Database stats
        if self.table is not None:
            row_count = self.table.count_rows()
            table.add_row("Database rows", f"{row_count:,}")
        
        console.print(table)
        
        # Estimate vector store size
        # 768 dims * 4 bytes (float32) * num_vectors + metadata overhead
        estimated_size_mb = (EMBEDDING_DIM * 4 * self.stats['embeddings_generated']) / (1024 * 1024)
        console.print(f"\n[dim]Estimated vector data: {estimated_size_mb:.1f} MB[/dim]")


def main():
    """Run the ingestion pipeline."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Ingest ZIM files into vector database")
    parser.add_argument("zim_path", help="Path to ZIM file")
    parser.add_argument("--db-path", default="./doomsday_vectors", help="Vector database path")
    parser.add_argument("--max-articles", type=int, help="Max articles to process (for testing)")
    
    args = parser.parse_args()
    
    pipeline = IngestPipeline(db_path=args.db_path)
    pipeline.ingest_zim(args.zim_path, max_articles=args.max_articles)
    
    console.print("\n[bold green]✓ Ingestion complete![/bold green]")
    console.print(f"[dim]Database saved to: {args.db_path}[/dim]")


if __name__ == "__main__":
    main()
