# Doomsday OS — Project Tasks

> **Created:** January 18, 2026  
> **Status:** Planning Phase  

---

## Project Structure

```
doomsday-os/
├── builder/                      # Rust CLI builder utility
│   ├── src/
│   │   ├── main.rs
│   │   ├── lib.rs
│   │   ├── cli/                  # CLI commands (clap)
│   │   │   ├── mod.rs
│   │   │   ├── init.rs
│   │   │   ├── profile.rs
│   │   │   ├── catalog.rs
│   │   │   ├── download.rs
│   │   │   ├── ingest.rs
│   │   │   ├── build.rs
│   │   │   └── verify.rs
│   │   ├── config/               # Configuration handling
│   │   │   ├── mod.rs
│   │   │   └── schema.rs
│   │   ├── profiler/             # Hardware profiling
│   │   │   ├── mod.rs
│   │   │   ├── detect.rs
│   │   │   └── recommend.rs
│   │   ├── catalog/              # Knowledge module catalog
│   │   │   ├── mod.rs
│   │   │   └── modules.rs
│   │   ├── download/             # Download manager
│   │   │   ├── mod.rs
│   │   │   ├── client.rs
│   │   │   ├── resume.rs
│   │   │   └── progress.rs
│   │   ├── ingest/               # Ingestion engine
│   │   │   ├── mod.rs
│   │   │   ├── zim.rs
│   │   │   ├── chunker.rs
│   │   │   ├── embedder.rs
│   │   │   └── vectordb.rs
│   │   ├── image/                # Image generation
│   │   │   ├── mod.rs
│   │   │   ├── assembler.rs
│   │   │   └── bootable.rs
│   │   ├── tui/                  # Terminal UI (ratatui)
│   │   │   ├── mod.rs
│   │   │   └── progress.rs
│   │   └── error.rs              # Error types
│   ├── tests/
│   │   ├── integration/
│   │   └── fixtures/
│   ├── Cargo.toml
│   └── README.md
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
│   │   │   └── doomsday-init.service
│   │   └── sysusers.d/
│   │
│   ├── containers/               # Container definitions
│   │   ├── rag/                  # RAG service
│   │   │   ├── Containerfile
│   │   │   ├── requirements.txt
│   │   │   └── src/
│   │   │       ├── main.py
│   │   │       ├── embedder.py
│   │   │       ├── retriever.py
│   │   │       ├── llm.py
│   │   │       └── api.py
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
├── tests/                        # End-to-end tests
│   └── e2e/
│
├── .github/                      # CI/CD
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
│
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
| 🔧 **Builder Core** | Rust CLI foundation | P0 |
| 📥 **Builder Download** | Download management | P1 |
| 🧠 **Builder Ingest** | Embedding & vector store | P1 |
| 💿 **Builder Image** | ISO/IMG generation | P2 |
| 🐧 **Runtime OS** | Base OS configuration | P1 |
| 🐳 **Runtime Containers** | Service containers | P1 |
| 🤖 **RAG Service** | Python RAG middleware | P1 |
| 🌐 **Web UI** | SvelteKit frontend | P2 |
| 🖥️ **Desktop** | Wayland compositor setup | P2 |
| 📚 **Documentation** | User & developer docs | P3 |
| ✅ **Testing** | Unit, integration, E2E tests | P2 |

---

## Phase 1: Foundation (Weeks 1-2)

### 🏗️ Infrastructure Setup

- [x] **INFRA-001**: Initialize Git repository with .gitignore
- [ ] **INFRA-001**: Initialize .gitignore
- [ ] **INFRA-002**: Create README.md with project overview
- [x] **INFRA-003**: Add LICENSE file 

### 🔧 Builder Core — Project Setup

- [ ] **BUILD-001**: Initialize Cargo workspace for builder
- [ ] **BUILD-002**: Set up Cargo.toml with dependencies:
  - `clap` (CLI framework)
  - `ratatui` + `crossterm` (TUI)
  - `reqwest` (HTTP client)
  - `tokio` (async runtime)
  - `blake3` (hashing)
  - `serde` + `toml` (config)
  - `thiserror` + `anyhow` (errors)
  - `tracing` (logging)
  - `indicatif` (progress bars)
- [ ] **BUILD-003**: Create basic CLI structure with clap
- [ ] **BUILD-004**: Implement configuration schema (doomsday.toml)
- [ ] **BUILD-005**: Set up error handling types
- [ ] **BUILD-006**: Create logging/tracing infrastructure

### 🔧 Builder Core — CLI Commands

- [ ] **CLI-001**: Implement `doomsday init` command (interactive config creation)
- [ ] **CLI-002**: Implement `doomsday help` with examples
- [ ] **CLI-003**: Add shell completion generation (bash, zsh, fish)
- [ ] **CLI-004**: Implement verbosity levels (-v, -vv, -q)

---

## Phase 2: Hardware & Catalog (Weeks 3-4)

### 🔧 Hardware Profiler

- [ ] **PROF-001**: Implement RAM detection (sysinfo crate)
- [ ] **PROF-002**: Implement GPU detection (NVIDIA, AMD, Intel)
- [ ] **PROF-003**: Implement storage detection
- [ ] **PROF-004**: Create hardware profile struct
- [ ] **PROF-005**: Implement `doomsday profile` command
- [ ] **PROF-006**: Add manual hardware specification via CLI flags
- [ ] **PROF-007**: Implement model recommendation engine based on hardware

### 📚 Knowledge Catalog

- [ ] **CAT-001**: Define catalog schema in data/catalog.toml
- [ ] **CAT-002**: Populate catalog with initial modules:
  - Wikipedia (medicine, survival, full)
  - StackExchange (outdoors)
  - WikiHow
  - Project Gutenberg
  - Wikibooks
- [ ] **CAT-003**: Implement catalog parser
- [ ] **CAT-004**: Implement `doomsday catalog` command (list modules)
- [ ] **CAT-005**: Add filtering by type (RAG/Browse), size, category
- [ ] **CAT-006**: Calculate total storage requirements for selection
- [ ] **CAT-007**: Add module dependency resolution

---

## Phase 3: Download Manager (Weeks 5-6)

### 📥 Download Infrastructure

- [ ] **DL-001**: Create async HTTP client with reqwest
- [ ] **DL-002**: Implement HTTP Range request support (resume)
- [ ] **DL-003**: Implement download state persistence (.partial files)
- [ ] **DL-004**: Implement BLAKE3 checksum verification
- [ ] **DL-005**: Create progress tracking with ETA calculation
- [ ] **DL-006**: Implement parallel downloads with semaphore limiting
- [ ] **DL-007**: Add exponential backoff retry logic
- [ ] **DL-008**: Implement bandwidth throttling (optional)

### 📥 Download Commands

- [ ] **DL-009**: Implement `doomsday download` command
- [ ] **DL-010**: Add `--resume` flag for continuing interrupted downloads
- [ ] **DL-011**: Add `--verify` flag for integrity checking
- [ ] **DL-012**: Implement download queue management
- [ ] **DL-013**: Add TUI progress display with ratatui

### 📥 Model Downloads

- [ ] **DL-014**: Define models.toml schema
- [ ] **DL-015**: Add LLM model entries (Phi-3, Llama 3.2, Mistral 7B variants)
- [ ] **DL-016**: Add embedding model entries (nomic, MiniLM, BGE)
- [ ] **DL-017**: Implement model download with correct paths

---

## Phase 4: Ingestion Engine (Weeks 7-9)

### 🧠 ZIM Processing

- [ ] **ING-001**: Research ZIM file format and libzim bindings
- [ ] **ING-002**: Implement ZIM file reader (rust-zim or FFI to libzim)
- [ ] **ING-003**: Extract article text from ZIM entries
- [ ] **ING-004**: Handle different content types (HTML, plaintext)
- [ ] **ING-005**: Strip HTML and extract clean text
- [ ] **ING-006**: Preserve document metadata (title, URL, category)

### 🧠 Text Chunking

- [ ] **ING-007**: Implement token-based chunking (512 tokens)
- [ ] **ING-008**: Add configurable overlap (64 tokens default)
- [ ] **ING-009**: Implement paragraph/section boundary detection
- [ ] **ING-010**: Handle minimum chunk size filtering (100 tokens)
- [ ] **ING-011**: Preserve source attribution in chunks

### 🧠 Embedding Generation

- [ ] **ING-012**: Integrate candle or ort for GGUF inference
- [ ] **ING-013**: Load nomic-embed-text model
- [ ] **ING-014**: Implement batch embedding computation
- [ ] **ING-015**: Add progress tracking for large datasets
- [ ] **ING-016**: Optimize memory usage during embedding

### 🧠 Vector Storage

- [ ] **ING-017**: Integrate LanceDB Rust bindings
- [ ] **ING-018**: Design vector schema (embedding, text, source, metadata)
- [ ] **ING-019**: Implement vector insertion with batching
- [ ] **ING-020**: Add incremental ingestion (skip processed files)
- [ ] **ING-021**: Implement vector store compaction/optimization

### 🧠 Ingestion Command

- [ ] **ING-022**: Implement `doomsday ingest` command
- [ ] **ING-023**: Add progress display for ingestion pipeline
- [ ] **ING-024**: Add `--incremental` flag for updates
- [ ] **ING-025**: Implement parallel processing with Rayon

---

## Phase 5: Runtime OS (Weeks 10-12)

### 🐧 Base OS Configuration

- [ ] **OS-001**: Set up mkosi configuration for Fedora IoT base
- [ ] **OS-002**: Configure read-only root filesystem (SquashFS)
- [ ] **OS-003**: Set up tmpfs overlays for /etc, /var, /home
- [ ] **OS-004**: Configure OSTree for immutability
- [ ] **OS-005**: Create partition layout (ESP, root, data)
- [ ] **OS-006**: Configure systemd-boot bootloader
- [ ] **OS-007**: Create initramfs configuration

### 🐧 System Services

- [ ] **OS-008**: Write ollama.service systemd unit
- [ ] **OS-009**: Write rag.service systemd unit
- [ ] **OS-010**: Write kiwix.service systemd unit
- [ ] **OS-011**: Write webui.service systemd unit
- [ ] **OS-012**: Create doomsday-init.service (first-boot setup)
- [ ] **OS-013**: Configure service dependencies and ordering
- [ ] **OS-014**: Set up automatic restart on failure

### 🐧 User Configuration

- [ ] **OS-015**: Create survivor user via sysusers.d
- [ ] **OS-016**: Configure autologin to Wayland session
- [ ] **OS-017**: Set up home directory structure
- [ ] **OS-018**: Configure default locale and timezone handling

---

## Phase 6: Container Services (Weeks 13-15)

### 🐳 Container Infrastructure

- [ ] **CTR-001**: Create base Containerfile patterns
- [ ] **CTR-002**: Set up multi-stage builds for size optimization
- [ ] **CTR-003**: Configure rootless Podman for runtime
- [ ] **CTR-004**: Design volume mount strategy for /data
- [ ] **CTR-005**: Create container network configuration

### 🐳 Ollama Container

- [ ] **CTR-006**: Verify ollama/ollama image works offline
- [ ] **CTR-007**: Configure model path mounting
- [ ] **CTR-008**: Test CPU-only and GPU passthrough modes
- [ ] **CTR-009**: Document NVIDIA container toolkit setup

### 🐳 Kiwix Container

- [ ] **CTR-010**: Create kiwix-serve container or use official
- [ ] **CTR-011**: Configure ZIM file mounting
- [ ] **CTR-012**: Set up library.xml for multi-ZIM serving

### 🤖 RAG Service Container

- [ ] **RAG-001**: Create Python project structure
- [ ] **RAG-002**: Implement FastAPI application scaffold
- [ ] **RAG-003**: Create embedder module (load GGUF model)
- [ ] **RAG-004**: Implement LanceDB retriever
- [ ] **RAG-005**: Create Ollama client wrapper
- [ ] **RAG-006**: Implement RAG query endpoint (POST /query)
- [ ] **RAG-007**: Add SSE streaming for responses
- [ ] **RAG-008**: Implement health check endpoint
- [ ] **RAG-009**: Add source citation in responses
- [ ] **RAG-010**: Create Containerfile for RAG service
- [ ] **RAG-011**: Optimize container size (distroless/alpine)

---

## Phase 7: Web UI (Weeks 16-18)

### 🌐 SvelteKit Setup

- [ ] **UI-001**: Initialize SvelteKit project with static adapter
- [ ] **UI-002**: Configure Tailwind CSS (bundled, no CDN)
- [ ] **UI-003**: Set up offline-first PWA configuration
- [ ] **UI-004**: Bundle all fonts and assets locally

### 🌐 Chat Interface

- [ ] **UI-005**: Create chat layout component
- [ ] **UI-006**: Implement message list with markdown rendering
- [ ] **UI-007**: Create input component with keyboard shortcuts
- [ ] **UI-008**: Implement SSE client for streaming responses
- [ ] **UI-009**: Add source citation display with links
- [ ] **UI-010**: Implement chat history (session-based)

### 🌐 System Status

- [ ] **UI-011**: Create status bar component
- [ ] **UI-012**: Implement service health polling
- [ ] **UI-013**: Add RAM usage display
- [ ] **UI-014**: Create offline indicator

### 🌐 Knowledge Browser

- [ ] **UI-015**: Create Kiwix integration (iframe or link)
- [ ] **UI-016**: Implement navigation between chat and browse
- [ ] **UI-017**: Add keyboard shortcut overlay (Ctrl+K, Ctrl+B, etc.)

### 🌐 Container Build

- [ ] **UI-018**: Create Containerfile for WebUI
- [ ] **UI-019**: Configure nginx/caddy for static serving
- [ ] **UI-020**: Set up reverse proxy configuration

---

## Phase 8: Desktop Environment (Weeks 19-20)

### 🖥️ Wayland Compositor

- [ ] **DE-001**: Configure labwc as default compositor
- [ ] **DE-002**: Create rc.xml with minimal keybindings
- [ ] **DE-003**: Set up autostart for Firefox
- [ ] **DE-004**: Configure window rules (fullscreen browser)
- [ ] **DE-005**: Disable unnecessary compositor features

### 🖥️ Status Bar

- [ ] **DE-006**: Configure Waybar with minimal modules
- [ ] **DE-007**: Add RAM/CPU usage display
- [ ] **DE-008**: Add service status indicators
- [ ] **DE-009**: Style with dark theme

### 🖥️ Browser Configuration

- [ ] **DE-010**: Create Firefox policies.json for kiosk mode
- [ ] **DE-011**: Set homepage to localhost:8080
- [ ] **DE-012**: Disable telemetry and network features
- [ ] **DE-013**: Pre-configure profile with bookmarks

---

## Phase 9: Image Generation (Weeks 21-23)

### 💿 Image Assembly

- [ ] **IMG-001**: Design image generation pipeline
- [ ] **IMG-002**: Implement SquashFS creation for rootfs
- [ ] **IMG-003**: Create data partition assembly
- [ ] **IMG-004**: Pack container images as tarballs
- [ ] **IMG-005**: Generate EFI boot partition
- [ ] **IMG-006**: Create hybrid ISO structure
- [ ] **IMG-007**: Implement raw IMG output format

### 💿 Bootloader

- [ ] **IMG-008**: Configure systemd-boot entries
- [ ] **IMG-009**: Set up kernel command line parameters
- [ ] **IMG-010**: Add boot splash/logo (optional)

### 💿 Builder Command

- [ ] **IMG-011**: Implement `doomsday build` command
- [ ] **IMG-012**: Add compression options (zstd)
- [ ] **IMG-013**: Generate BLAKE3 checksum file
- [ ] **IMG-014**: Generate manifest file with all hashes
- [ ] **IMG-015**: Implement `doomsday verify` command
- [ ] **IMG-016**: Add build reproducibility verification

---

## Phase 10: Testing & Polish (Weeks 24-26)

### ✅ Builder Testing

- [ ] **TEST-001**: Unit tests for configuration parsing
- [ ] **TEST-002**: Unit tests for chunking algorithm
- [ ] **TEST-003**: Integration tests for download manager
- [ ] **TEST-004**: Integration tests for ingestion pipeline
- [ ] **TEST-005**: Mock server for download testing

### ✅ Runtime Testing

- [ ] **TEST-006**: Container compose test environment
- [ ] **TEST-007**: RAG service API tests
- [ ] **TEST-008**: WebUI component tests
- [ ] **TEST-009**: End-to-end boot testing in VM

### ✅ Quality Assurance

- [ ] **QA-001**: Test on various hardware profiles (VM simulation)
- [ ] **QA-002**: Test memory pressure handling
- [ ] **QA-003**: Verify offline operation (no network requests)
- [ ] **QA-004**: Performance benchmarking (boot time, query latency)
- [ ] **QA-005**: USB boot testing on physical hardware

---

## Phase 11: Documentation (Ongoing)

### 📚 User Documentation

- [ ] **DOC-001**: Write README.md with quick start
- [ ] **DOC-002**: Create user guide (building first image)
- [ ] **DOC-003**: Document hardware requirements
- [ ] **DOC-004**: Create troubleshooting guide
- [ ] **DOC-005**: Write FAQ

### 📚 Developer Documentation

- [ ] **DOC-006**: Architecture overview document
- [ ] **DOC-007**: Builder module documentation
- [ ] **DOC-008**: Container service API documentation
- [ ] **DOC-009**: Contributing guidelines
- [ ] **DOC-010**: Release process documentation

---

## Milestones

| Milestone | Target Date | Deliverable |
|-----------|-------------|-------------|
| **M1: CLI Foundation** | Week 4 | Working CLI with init, profile, catalog |
| **M2: Download MVP** | Week 6 | Can download models and ZIM files |
| **M3: Ingestion MVP** | Week 9 | Can generate vector store from ZIM |
| **M4: Runtime MVP** | Week 15 | Bootable image with Ollama + RAG |
| **M5: UI Complete** | Week 18 | Full web interface working |
| **M6: Alpha Release** | Week 23 | End-to-end working system |
| **M7: Beta Release** | Week 26 | Tested, documented, ready for users |

---

## Dependencies & Blockers

| ID | Dependency | Impact | Mitigation |
|----|------------|--------|------------|
| D1 | rust-zim or libzim bindings | Blocks ingestion | Evaluate alternatives, consider C FFI |
| D2 | LanceDB Rust bindings stability | Blocks ingestion | Have Python fallback ready |
| D3 | GGUF embedding in Rust (candle) | Blocks ingestion | Can shell out to llama.cpp |
| D4 | Fedora IoT availability | Blocks OS build | Can use Fedora CoreOS as backup |

---

## Risk Register

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| ZIM parsing complexity | Medium | High | Start early, have fallback to Python |
| Embedding performance on CPU | Medium | Medium | Optimize batch sizes, test early |
| Image size exceeds USB limits | Low | High | Better compression, modular design |
| Model licensing issues | Low | High | Verify all licenses upfront |
| Hardware compatibility | Medium | Medium | Test on multiple systems early |

---

## Notes

- Prioritize the builder utility first — it's the critical path
- Runtime can be developed in parallel once builder scaffolding is done
- Consider creating a "development mode" that skips image generation for faster iteration
- Keep container images as slim as possible to fit on smaller USBs
- All external resources must be verified for offline compatibility

---

*Last Updated: January 18, 2026*
