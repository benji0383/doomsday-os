# Doomsday OS — Project Tasks

> **Created:** January 18, 2026  
> **Status:** Planning Phase  
> **Stack:** Python

---

## Project Structure

```
doomsday-os/
├── src/
│   └── doomsday/                 # Main Python package
│       ├── __init__.py
│       ├── __main__.py           # Entry point
│       ├── cli/                  # CLI commands (Typer)
│       │   ├── __init__.py
│       │   ├── main.py           # Main CLI app
│       │   ├── init.py
│       │   ├── profile.py
│       │   ├── catalog.py
│       │   ├── download.py
│       │   ├── ingest.py
│       │   ├── build.py
│       │   └── verify.py
│       ├── tui/                  # TUI interface (Textual)
│       │   ├── __init__.py
│       │   ├── app.py            # Main TUI application
│       │   ├── screens/
│       │   │   ├── __init__.py
│       │   │   ├── home.py
│       │   │   ├── profile.py
│       │   │   ├── catalog.py
│       │   │   ├── download.py
│       │   │   ├── ingest.py
│       │   │   └── build.py
│       │   ├── widgets/
│       │   │   ├── __init__.py
│       │   │   ├── progress.py
│       │   │   ├── module_list.py
│       │   │   └── status_bar.py
│       │   ├── styles/
│       │   │   └── app.tcss      # Textual CSS
│       │   └── bindings.py       # Vim-like keybindings
│       ├── config/               # Configuration handling
│       │   ├── __init__.py
│       │   ├── schema.py         # Pydantic models
│       │   └── loader.py
│       ├── profiler/             # Hardware profiling
│       │   ├── __init__.py
│       │   ├── detect.py
│       │   └── recommend.py
│       ├── catalog/              # Knowledge module catalog
│       │   ├── __init__.py
│       │   └── modules.py
│       ├── download/             # Download manager
│       │   ├── __init__.py
│       │   ├── client.py         # httpx async client
│       │   ├── resume.py
│       │   └── progress.py
│       ├── ingest/               # Ingestion engine
│       │   ├── __init__.py
│       │   ├── zim.py            # libzim wrapper
│       │   ├── chunker.py        # Text chunking
│       │   ├── embedder.py       # fastembed wrapper (GPU-aware)
│       │   ├── reranker.py       # Cross-encoder wrapper (ONNX)
│       │   └── vectordb.py       # LanceDB wrapper (vector + FTS)
│       ├── image/                # Image generation
│       │   ├── __init__.py
│       │   ├── assembler.py
│       │   └── bootable.py
│       └── utils/
│           ├── __init__.py
│           ├── hashing.py        # BLAKE3
│           └── logging.py
│
├── runtime/                      # Runtime environment
│   ├── os/                       # Base OS configuration
│   │   ├── mkosi/                # mkosi build config
│   │   │   ├── mkosi.conf
│   │   │   ├── mkosi.skeleton/
│   │   │   └── mkosi.extra/
│   │   ├── systemd/              # System services (native, no containers)
│   │   │   ├── ollama.service
│   │   │   ├── rag.service
│   │   │   ├── kiwix.service
│   │   │   ├── webui.service
│   │   │   ├── doomsday-tui.service
│   │   │   └── doomsday-init.service
│   │   ├── calamares/            # Installer config
│   │   │   └── settings.conf
│   │   ├── sysusers.d/
│   │   └── zram-generator.conf   # Memory compression config
│   │
│   ├── services/                 # Service implementations (bundled Python)
│   │   ├── rag/                  # RAG service
│   │   │   ├── pyproject.toml
│   │   │   └── src/
│   │   │       ├── main.py
│   │   │       ├── embedder.py
│   │   │       ├── reranker.py   # Cross-encoder re-ranking
│   │   │       ├── retriever.py  # Hybrid search (vector + BM25)
│   │   │       ├── llm.py
│   │   │       ├── tools.py      # Optional Kiwix tool definitions
│   │   │       └── api.py
│   │   │
│   │   ├── init/                 # First-boot TUI (doomsday-init)
│   │   │   ├── pyproject.toml
│   │   │   └── src/
│   │   │       ├── app.py        # Main init TUI application
│   │   │       ├── checks.py     # Service health checks
│   │   │       └── styles/       # Cyberpunk theme CSS
│   │   │
│   │   ├── tui/                  # Runtime TUI client
│   │   │   ├── pyproject.toml
│   │   │   └── src/
│   │   │       ├── app.py
│   │   │       ├── screens/
│   │   │       ├── widgets/
│   │   │       └── styles/
│   │   │
│   │   └── webui/                # Web interface
│   │       ├── package.json
│   │       └── src/
│   │           ├── routes/
│   │           ├── lib/
│   │           └── app.html
│   │
│   └── desktop/                  # Desktop environment
│       ├── labwc/
│       │   ├── rc.xml
│       │   └── autostart
│       ├── waybar/
│       │   ├── config
│       │   └── style.css
│       └── firefox/
│           └── policies.json
│
├── prototype/                    # Vertical slice prototype
│   ├── ingest.py                 # ZIM → embeddings pipeline
│   ├── rag_query.py              # RAG query test
│   ├── search_test.py            # Hybrid search comparison
│   ├── zim_extractor.py          # ZIM extraction module
│   ├── chunker.py                # Text chunking module
│   ├── kiwix_test.py             # Kiwix API test
│   ├── tool_calling_test.py      # Structured output / tool calling test (VS-014)
│   ├── ai_tools_mode.py          # AI without RAG mode (VS-015)
│   ├── README.md
│   └── requirements.txt
│
├── data/                         # Data definitions
│   ├── catalog.toml              # Knowledge module catalog
│   ├── models.toml               # Model definitions
│   └── checksums/                # BLAKE3 checksums
│
├── scripts/                      # Utility scripts
│   ├── build-services.sh         # Build native service binaries
│   ├── create-iso.sh
│   └── verify-image.sh
│
├── docs/                         # Documentation
│   ├── user-guide.md
│   ├── building.md
│   └── architecture.md
│
├── tests/                        # Tests
│   ├── unit/
│   ├── integration/
│   └── e2e/
│
├── .github/                      # CI/CD
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
│
├── pyproject.toml                # Python project config
├── uv.lock                       # Dependency lock file
├── SPECS.md                      # Technical specification
├── TASKS.md                      # This file
├── README.md                     # Project overview
├── LICENSE                       # License file
└── .gitignore
```

