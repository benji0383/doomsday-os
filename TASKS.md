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
│       │   ├── embedder.py       # fastembed wrapper
│       │   └── vectordb.py       # LanceDB wrapper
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
│   │   ├── systemd/              # System services
│   │   │   ├── ollama.service
│   │   │   ├── rag.service
│   │   │   ├── kiwix.service
│   │   │   ├── webui.service
│   │   │   ├── doomsday-tui.service
│   │   │   └── doomsday-init.service
│   │   ├── calamares/            # Installer config
│   │   │   └── settings.conf
│   │   └── sysusers.d/
│   │
│   ├── containers/               # Container definitions
│   │   ├── rag/                  # RAG service
│   │   │   ├── Containerfile
│   │   │   ├── pyproject.toml
│   │   │   └── src/
│   │   │       ├── main.py
│   │   │       ├── embedder.py
│   │   │       ├── retriever.py
│   │   │       ├── llm.py
│   │   │       └── api.py
│   │   │
│   │   ├── tui/                  # Runtime TUI client
│   │   │   ├── Containerfile
│   │   │   ├── pyproject.toml
│   │   │   └── src/
│   │   │       ├── app.py
│   │   │       ├── screens/
│   │   │       ├── widgets/
│   │   │       └── styles/
│   │   │
│   │   └── webui/                # Web interface
│   │       ├── Containerfile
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
├── data/                         # Data definitions
│   ├── catalog.toml              # Knowledge module catalog
│   ├── models.toml               # Model definitions
│   └── checksums/                # BLAKE3 checksums
│
├── scripts/                      # Utility scripts
│   ├── build-containers.sh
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
| 🏗️ **Infrastructure** | Project setup, CI/CD, tooling | P0 |
| 🔧 **Builder Core** | Python CLI/TUI foundation | P0 |
| 🖥️ **Builder TUI** | Textual interface for builder | P0 |
| 📥 **Builder Download** | Download management | P1 |
| 🧠 **Builder Ingest** | ZIM + embedding pipeline | P1 |
| 💿 **Builder Image** | ISO/IMG generation | P2 |
| 🐧 **Runtime OS** | Base OS configuration | P1 |
| 🐳 **Runtime Containers** | Service containers | P1 |
| 🤖 **RAG Service** | FastAPI RAG service | P1 |
| 🖥️ **Runtime TUI** | Textual client for runtime | P1 |
| 🌐 **Web UI** | SvelteKit frontend | P2 |
| 🖥️ **Desktop** | Wayland compositor setup | P2 |
| 📚 **Documentation** | User & developer docs | P3 |
| ✅ **Testing** | Unit, integration, E2E tests | P2 |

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
- [ ] **INFRA-007**: Set up pre-commit hooks (ruff, mypy)
- [ ] **INFRA-008**: Create GitHub Actions CI workflow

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
- [ ] **PROF-002**: Implement GPU detection (NVIDIA, AMD, Intel)
- [ ] **PROF-003**: Implement storage detection
- [ ] **PROF-004**: Create hardware profile Pydantic model
- [ ] **PROF-005**: Implement `doomsday profile` command
- [ ] **PROF-006**: Add manual hardware specification via CLI flags
- [ ] **PROF-007**: Implement model recommendation engine

### 🖥️ Builder TUI — Profile Screen

- [ ] **TUI-PROF-001**: Create profile screen with detected hardware
- [ ] **TUI-PROF-002**: Add manual override inputs
- [ ] **TUI-PROF-003**: Show recommended models based on hardware
- [ ] **TUI-PROF-004**: Save profile to config

### 📚 Knowledge Catalog

- [ ] **CAT-001**: Define catalog schema in `data/catalog.toml`
- [ ] **CAT-002**: Populate catalog with initial modules:
  - Wikipedia (medicine, survival, full)
  - StackExchange (outdoors)
  - WikiHow
  - Project Gutenberg
  - Wikibooks
- [ ] **CAT-003**: Implement catalog parser
- [ ] **CAT-004**: Implement `doomsday catalog` command
- [ ] **CAT-005**: Add filtering by type (RAG/Browse), size, category
- [ ] **CAT-006**: Calculate total storage requirements

### 🖥️ Builder TUI — Catalog Screen

- [ ] **TUI-CAT-001**: Create module selection screen
- [ ] **TUI-CAT-002**: Implement filterable/searchable list (`/` to search)
- [ ] **TUI-CAT-003**: Show size and type for each module
- [ ] **TUI-CAT-004**: Toggle selection with `Space`
- [ ] **TUI-CAT-005**: Display running total of selected storage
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

