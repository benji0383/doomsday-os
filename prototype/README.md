# Doomsday OS - Vertical Slice Prototype

This prototype validates the core AI pipeline before building OS infrastructure.

**Goal:** Prove that ZIM → Embeddings → Hybrid Search → Re-rank → LLM works reliably.

## Quick Start

### 1. Install Dependencies

```bash
cd prototype
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

### 2. Download a Test ZIM File

Get a small ZIM file for testing. Recommended options:

```bash
# Wikipedia Medicine (medical articles, ~2GB) - RECOMMENDED for testing
wget https://download.kiwix.org/zim/wikipedia/wikipedia_en_medicine_maxi_2024-01.zim

# OR Simple English Wikipedia (~1GB)
wget https://download.kiwix.org/zim/wikipedia/wikipedia_en_simple_all_maxi_2024-01.zim

# OR for quick testing, any small ZIM from: https://download.kiwix.org/zim/
```

### 3. Install Ollama and Pull a Model

```bash
# Install Ollama (https://ollama.ai)
curl -fsSL https://ollama.ai/install.sh | sh

# Pull a small model for testing
ollama pull phi3:mini

# Or a larger model for better quality
ollama pull llama3.2:3b
ollama pull mistral:7b
```

### 4. Run the Ingestion Pipeline

```bash
# Full ingestion (may take 30-60 min for large ZIMs)
python ingest.py wikipedia_en_medicine_maxi_2024-01.zim

# Quick test with limited articles
python ingest.py wikipedia_en_medicine_maxi_2024-01.zim --max-articles 100
```

### 5. Test Hybrid Search

```bash
# Interactive search
python search_test.py

# Single query
python search_test.py --query "amoxicillin dosage"

# Compare vector vs BM25 vs hybrid
python search_test.py --compare --query "treating dehydration"
```

### 6. Test RAG Queries

```bash
# Interactive RAG
python rag_query.py

# Single query
python rag_query.py --query "What is the recommended dosage of amoxicillin?"

# Benchmark mode
python rag_query.py --benchmark

# Use different model
python rag_query.py --model mistral:7b
```

## Pipeline Components

### `zim_extractor.py`
Extracts article text from ZIM files using libzim. Streams articles without extracting to disk.

```python
from zim_extractor import ZimExtractor

with ZimExtractor("path/to/file.zim") as zim:
    for article in zim.iter_articles():
        print(article.title, article.word_count)
```

### `chunker.py`
Token-based text chunking with overlap. Uses tiktoken for accurate token counting.

- Default: 512 tokens per chunk, 64 token overlap
- Respects paragraph boundaries when possible
- Filters chunks below 100 tokens

```python
from chunker import TextChunker

chunker = TextChunker(chunk_size=512, chunk_overlap=64)
for chunk in chunker.chunk_text(text, source_title="Amoxicillin"):
    print(chunk.text, chunk.token_count)
```

### `ingest.py`
Full ingestion pipeline: ZIM → Text → Chunks → Embeddings → LanceDB

- Uses `nomic-embed-text-v1.5` (768 dimensions)
- Auto-detects GPU (CUDA/MPS) for faster embedding
- Creates FTS index for BM25 search

### `search_test.py`
Hybrid search combining vector similarity and BM25 full-text search.

Pipeline:
1. Vector search → top 15 results (semantic similarity)
2. BM25 search → top 15 results (exact term matching)
3. RRF merge → balanced fusion
4. Cross-encoder re-rank → top 5 final results

### `rag_query.py`
Full RAG query engine with Ollama integration.

- Streams responses in real-time
- Includes source citations
- Measures timing for each stage

### `tool_calling_test.py`
Tests structured output for LLM tool calling (VS-014).

- Supports `instructor` library for Pydantic-validated output
- Falls back to Ollama JSON mode
- Includes regex fallback for malformed responses

```bash
# Run automated tests
python tool_calling_test.py --test

# Interactive mode
python tool_calling_test.py

# Single query
python tool_calling_test.py --query "What is amoxicillin?"
```

### `ai_tools_mode.py`
"AI without RAG" mode using tool calling as primary retrieval (VS-015).

- Agentic loop (LLM can call multiple tools)
- No pre-computed embeddings required
- Compares tool-assisted vs direct LLM answers

```bash
# Interactive mode
python ai_tools_mode.py

# Run benchmark
python ai_tools_mode.py --benchmark

# Compare with direct LLM
python ai_tools_mode.py --compare "What is the dosage for ibuprofen?"
```

## Success Criteria (from TASKS.md)

- [x] Ingestion completes in reasonable time (<1 hour for test ZIM)
- [x] Query responses are relevant and grounded in source material
- [x] Re-ranking completes in <2 seconds on target CPU
- [x] Hybrid search finds exact medical terms that pure vector misses
- [x] Full query latency (retrieval + LLM) under 30 seconds
- [x] Tool calling successfully retrieves Kiwix articles via LLM

## Test Queries

Use these queries to validate the pipeline:

**Medical (exact term matching is critical):**
- "Amoxicillin dosage for adults"
- "Ibuprofen vs acetaminophen"
- "Symptoms of appendicitis"

**Procedural:**
- "How to treat a deep wound"
- "CPR steps for adults"
- "How to set a broken bone"

**Survival:**
- "How to purify water in wilderness"
- "Building shelter in cold weather"
- "Identifying edible plants"

## Troubleshooting

### libzim not found
```bash
# Fedora/RHEL
sudo dnf install libzim-devel

# Ubuntu/Debian
sudo apt install libzim-dev

# macOS
brew install libzim
```

### ONNX Runtime GPU not detected
```bash
# For CUDA support
pip install onnxruntime-gpu

# Verify
python -c "import onnxruntime; print(onnxruntime.get_available_providers())"
```

### Ollama connection refused
```bash
# Start Ollama server
ollama serve

# Or run in background
ollama serve &
```

### Out of memory during ingestion
- Use `--max-articles` to limit processing
- Reduce `BATCH_SIZE` in `ingest.py` (default: 64)
- Close other applications

## Next Steps

**Vertical Slice Status: COMPLETED ✅**

All VS-* tasks have been validated. The prototype demonstrates:
1. ZIM extraction and text processing
2. Token-based chunking with overlap
3. Embedding generation (GPU-accelerated when available)
4. Hybrid search (vector + BM25 + re-ranking)
5. RAG query pipeline with Ollama
6. Tool calling for structured Kiwix access
7. "AI without RAG" mode using tools as primary retrieval

Proceed to Phase 1: Foundation to build the proper CLI/TUI structure.