---

## Task Categories

| Category | Description | Priority |
|----------|-------------|----------|
| 🧪 **Vertical Slice** | Prove the data pipeline first | P0 (IMMEDIATE) |
| 🏗️ **Infrastructure** | Project setup, CI/CD, tooling | P0 |
| 🔧 **Builder Core** | Python CLI/TUI foundation | P0 |
| 🖥️ **Builder TUI** | Textual interface for builder | P0 |
| 📥 **Builder Download** | Download management | P1 |
| 🧠 **Builder Ingest** | ZIM + embedding pipeline | P1 |
| 💿 **Builder Image** | ISO/IMG generation | P2 |
| 🐧 **Runtime OS** | Base OS configuration | P1 |
| 🔧 **Runtime Services** | Native systemd services | P1 |
| 🤖 **RAG Service** | FastAPI RAG service with Kiwix Tools | P1 |
| 🖥️ **Runtime TUI** | Textual client for runtime | P1 |
| 🌐 **Web UI** | SvelteKit frontend | P2 |
| 🖥️ **Desktop** | Wayland compositor setup | P2 |
| 📚 **Documentation** | User & developer docs | P3 |
| ✅ **Testing** | Unit, integration, E2E tests | P2 |

---

## Phase 0: Vertical Slice Prototype (Week 0-1) ✅ COMPLETED

> **Goal:** Validate the core AI loop before building any OS infrastructure. If this fails, the entire project fails.

### 🧪 Vertical Slice — Data Pipeline Validation

This is a standalone prototype to prove the concept works:

- [x] **VS-001**: Download `wikipedia-survival.zim` (or similar small ZIM)
- [x] **VS-002**: Write script to extract text from ZIM using `libzim`
- [x] **VS-003**: Implement text chunking (512 tokens, 64 overlap)
- [x] **VS-004**: Generate embeddings using `fastembed` (with GPU if available)
- [x] **VS-005**: Store embeddings in LanceDB with FTS index (Tantivy)
- [x] **VS-006**: Write hybrid search test script:
  - Vector search (k=15)
  - BM25 keyword search (k=15)
  - Merge and deduplicate results
  - Re-rank with cross-encoder (keep top 3-5)
- [x] **VS-007**: Measure re-ranking latency (target: <2 seconds for 20 chunks)
- [x] **VS-008**: Write RAG query script:
  - Hybrid retrieval + re-ranking
  - Feed to Ollama
  - Test with medical terms ("Amoxicillin dosage") and conceptual queries
- [x] **VS-009**: Test query quality with sample survival questions
- [x] **VS-010**: Compare hybrid vs vector-only results (prove BM25 helps)
- [x] **VS-011**: Measure full pipeline latency (query → response)
- [x] **VS-012**: Measure ingestion time, note if GPU helps
- [x] **VS-013**: Test Kiwix-serve API for optional tool calling
- [x] **VS-014**: Test tool calling with `instructor` library (structured output)
- [x] **VS-015**: Test "AI without RAG" mode (tool calling as primary retrieval)

**Success Criteria:**
- ✅ Ingestion completes in reasonable time (<1 hour for test ZIM)
- ✅ Query responses are relevant and grounded in source material
- ✅ Re-ranking completes in <2 seconds on target CPU
- ✅ Hybrid search finds exact medical terms that pure vector misses
- ✅ Full query latency (retrieval + LLM) under 30 seconds
- ✅ Tool calling successfully retrieves Kiwix articles via LLM

**Status: COMPLETED ✅** - Vertical slice prototype successfully validates the core AI pipeline. All components work as expected. Proceed to Phase 1: Foundation.

---

## Phase 1: Foundation (Weeks 1-2)

### 🏗️ Infrastructure Setup

- [x] **INFRA-001**: Initialize Git repository
- [x] **INFRA-002**: Add LICENSE file
- [ ] **INFRA-003**: Create comprehensive .gitignore
- [ ] **INFRA-004**: Create README.md with project overview
- [ ] **INFRA-005**: Set up pyproject.toml with dependencies:
  ```toml
  [project]
  dependencies = [
      "typer[all]>=0.9.0",
      "textual>=0.47.0",
      "httpx>=0.26.0",
      "aiofiles>=23.2.0",
      "blake3>=0.4.0",
      "pydantic>=2.5.0",
      "tomli>=2.0.0",
      "tomli-w>=1.0.0",
      "libzim>=3.4.0",
      "fastembed>=0.2.0",
      "lancedb>=0.4.0",
      "rich>=13.7.0",
      "psutil>=5.9.0",
  ]
  ```