### 🧠 Vector Storage (using LanceDB)

- [ ] **ING-014**: Create LanceDB wrapper class
- [ ] **ING-015**: Design vector schema (embedding, text, source, metadata)
- [ ] **ING-016**: Implement batch insertion
- [ ] **ING-017**: Add incremental ingestion (skip processed files)

### 🧠 Ingestion Command & TUI

- [ ] **ING-018**: Implement `doomsday ingest` command
- [ ] **ING-019**: Add `--incremental` flag for updates
- [ ] **TUI-ING-001**: Create ingestion screen with pipeline visualization
- [ ] **TUI-ING-002**: Show per-ZIM progress
- [ ] **TUI-ING-003**: Display chunks/embeddings statistics
- [ ] **TUI-ING-004**: Show estimated time remaining

---

## Phase 5: Runtime OS (Weeks 10-12)

### 🐧 Base OS Configuration

- [ ] **OS-001**: Set up mkosi configuration for Fedora Silverblue/IoT
- [ ] **OS-002**: Configure read-only root for live mode
- [ ] **OS-003**: Configure writable root for installed mode
- [ ] **OS-004**: Set up tmpfs overlays for live mode
- [ ] **OS-005**: Create partition layout (ESP, root, data)
- [ ] **OS-006**: Configure systemd-boot bootloader
- [ ] **OS-007**: Add kernel parameters for mode selection (`doomsday.mode=`)

### 🐧 System Services

- [ ] **OS-008**: Write `ollama.service` systemd unit
- [ ] **OS-009**: Write `rag.service` systemd unit
- [ ] **OS-010**: Write `kiwix.service` systemd unit
- [ ] **OS-011**: Write `webui.service` systemd unit (GUI mode)
- [ ] **OS-012**: Write `doomsday-tui.service` (TUI mode)
- [ ] **OS-013**: Create `doomsday-init.service` (first-boot setup)
- [ ] **OS-014**: Configure service dependencies and ordering
- [ ] **OS-015**: Implement mode-switching scripts (TUI↔GUI)

### 🐧 Installation Support

- [ ] **OS-016**: Configure Calamares installer
- [ ] **OS-017**: Create installer branding/theme
- [ ] **OS-018**: Set up post-install hooks
- [ ] **OS-019**: Configure persistent user data directory

### 🐧 User Configuration

- [ ] **OS-020**: Create survivor user via sysusers.d
- [ ] **OS-021**: Configure autologin (TUI or GUI based on mode)
- [ ] **OS-022**: Set up home directory structure

---

## Phase 6: Container Services (Weeks 13-15)

### 🐳 Container Infrastructure

- [ ] **CTR-001**: Create base Containerfile patterns (minimal images)
- [ ] **CTR-002**: Set up multi-stage builds for size optimization
- [ ] **CTR-003**: Configure rootless Podman for runtime
- [ ] **CTR-004**: Design volume mount strategy for /data
- [ ] **CTR-005**: Create container network configuration

### 🐳 Ollama Container

- [ ] **CTR-006**: Verify ollama/ollama image works offline
- [ ] **CTR-007**: Configure model path mounting
- [ ] **CTR-008**: Test CPU-only and GPU passthrough modes

### 🐳 Kiwix Container

- [ ] **CTR-009**: Create or use official kiwix-serve container
- [ ] **CTR-010**: Configure ZIM file mounting
- [ ] **CTR-011**: Set up library.xml for multi-ZIM serving

### 🤖 RAG Service Container

- [ ] **RAG-001**: Create Python project structure (`runtime/containers/rag/`)
- [ ] **RAG-002**: Implement FastAPI application
- [ ] **RAG-003**: Create fastembed embedder module (ONNX)
- [ ] **RAG-004**: Implement LanceDB retriever
- [ ] **RAG-005**: Create Ollama client wrapper
- [ ] **RAG-006**: Implement RAG query endpoint (`POST /query`)
- [ ] **RAG-007**: Add SSE streaming for responses
- [ ] **RAG-008**: Implement health check endpoint (`GET /health`)
- [ ] **RAG-009**: Add source citation in responses
- [ ] **RAG-010**: Create Containerfile (distroless/alpine base)

---

## Phase 7: Runtime TUI (Weeks 16-17)

### 🖥️ Runtime TUI Client

The runtime TUI is a Textual app that connects to the RAG API.