- [ ] **INFRA-006**: Configure uv for dependency management

### 🔧 Builder Core — Project Setup

- [ ] **BUILD-001**: Create package structure (`src/doomsday/`)
- [ ] **BUILD-002**: Implement `__main__.py` entry point
- [ ] **BUILD-003**: Create Typer CLI app with commands:
  - `doomsday tui` (default)
  - `doomsday init`
  - `doomsday profile`
  - `doomsday catalog`
  - `doomsday download`
  - `doomsday ingest`
  - `doomsday build`
  - `doomsday verify`
- [ ] **BUILD-004**: Implement Pydantic configuration schema
- [ ] **BUILD-005**: Create TOML config loader/writer
- [ ] **BUILD-006**: Set up logging with Rich

### 🖥️ Builder TUI — Foundation

- [ ] **TUI-001**: Create Textual app shell (`tui/app.py`)
- [ ] **TUI-002**: Design CSS theme (`tui/styles/app.tcss`)
- [ ] **TUI-003**: Implement vim-like keybinding system
- [ ] **TUI-004**: Create base screen class with common bindings
- [ ] **TUI-005**: Implement home/dashboard screen
- [ ] **TUI-006**: Create reusable status bar widget
- [ ] **TUI-007**: Create progress bar widget for operations
- [ ] **TUI-008**: Implement help overlay (triggered by `?`)

---

## Phase 2: Hardware & Catalog (Weeks 3-4)

### 🔧 Hardware Profiler

- [ ] **PROF-001**: Implement RAM detection (psutil)
- [ ] **PROF-002**: Implement GPU detection (NVIDIA, AMD, Intel) for host
- [ ] **PROF-003**: Implement storage detection
- [ ] **PROF-004**: Create hardware profile Pydantic model
- [ ] **PROF-005**: Implement `doomsday profile` command
- [ ] **PROF-006**: Add manual hardware specification via CLI flags
- [ ] **PROF-007**: Implement operational mode recommendation:
  - <8GB target RAM → recommend "kiwix-only"
  - 8-15GB → recommend "ai-standard"
  - 16GB+ → recommend "ai-enhanced"
- [ ] **PROF-008**: Detect host GPU for builder ingestion acceleration

### 🖥️ Builder TUI — Profile Screen

- [ ] **TUI-PROF-001**: Create profile screen with detected hardware
- [ ] **TUI-PROF-002**: Add manual override inputs
- [ ] **TUI-PROF-003**: Show recommended models based on hardware
- [ ] **TUI-PROF-004**: Save profile to config

### 📚 Knowledge Catalog

- [ ] **CAT-001**: Define catalog schema in `data/catalog.toml`:
  - Module ID, name, description
  - ZIM URL, size, checksum
  - `rag_recommended`: boolean (curated for RAG ingestion)
  - `browse_only`: boolean (too large for RAG, e.g., Wikipedia En All)
- [ ] **CAT-002**: Populate catalog with initial modules:
  - **RAG-recommended:** Wikipedia medicine, Wikipedia survival, StackExchange outdoors, WikiHow first-aid
  - **Browse-only:** Wikipedia En All, Project Gutenberg, Wikibooks
- [ ] **CAT-003**: Implement catalog parser
- [ ] **CAT-004**: Implement `doomsday catalog` command
- [ ] **CAT-005**: Add filtering by type (RAG-recommended/Browse-only), size, category
- [ ] **CAT-006**: Calculate total storage requirements (separate RAG vs browse totals)
- [ ] **CAT-007**: Estimate vector store size based on RAG selections (~1GB per 10GB ZIM)

### 🖥️ Builder TUI — Catalog Screen

- [ ] **TUI-CAT-001**: Create module selection screen with two columns:
  - Left: "Browse (Kiwix)" - all modules can be selected
  - Right: "RAG Ingest" - only RAG-recommended modules, user chooses which to ingest
- [ ] **TUI-CAT-002**: Implement filterable/searchable list (`/` to search)
- [ ] **TUI-CAT-003**: Show size, type, and RAG recommendation for each module
- [ ] **TUI-CAT-004**: Toggle browse selection with `Space`, toggle RAG with `r`
- [ ] **TUI-CAT-005**: Display running totals: Browse ZIMs, RAG ZIMs, estimated vector store
- [ ] **TUI-CAT-006**: Navigate with `j/k`, select all with `a`

---

## Phase 3: Download Manager (Weeks 5-6)

### 📥 Download Infrastructure

- [ ] **DL-001**: Create async httpx client wrapper
- [ ] **DL-002**: Implement HTTP Range request support (resume)
- [ ] **DL-003**: Implement download state persistence (.partial files)
- [ ] **DL-004**: Implement BLAKE3 checksum verification
- [ ] **DL-005**: Create progress tracking with ETA calculation
- [ ] **DL-006**: Implement parallel downloads with semaphore
- [ ] **DL-007**: Add exponential backoff retry logic
- [ ] **DL-008**: Implement bandwidth throttling (optional)