- [ ] **RTUI-001**: Create Textual app for runtime (`runtime/containers/tui/`)
- [ ] **RTUI-002**: Design dark theme optimized for terminals
- [ ] **RTUI-003**: Implement vim-like keybindings (j/k/g/G//, etc.)
- [ ] **RTUI-004**: Create chat screen with message history
- [ ] **RTUI-005**: Implement markdown rendering for responses
- [ ] **RTUI-006**: Add syntax highlighting in code blocks
- [ ] **RTUI-007**: Create source panel (toggle with `2`)
- [ ] **RTUI-008**: Implement source opening in Kiwix (press `o`)
- [ ] **RTUI-009**: Add status bar with service health
- [ ] **RTUI-010**: Implement `:gui` command to switch modes
- [ ] **RTUI-011**: Add `:kiwix` command to open browser
- [ ] **RTUI-012**: Create Containerfile for TUI service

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

### 🌐 Container Build

- [ ] **UI-017**: Create Containerfile for WebUI
- [ ] **UI-018**: Configure static file serving (Caddy)

---

## Phase 9: Desktop Environment (Weeks 21-22)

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
- [ ] **IMG-004**: Pack container images as tarballs
- [ ] **IMG-005**: Generate EFI boot partition
- [ ] **IMG-006**: Create hybrid ISO structure
- [ ] **IMG-007**: Implement raw IMG output format

### 💿 Bootloader

- [ ] **IMG-008**: Configure systemd-boot entries
- [ ] **IMG-009**: Add boot menu (TUI/GUI/Install options)
- [ ] **IMG-010**: Set up kernel command line parameters

### 💿 Builder Commands & TUI

- [ ] **IMG-011**: Implement `doomsday build` command
- [ ] **IMG-012**: Add compression options (zstd)
- [ ] **IMG-013**: Generate BLAKE3 checksum file
- [ ] **IMG-014**: Generate manifest with all hashes
- [ ] **IMG-015**: Implement `doomsday verify` command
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

- [ ] **TEST-006**: Container compose test environment
- [ ] **TEST-007**: RAG service API tests
- [ ] **TEST-008**: Runtime TUI tests
- [ ] **TEST-009**: WebUI component tests
- [ ] **TEST-010**: End-to-end boot testing in VM

### ✅ Quality Assurance

- [ ] **QA-001**: Test on various hardware profiles
- [ ] **QA-002**: Test memory pressure handling
- [ ] **QA-003**: Verify offline operation (no network requests)
- [ ] **QA-004**: Performance benchmarking
- [ ] **QA-005**: USB boot testing on physical hardware
- [ ] **QA-006**: Installation testing

---

## Phase 12: Distribution & Documentation (Weeks 29-30)

### 📦 Distribution

- [ ] **DIST-001**: Configure PyInstaller for single executable
- [ ] **DIST-002**: Test executable on Linux, macOS, Windows
- [ ] **DIST-003**: Create GitHub releases workflow
- [ ] **DIST-004**: Publish to PyPI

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
| **M1: CLI + TUI Foundation** | Week 4 | Working CLI and TUI shell with profile/catalog |
| **M2: Download MVP** | Week 6 | Can download models and ZIM files with TUI progress |
| **M3: Ingestion MVP** | Week 9 | Can generate vector store from ZIM via TUI |
| **M4: Runtime MVP** | Week 15 | Bootable image with Ollama + RAG (CLI only) |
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
| Embedding | Chunking | `fastembed` |
| Vector Storage | Embedding | `lancedb` |
| RAG Service | Vector Storage | `fastapi`, `lancedb`, `fastembed` |
| Image Builder | All above | `mkosi` (external) |

---

## Risk Register

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| libzim compatibility issues | Low | High | Test early with various ZIM files |
| fastembed model loading | Low | Medium | Have fallback to sentence-transformers |
| Image size exceeds USB limits | Low | High | Better compression, modular design |
| Model licensing issues | Low | High | Verify all licenses upfront |
| Hardware compatibility | Medium | Medium | Test on multiple systems |
| PyInstaller bundle size | Medium | Low | Use Nuitka as alternative |

---

## Notes

- Python stack chosen for mature ZIM support (official libzim bindings)
- Textual provides excellent TUI capabilities with vim binding support
- fastembed uses ONNX format for embeddings (not GGUF)
- LLMs still use GGUF format via Ollama
- Same Textual framework used for both builder TUI and runtime TUI
- Focus on TUI first, then web UI (TUI is the differentiator)

---

*Last Updated: January 18, 2026*