### 📥 Download Commands

- [ ] **DL-009**: Implement `doomsday download` command
- [ ] **DL-010**: Add `--resume` flag for continuing
- [ ] **DL-011**: Add `--verify` flag for integrity checking
- [ ] **DL-012**: Implement download queue management

### 🖥️ Builder TUI — Download Screen

- [ ] **TUI-DL-001**: Create download screen with queue
- [ ] **TUI-DL-002**: Show per-file progress bars
- [ ] **TUI-DL-003**: Display overall progress and ETA
- [ ] **TUI-DL-004**: Show transfer speeds
- [ ] **TUI-DL-005**: Allow pause/resume with keybindings
- [ ] **TUI-DL-006**: Handle errors gracefully with retry option

### 📥 Model Downloads

- [ ] **DL-013**: Define `data/models.toml` schema
- [ ] **DL-014**: Add LLM model entries (Phi-3, Llama 3.2, Mistral 7B)
- [ ] **DL-015**: Add embedding model entries (nomic, MiniLM, BGE) — ONNX format
- [ ] **DL-016**: Implement model download with correct paths

---

## Phase 4: Ingestion Engine (Weeks 7-9)

> **Note:** Ingestion is OPTIONAL. Users can choose "Kiwix-only" mode with no LLM/RAG, or "AI with Kiwix Tools" mode where the LLM uses Kiwix directly without pre-computed embeddings.

### 🧠 ZIM Processing (using libzim)

- [ ] **ING-001**: Create libzim wrapper class
- [ ] **ING-002**: Implement article iterator (streaming, no disk extraction)
- [ ] **ING-003**: Extract article text from HTML content
- [ ] **ING-004**: Use html2text or BeautifulSoup for HTML→text
- [ ] **ING-005**: Preserve document metadata (title, path, source ZIM)

### 🧠 Text Chunking

- [ ] **ING-006**: Implement token-based chunker (512 tokens, 64 overlap)
- [ ] **ING-007**: Add paragraph/section boundary detection
- [ ] **ING-008**: Handle minimum chunk size filtering (100 tokens)
- [ ] **ING-009**: Preserve source attribution in chunk metadata

### 🧠 Embedding Generation (using fastembed)

- [ ] **ING-010**: Create fastembed wrapper class
- [ ] **ING-011**: Load ONNX embedding model (nomic-embed-text-v1.5)
- [ ] **ING-012**: Implement batch embedding computation
- [ ] **ING-013**: Add progress tracking for large datasets
- [ ] **ING-014**: Detect and use host GPU (CUDA/MPS) for acceleration
- [ ] **ING-015**: Warn users about ingestion time for large ZIMs

### 🧠 Re-ranking Model

- [ ] **ING-016**: Create cross-encoder wrapper class
- [ ] **ING-017**: Load ONNX re-ranker (ms-marco-MiniLM-L-6-v2)
- [ ] **ING-018**: Implement batch scoring for chunk re-ranking

### 🧠 Vector Storage (using LanceDB + Tantivy FTS)

- [ ] **ING-019**: Create LanceDB wrapper class
- [ ] **ING-020**: Design vector schema (embedding, text, source, metadata)
- [ ] **ING-021**: Enable Full-Text Search index (Tantivy) for BM25
- [ ] **ING-022**: Implement batch insertion with both vector + FTS indexing
- [ ] **ING-023**: Add incremental ingestion (skip processed files)
- [ ] **ING-024**: Implement hybrid search method (vector + BM25 merge)

### 🧠 Ingestion Command & TUI

- [ ] **ING-025**: Implement `doomsday ingest` command
- [ ] **ING-026**: Add `--incremental` flag for updates
- [ ] **ING-027**: Add `--skip` flag to skip ingestion entirely
- [ ] **TUI-ING-001**: Create ingestion screen with pipeline visualization
- [ ] **TUI-ING-002**: Show per-ZIM progress with time estimates
- [ ] **TUI-ING-003**: Display chunks/embeddings statistics
- [ ] **TUI-ING-004**: Warn about long ingestion times for large datasets

---

## Phase 5: Runtime OS (Weeks 10-12)

### 🐧 Base OS Configuration

- [ ] **OS-001**: Set up mkosi configuration for Universal Blue / Fedora IoT
- [ ] **OS-002**: Configure read-only root for live mode
- [ ] **OS-003**: Configure writable root for installed mode
- [ ] **OS-004**: Set up tmpfs overlays for live mode
- [ ] **OS-005**: Create partition layout (ESP, root, data)
- [ ] **OS-006**: Configure GRUB bootloader with custom Doomsday branding
- [ ] **OS-007**: Create GRUB theme (cyberpunk aesthetic, boot logo)
- [ ] **OS-008**: Add GRUB menu entries for TUI and GUI boot modes
- [ ] **OS-009**: Configure zram-generator for memory compression

### 🐧 System Services (Native, No Containers)

- [ ] **OS-010**: Write `ollama.service` systemd unit (native binary)
- [ ] **OS-011**: Write `rag.service` systemd unit (native binary)
- [ ] **OS-012**: Write `kiwix.service` systemd unit (kiwix-serve)
- [ ] **OS-013**: Write `webui.service` systemd unit (FastAPI serving static files)
- [ ] **OS-014**: Write `doomsday-tui.service` (TUI mode)
- [ ] **OS-015**: Create `doomsday-init.service` (first-boot TUI, see below)
- [ ] **OS-016**: Configure conditional service start based on op-mode:
  - Kiwix-only: only kiwix.service
  - AI modes: ollama + rag + kiwix
- [ ] **OS-017**: Implement mode-switching scripts (TUI↔GUI)

### 🐧 Installation Support (DEFERRED TO v1.1)

> **Note:** Calamares installer deferred to v1.1 as HIGH PRIORITY. v1.0 ships live-mode only.

- [ ] ~~**OS-018**: Configure Calamares installer~~ (v1.1)
- [ ] ~~**OS-019**: Create installer branding/theme~~ (v1.1)
- [ ] ~~**OS-020**: Set up post-install hooks~~ (v1.1)
- [ ] ~~**OS-021**: Configure persistent user data directory~~ (v1.1)

### 🐧 User Configuration

- [ ] **OS-022**: Create survivor user via sysusers.d
- [ ] **OS-023**: Configure autologin (TUI or GUI based on GRUB selection)
- [ ] **OS-024**: Set up home directory structure

---

## Phase 6: Runtime Environment Setup (Weeks 13-15)

> **Note:** Services run from a bundled Python environment, not compiled binaries. This allows debugging and reduces complexity while maintaining isolation from system Python.

### 🔧 Python Environment Setup

- [ ] **ENV-001**: Download python-build-standalone for target architecture
- [ ] **ENV-002**: Create `/opt/doomsday/python/` structure in mkosi config
- [ ] **ENV-003**: Create venv using bundled Python
- [ ] **ENV-004**: Write `requirements.lock` for runtime dependencies
- [ ] **ENV-005**: Test `fastembed` and `lancedb` installation in build environment
- [ ] **ENV-006**: Create entry point scripts (`doomsday-rag`, `doomsday-tui`)
- [ ] **ENV-007**: Symlink entry points to `/usr/local/bin/`
- [ ] **ENV-008**: Verify service startup with bundled Python

### 🔧 Ollama Integration

- [ ] **SVC-001**: Package Ollama binary for target architecture
- [ ] **SVC-002**: Configure model path (`/data/models/llm`)
- [ ] **SVC-003**: Test CPU-only and GPU passthrough modes
- [ ] **SVC-004**: Configure memory limits for different RAM profiles

### 🔧 Kiwix Integration

- [ ] **SVC-005**: Package kiwix-serve binary
- [ ] **SVC-006**: Configure ZIM file path (`/data/zim`)
- [ ] **SVC-007**: Set up library.xml for multi-ZIM serving

### 🤖 RAG Service

- [ ] **RAG-001**: Create Python project structure (`runtime/services/rag/`)
- [ ] **RAG-002**: Implement FastAPI application
- [ ] **RAG-003**: Create fastembed embedder module (ONNX)
- [ ] **RAG-004**: Implement cross-encoder re-ranker module
- [ ] **RAG-005**: Implement hybrid retriever:
  - Vector search via LanceDB ANN (k=15)
  - BM25 search via LanceDB FTS (k=15)
  - Merge, deduplicate, re-rank with cross-encoder
  - Return top 3-5 chunks
- [ ] **RAG-006**: Create Ollama client wrapper
- [ ] **RAG-007**: Implement Kiwix tools for LLM (CORE FEATURE):
  - `kiwix_search`: Full-text search
  - `kiwix_article`: Retrieve article
  - `kiwix_suggest`: Get suggestions
  - Use Python structured output library (`instructor` or `outlines`)
  - Fallback to regex parsing for malformed outputs
- [ ] **RAG-007a**: Test tool calling with target models (Mistral 7B, Llama 3.2)
- [ ] **RAG-007b**: Implement "AI without RAG" mode (tool calling as primary retrieval)
- [ ] **RAG-008**: Implement RAG query endpoint (`POST /query`)
- [ ] **RAG-009**: Add SSE streaming for responses
- [ ] **RAG-010**: Implement health check endpoint (`GET /health`)
- [ ] **RAG-011**: Add source citation in responses
- [ ] **RAG-012**: Implement graceful degradation (see below)

### 🚨 Graceful Degradation

> **Principle:** Users must ALWAYS know what's happening. No silent failures.

- [ ] **DEGRADE-001**: Implement fallback hierarchy in RAG service:
  - Full capability → RAG without re-ranker → BM25 only → Kiwix direct → Error
- [ ] **DEGRADE-002**: Add inline error messages for each failure mode
- [ ] **DEGRADE-003**: Implement auto-restart for OOM'd LLM with reduced context
- [ ] **DEGRADE-004**: Add `:diagnostics` command showing service status
- [ ] **DEGRADE-005**: Implement `:logs` command for viewing service logs
- [ ] **DEGRADE-006**: Add `:restart <service>` command for manual recovery

### 🚀 First-Boot TUI (doomsday-init)

> **Design Philosophy:** *"Preppers aren't scared of terminals. Show them everything."* Cyberpunk aesthetic.

- [ ] **INIT-001**: Create Textual app for first-boot (`runtime/services/init/`)
- [ ] **INIT-002**: Design cyberpunk theme (green-on-black, matrix aesthetic)
- [ ] **INIT-003**: Implement step-by-step progress display:
  - [ ] Verify data partition
  - [ ] Detect RAM (compare to build-time target)
  - [ ] Auto-adjust mode if RAM insufficient (with warning)
  - [ ] Load Ollama server
  - [ ] Pre-load LLM model (show progress bar with ETA)
  - [ ] Initialize vector database
  - [ ] Warm up embedder (first query optimization)
  - [ ] Start Kiwix server
  - [ ] Start RAG service
  - [ ] Health check all services
- [ ] **INIT-004**: Show live I/O stats (read speed, ETA)
- [ ] **INIT-005**: Display RAM usage in real-time
- [ ] **INIT-006**: Implement scrollable log panel (searchable with `/`)
- [ ] **INIT-007**: Show final system summary before transition
- [ ] **INIT-008**: Handle errors with clear messages and recovery options
- [ ] **INIT-009**: Write systemd service to launch init TUI on boot

---

## Phase 7: Runtime TUI (Weeks 16-17)

### 🖥️ Runtime TUI Client

The runtime TUI is a Textual app that connects to the RAG API. It's for chat interaction, not Kiwix browsing.

- [ ] **RTUI-001**: Create Textual app for runtime (`runtime/services/tui/`)
- [ ] **RTUI-002**: Design dark/cyberpunk theme optimized for terminals
- [ ] **RTUI-003**: Implement vim-like keybindings (j/k/g/G//, etc.)
- [ ] **RTUI-004**: Create chat screen with message history
- [ ] **RTUI-005**: Implement markdown rendering for responses
- [ ] **RTUI-006**: Add syntax highlighting in code blocks
- [ ] **RTUI-007**: Create source panel (toggle with `2`)
- [ ] **RTUI-008**: Implement source opening in Kiwix (press `o` → opens browser)
- [ ] **RTUI-009**: Add status bar with service health (always visible)
- [ ] **RTUI-010**: Display error states inline (never silent failures)
- [ ] **RTUI-011**: Implement `:gui` command to switch modes
- [ ] **RTUI-012**: Add `:kiwix` command to open browser for image-heavy content
- [ ] **RTUI-013**: Add `:logs` command for viewing service logs
- [ ] **RTUI-014**: Add `:diagnostics` for system health check

> **Note:** TUI is for chat, not for browsing Kiwix. No image support needed. For image-heavy articles (diagrams, medical procedures), users switch to GUI mode.

---

## Phase 8: Web UI (Weeks 18-20)

### 🌐 SvelteKit Setup

- [ ] **UI-001**: Initialize SvelteKit project with static adapter
- [ ] **UI-002**: Configure Tailwind CSS (bundled, no CDN)
- [ ] **UI-003**: Set up offline-first configuration
- [ ] **UI-004**: Bundle all fonts and assets locally

### 🌐 Chat Interface

- [ ] **UI-005**: Create chat layout component
- [ ] **UI-006**: Implement message list with markdown rendering
- [ ] **UI-007**: Create input component with keyboard shortcuts
- [ ] **UI-008**: Implement SSE client for streaming responses
- [ ] **UI-009**: Add source citation display with Kiwix links
- [ ] **UI-010**: Implement chat history (session-based)

### 🌐 System Status

- [ ] **UI-011**: Create status bar component
- [ ] **UI-012**: Implement service health polling
- [ ] **UI-013**: Add RAM usage display
- [ ] **UI-014**: Create offline indicator

### 🌐 Knowledge Browser

- [ ] **UI-015**: Create Kiwix integration (iframe or link)
- [ ] **UI-016**: Implement navigation between chat and browse

### 🌐 Service Build

- [ ] **UI-017**: Build static assets with SvelteKit
- [ ] **UI-018**: Integrate static serving into FastAPI (RAG service serves WebUI)

---

## Phase 9: Desktop Environment (Weeks 21-22)

### 🎨 Boot Branding

- [ ] **BRAND-001**: Design Doomsday OS logo (cyberpunk aesthetic)
- [ ] **BRAND-002**: Create GRUB theme with custom colors and logo
- [ ] **BRAND-003**: Create boot splash screen (Plymouth theme)
- [ ] **BRAND-004**: Design TUI/GUI selection menu appearance

### 🖥️ Wayland Compositor (GUI Mode)

- [ ] **DE-001**: Configure labwc as default compositor
- [ ] **DE-002**: Create rc.xml with keybindings
- [ ] **DE-003**: Set up autostart for Firefox
- [ ] **DE-004**: Configure window rules
- [ ] **DE-005**: Add `Super+T` shortcut to switch to TUI

### 🖥️ Status Bar

- [ ] **DE-006**: Configure Waybar
- [ ] **DE-007**: Add RAM/CPU usage display
- [ ] **DE-008**: Add service status indicators
- [ ] **DE-009**: Style with dark theme

### 🖥️ Browser Configuration

- [ ] **DE-010**: Create Firefox policies.json
- [ ] **DE-011**: Set homepage to localhost:8080
- [ ] **DE-012**: Disable telemetry and network features
- [ ] **DE-013**: Pre-configure bookmarks

---

## Phase 10: Image Generation (Weeks 23-25)

### 💿 Image Assembly

- [ ] **IMG-001**: Design image generation pipeline
- [ ] **IMG-002**: Implement SquashFS creation for live rootfs
- [ ] **IMG-003**: Create data partition assembly
- [ ] **IMG-004**: Bundle native service binaries into rootfs
- [ ] **IMG-005**: Generate EFI boot partition
- [ ] **IMG-006**: Create hybrid ISO structure
- [ ] **IMG-007**: Implement raw IMG output format
- [ ] **IMG-008**: Support multiple image variants:
  - Kiwix-only: exclude LLM models, embedder, vectors
  - AI-enabled: include all components

### 💿 Bootloader

- [ ] **IMG-009**: Configure GRUB with custom Doomsday theme
- [ ] **IMG-010**: Add boot menu (TUI/GUI selection with branding)
- [ ] **IMG-011**: Create custom boot splash/logo

### 💿 Builder Commands & TUI

- [ ] **IMG-012**: Implement `doomsday build` command
- [ ] **IMG-013**: Add compression options (zstd)
- [ ] **IMG-014**: Generate BLAKE3 checksum file
- [ ] **IMG-015**: Generate manifest with all hashes
- [ ] **IMG-016**: Implement `doomsday verify` command
- [ ] **TUI-IMG-001**: Create build screen with progress
- [ ] **TUI-IMG-002**: Show component assembly status
- [ ] **TUI-IMG-003**: Display final image info and path

---

## Phase 11: Testing & Polish (Weeks 26-28)

### ✅ Builder Testing

- [ ] **TEST-001**: Unit tests for configuration parsing
- [ ] **TEST-002**: Unit tests for chunking algorithm
- [ ] **TEST-003**: Integration tests for download manager
- [ ] **TEST-004**: Integration tests for ingestion pipeline
- [ ] **TEST-005**: TUI component tests

### ✅ Runtime Testing

- [ ] **TEST-006**: Set up QEMU test environment
- [ ] **TEST-007**: RAG service API tests
- [ ] **TEST-008**: Runtime TUI tests
- [ ] **TEST-009**: WebUI component tests
- [ ] **TEST-010**: End-to-end boot testing in QEMU (TUI mode)
- [ ] **TEST-011**: End-to-end boot testing in QEMU (GUI mode)
- [ ] **TEST-012**: Tool calling integration tests

### ✅ Quality Assurance

- [ ] **QA-001**: Test on various hardware profiles (via QEMU)
- [ ] **QA-002**: Test memory pressure handling
- [ ] **QA-003**: Verify offline operation (no network requests)
- [ ] **QA-004**: Performance benchmarking
- [ ] **QA-005**: USB boot testing on physical hardware
- [ ] **QA-006**: Test both image variants (Kiwix-only, AI-enabled)

---

## Phase 12: Distribution & Documentation (Weeks 29-30)

### 📦 Distribution

- [ ] **DIST-001**: Evaluate distribution formats (PyInstaller, AppImage, pip)
- [ ] **DIST-002**: Create GitHub releases workflow
- [ ] **DIST-003**: Publish to PyPI

### 📚 Documentation

- [ ] **DOC-001**: Write README.md with quick start
- [ ] **DOC-002**: Create user guide (building first image)
- [ ] **DOC-003**: Document hardware requirements
- [ ] **DOC-004**: Create troubleshooting guide
- [ ] **DOC-005**: Write FAQ
- [ ] **DOC-006**: Architecture overview document
- [ ] **DOC-007**: API documentation for RAG service
- [ ] **DOC-008**: Contributing guidelines

---

## Milestones

| Milestone | Target | Deliverable |
|-----------|--------|-------------|
| **M0: Vertical Slice** | ✅ COMPLETED | Prove data pipeline works (ZIM→embed→query→LLM) |
| **M1: CLI + TUI Foundation** | Week 4 | Working CLI and TUI shell with profile/catalog |
| **M2: Download MVP** | Week 6 | Can download models and ZIM files with TUI progress |
| **M3: Ingestion MVP** | Week 9 | Can generate vector store from ZIM via TUI (GPU-accelerated) |
| **M4: Runtime MVP** | Week 15 | Bootable image with native services (no containers) |
| **M5: TUI Complete** | Week 17 | Full runtime TUI with vim bindings |
| **M6: Web UI Complete** | Week 20 | Full web interface working |
| **M7: Alpha Release** | Week 25 | End-to-end working system |
| **M8: Beta Release** | Week 30 | Tested, documented, distributable |

---

## Dependencies Matrix

| Component | Depends On | Python Package |
|-----------|------------|----------------|
| CLI | - | `typer` |
| TUI | - | `textual` |
| Config | - | `pydantic`, `tomli` |
| Hardware Profiler | - | `psutil` |
| Download Manager | Config | `httpx`, `aiofiles` |
| ZIM Processing | Download | `libzim` |
| Chunking | ZIM Processing | (built-in) |
| Embedding | Chunking | `fastembed` (GPU-aware) |
| Re-ranking | Embedding | `fastembed` (cross-encoder ONNX) |
| Vector Storage | Embedding | `lancedb` (with Tantivy FTS) |
| Hybrid Search | Vector Storage | `lancedb` |
| Tool Calling | RAG Service | `instructor` or `outlines` |
| RAG Service | Hybrid Search | `fastapi`, `lancedb`, `fastembed`, `uvicorn` |
| Kiwix Tools | RAG Service | `httpx` (Kiwix API client), `instructor` |
| WebUI | RAG Service | SvelteKit (static), served via FastAPI |
| Image Builder | All above | `mkosi` (external), `grub` |

---

## Risk Register

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **Ingestion takes too long** | High | Critical | Use GPU acceleration, warn users, suggest smaller subsets, RAG only for curated modules |
| **RAG quality poor on small models** | Medium | High | Hybrid search (vector + BM25) + cross-encoder re-ranking |
| **Pure vector search misses exact terms** | High | High | BM25 hybrid search catches medical/technical terms |
| **4GB RAM infeasible for AI** | Confirmed | High | Hard limit: 8GB minimum for AI, offer Kiwix-only mode |
| **Tool calling output parsing** | Medium | Medium | Use `instructor`/`outlines` libraries, fallback to regex |
| libzim compatibility issues | Low | High | Test early with various ZIM files |
| fastembed model loading | Low | Medium | Have fallback to sentence-transformers |
| Image size exceeds USB limits | Low | High | Better compression, modular design, RAG only for curated subsets |
| Model licensing issues | Low | High | Verify all licenses upfront |
| Hardware compatibility | Medium | Medium | Test on multiple systems via QEMU |
| **Boot performance on USB** | Medium | High | First-boot TUI with progress, bundled Python (no extraction), zram |
| **User stares at blank screen** | Medium | High | First-boot TUI shows everything, no silent waits |
| **Silent query failures** | Medium | High | Graceful degradation with explicit error messages |

---

## Notes

### Core Design Principles

- **Vertical Slice First:** Prove the data pipeline (ZIM→embed→hybrid search→re-rank→LLM) before building any OS infrastructure
- **Radical Transparency:** Users must ALWAYS know what's happening. No silent failures. Preppers aren't scared of terminals.
- **Cyberpunk Aesthetic:** Green-on-black, matrix-style, technical but beautiful TUI design
- **Hybrid Search:** Vector + BM25 for both semantic and exact term matching (critical for medical terms)
- **Graceful Degradation:** Full RAG → RAG without re-ranker → BM25 only → Kiwix direct → Error (with messages at each step)

### Technical Decisions

- **8GB Minimum for AI:** Systems with <8GB RAM are limited to Kiwix-only mode (no LLM, no RAG)
- **Bundled Python:** `python-build-standalone` in `/opt/doomsday/python/` instead of PyInstaller binaries. Allows debugging, shares libraries, isolated from system Python.
- **RAG vs Browse:** Only curated modules (medicine, survival, first-aid) get RAG-ingested. Large archives (Wikipedia En All) are browse-only via Kiwix.
- **Tool Calling:** Enabled by default for AI modes using `instructor`/`outlines` libraries. Essential for "AI without RAG" mode.
- **GPU for Builder Only:** Use host GPU (CUDA/MPS) during ingestion. Runtime is CPU-only for portability.
- **Re-ranking:** Cross-encoder re-ranks hybrid search results. Target: <2 seconds for 20 chunks on CPU.
- **First-Boot TUI:** Never boot to blank screen. Show progress, I/O speeds, ETA, service status.
- **GRUB Bootloader:** Custom Doomsday branding, TUI/GUI selection from boot menu.
- **Live Mode Only (v1.0):** Calamares installer deferred to v1.1 (HIGH PRIORITY).
- **Linux x86_64 Only (v1.0):** Cross-platform builder and aarch64 deferred to v1.1.
- **Multiple Images:** Separate Kiwix-only and AI-enabled ISO variants.
- **Web Server:** FastAPI serves both RAG API and static WebUI (no Caddy).
- **Testing:** QEMU for boot testing, physical hardware for final validation.

### Framework Choices

- Python stack for mature ZIM support (official libzim bindings)
- Textual for TUI (builder + runtime + first-boot init)
- LanceDB for vector storage with built-in Tantivy FTS
- fastembed for ONNX embeddings (not GGUF)
- Ollama for LLM inference (GGUF format)
- Universal Blue / Fedora IoT as base image

---

## Future Features (v1.1 - HIGH PRIORITY)

| Feature | Description | Priority |
|---------|-------------|----------|
| **Calamares Installer** | Installable mode with persistent storage | HIGH |
| **Cross-Platform Builder** | Windows/macOS support for builder utility | MEDIUM |
| **aarch64 Support** | ARM64 support for runtime | MEDIUM |

## Future Features (v2.0)

Intentionally deferred to maintain v1.0 scope:

| Feature | Description | Complexity |
|---------|-------------|------------|
| **Power Management** | TLP integration, CPU governors, `:powersave` command | Medium |
| **Battery Saver Mode** | Kill LLM service, reduce polling, aggressive sleep | Medium |
| **Mesh Networking** | Ad-hoc network for multiple Doomsday OS instances | High |
| **Incremental Updates** | Update ZIM/models without full rebuild | High |
| **Voice Interface** | Whisper-based voice input for hands-free operation | Medium |
| **Solar/UPS Integration** | Power source detection, auto-throttle | Low |
| **Multi-language Support** | Non-English ZIM files, multilingual embeddings | Medium |
| **Custom Model Fine-tuning** | Fine-tune LLM on selected knowledge base | High |

---

*Last Updated: January 19, 2026*
