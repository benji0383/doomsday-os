# Doomsday OS — Technical Specification

> **Version:** 2.0.0  
> **Last Updated:** January 19, 2026  
> **Status:** Draft — Vertical Prototype Complete  

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [System Architecture](#2-system-architecture)
3. [Technology Stack](#3-technology-stack)
4. [Builder Utility Specifications](#4-builder-utility-specifications)
5. [Runtime Environment Specifications](#5-runtime-environment-specifications)
6. [Data Pipeline](#6-data-pipeline)
7. [Hardware Profiles](#7-hardware-profiles)
8. [Security Considerations](#8-security-considerations)
9. [Build Artifacts](#9-build-artifacts)
10. [User Interface](#10-user-interface)

---

## 1. Executive Summary

**Doomsday OS** is a build system that generates custom, bootable, air-gapped operating systems tailored for offline knowledge retrieval and AI-assisted survival guidance. v1.0 supports **live mode** (installable mode in v1.1).

### Core Principles

| Principle | Description |
|-----------|-------------|
| **Offline-First** | Zero network dependency at runtime; all assets bundled |
| **Live Mode** | Immutable live operation (installable in v1.1) |
| **Portable** | Boots from USB on any x86_64 hardware |
| **Resource-Aware** | Adapts to hardware constraints (4GB–64GB+ RAM) |
| **Tiered Capability** | Full AI (8GB+), Kiwix-only (4GB+) modes |
| **Reproducible** | Deterministic builds from configuration |
| **Multi-Interface** | TUI and Web UI with seamless switching |

### System Components

```
┌─────────────────────────────────────────────────────────────────┐
│                     DOOMSDAY OS ARCHITECTURE                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────────────┐      ┌──────────────────────────────┐ │
│  │   BUILDER UTILITY    │      │     RUNTIME ENVIRONMENT      │ │
│  │   (Host Machine)     │ ───► │     (Bootable USB/Install)   │ │
│  └──────────────────────┘      └──────────────────────────────┘ │
│           │                              │                      │
│           ▼                              ▼                      │
│  ┌──────────────────────┐      ┌──────────────────────────────┐ │
│  │ • CLI Interface      │      │ • Immutable/Persistent OS    │ │
│  │ • Hardware Profiler  │      │ • Native systemd Services    │ │
│  │ • Content Selector   │      │ • LLM Inference Engine       │ │
│  │ • Download Manager   │      │ • RAG Service + Kiwix Tools  │ │
│  │ • Ingestion Engine   │      │ • TUI Client (Textual)       │ │
│  │ • Image Generator    │      │ • Web UI (SvelteKit)         │ │
│  └──────────────────────┘      └──────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. System Architecture

### 2.1 Builder Utility (Host-Side)

The builder runs on the user's current machine pre-event. It provides:

1. **CLI Interface** — Command-line tool with Rich output for progress and status
2. **Configuration** — Hardware profiling and model selection
3. **Acquisition** — Downloading models, knowledge bases, and OS components
4. **Processing** — ZIM extraction, embedding generation, vector store creation
5. **Assembly** — Compiling all components into a bootable live image

### 2.2 Runtime Environment (Target-Side)

The runtime boots from USB or installed disk and provides:

1. **Base System** — Minimal Linux distribution (immutable live or persistent install)
2. **Service Layer** — Native systemd services (no container overhead)
3. **Dual Interface** — TUI (Textual) or Web UI, selectable at boot
4. **Tiered Modes** — Full AI mode (8GB+) or Kiwix-only mode (<8GB)

### 2.3 Boot Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| **Live TUI** | Boots to TTY with Textual TUI app | Low-resource, emergency, SSH |
| **Live GUI** | Boots to Wayland with browser | Full graphical experience |

> **Note:** Installable mode with Calamares deferred to v1.1 (high priority).

Boot mode selection via GRUB menu entry (TUI or GUI) with custom Doomsday OS branding.

### 2.4 Service Architecture

```
┌────────────────────────────────────────────────────────────┐
│                    SERVICE TOPOLOGY                        │
│               (Native systemd Services)                    │
├────────────────────────────────────────────────────────────┤
│                                                            │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│   │   WEBUI     │    │    RAG      │    │   KIWIX     │    │
│   │  :8080      │◄──►│  :8000      │◄──►│  :8081      │    │
│   │ (SvelteKit) │    │  (FastAPI)  │    │ (kiwix-     │    │
│   └─────────────┘    └──────┬──────┘    │   serve)    │    │
│                             │           └──────┬──────┘    │
│          ┌──────────────────┼──────────────────┘           │
│          │                  │                              │
│          ▼                  ▼                              │
│   ┌─────────────┐    ┌─────────────┐    ┌───────────────┐  │
│   │  TUI CLIENT │    │   OLLAMA    │    │   LANCEDB     │  │
│   │  (Textual)  │    │   :11434    │    │  (Embedded)   │  │
│   │             │    │   (LLM)     │    │               │  │
│   └─────────────┘    └─────────────┘    └───────────────┘  │
│                             │                              │
│   ┌─────────────────────────▼─────────────────────────┐    │
│   │              SHARED DATA PATHS                    │    │
│   │  /data/models  /data/vectors  /data/zim           │    │
│   └───────────────────────────────────────────────────┘    │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

### 2.5 Operational Modes

The system supports three operational modes based on available RAM:

| Mode | RAM | AI Capability | Services |
|------|-----|---------------|----------|
| **Kiwix Only** | 4-7 GB | None (browse only) | Kiwix-serve |
| **AI Standard** | 8-15 GB | RAG + LLM | Kiwix + Ollama + RAG |
| **AI Enhanced** | 16+ GB | RAG + LLM + Tools | All services + Kiwix Tools |

> **Note:** Users select operational mode during build. Systems with <8GB RAM cannot run LLM inference reliably and are limited to Kiwix browsing.

---

## 3. Technology Stack

### 3.1 Builder Utility

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Language** | Python 3.12+ | Rich ecosystem, official ZIM support, rapid development |
| **CLI Framework** | `Typer` | Modern Click wrapper, auto-generated help, type hints |
| **TUI Framework** | `Textual` | Async, CSS-like styling, vim bindings, gorgeous widgets |
| **HTTP Client** | `httpx` | Async downloads with resume support |
| **Hashing** | `blake3` | Fast integrity verification |
| **ZIM Processing** | `libzim` | Official OpenZIM bindings, production-proven |
| **Embeddings** | `fastembed` | Fast ONNX-based embeddings, GPU-accelerated when available |
| **GPU Acceleration** | CUDA / MPS | Auto-detected for ingestion phase |
| **Vector Database** | `lancedb` | Embedded, file-based, hybrid search (vector + BM25) |
| **Configuration** | `Pydantic` + `TOML` | Type-safe config with validation |
| **Distribution** | `pip` / `pipx` | Standard Python packaging (PyInstaller for builder only) |
| **Image Building** | `mkosi` / shell scripts | Reproducible image generation |

### 3.2 Runtime Environment

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Base OS** | Fedora IoT / Universal Blue | Immutable by design, OSTree-based, excellent hardware support |
| **Init System** | systemd | Standard, reliable service management |
| **Memory Compression** | zram-generator | Effectively extends RAM via compression |
| **Python Runtime** | python-build-standalone | Bundled Python 3.12, isolated from system Python |
| **Desktop (GUI mode)** | labwc + Waybar | Lightweight Wayland compositor |
| **Terminal** | foot | Fast, minimal Wayland terminal |
| **Browser** | Firefox ESR | Reliable, offline-capable |
| **Bootloader** | GRUB | Custom branding, TUI/GUI menu |

#### Python Environment Strategy

The runtime uses a **bundled Python interpreter** (`python-build-standalone`) rather than the system Python or PyInstaller binaries:

```
/opt/doomsday/
├── python/                    # Standalone Python 3.12 (python-build-standalone)
│   ├── bin/python3
│   └── lib/python3.12/
├── venv/                      # Virtual environment using bundled Python
│   ├── bin/
│   │   ├── doomsday-rag
│   │   └── doomsday-tui
│   └── lib/python3.12/site-packages/
└── src/                       # Application source (for debugging)
```

**Rationale:**
- **Isolation:** No dependency on Fedora's Python version or updates
- **Debugging:** Source code available for emergency fixes
- **RAM Efficiency:** Shared libraries between services (unlike PyInstaller)
- **Reproducibility:** Exact same Python version regardless of base OS updates

### 3.3 AI Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **LLM Server** | Ollama | Simple API, model management, CPU/GPU support |
| **Vector Database** | LanceDB | Embedded, file-based, fast, no server required |
| **Embedding Model** | `nomic-embed-text-v1.5` (ONNX) | High quality, runs on CPU, Apache 2.0 license |
| **Re-ranker** | Cross-Encoder (ONNX) | Improves retrieval quality on small models |
| **LLM Models** | Mistral 7B / Llama 3.2 3B (GGUF) | Tiered options based on hardware |
| **Tool Calling** | `instructor` / `outlines` | Structured output for Kiwix tool use |
| **RAG Framework** | Custom FastAPI + LanceDB | Lightweight, purpose-built |
| **Kiwix Tools** | LLM Tool Calling | Allows LLM to search Kiwix autonomously |

### 3.4 Knowledge Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Knowledge Format** | OpenZIM (.zim) | Compressed, indexed, standard format |
| **ZIM Server** | Kiwix-serve | Battle-tested, low resource usage |
| **ZIM Processing** | `libzim` (Python) | Official bindings, streaming extraction |
| **Model Format** | GGUF (LLM), ONNX (Embeddings) | Optimized for respective use cases |

### 3.5 User Interfaces

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Runtime TUI** | Textual | Same framework as builder, vim-like bindings |
| **Web Framework** | SvelteKit (static) | Fast, minimal JS, SSG for offline |
| **CSS** | Tailwind CSS (bundled) | Utility-first, all assets embedded |
| **Web Server** | FastAPI (uvicorn) | Serves static WebUI + RAG API |
| **API** | REST / SSE | Simple, streaming support |

---

## 4. Builder Utility Specifications

### 4.1 Requirements

#### REQ-BUILD-001: Platform Support
- **SHALL** run on Linux (x86_64)
- **SHALL** be installable via `pip` / `pipx`
- **MAY** support additional distribution formats (determined during development)

> **Note:** Cross-platform (Windows/macOS) and aarch64 support deferred to v1.1.

#### REQ-BUILD-002: User Interface
- **SHALL** provide CLI with Rich output (progress bars, tables, panels)
- **SHALL** support interactive prompts for guided setup
- **SHALL** be fully scriptable with CLI flags (no interactivity required)
- **SHALL** display real-time progress for long operations

#### REQ-BUILD-003: Hardware Profiler
- **SHALL** accept hardware specifications via CLI flags or interactive prompts
- **SHALL** detect host system specifications automatically (optional)
- **SHALL** detect host GPU (NVIDIA/AMD/Intel) for accelerated ingestion
- **SHALL** recommend appropriate model quantization based on target RAM
- **SHALL** recommend operational mode (Kiwix-only for <8GB, AI for 8GB+)
- **SHALL** recommend embedding model based on target hardware

#### REQ-BUILD-004: Content Selection
- **SHALL** present a catalog of available knowledge modules in TUI
- **SHALL** allow selection of modules for ZIM browsing (Kiwix)
- **SHALL** allow selection of modules for RAG ingestion (optional, requires 8GB+ target)
- **SHALL** allow "Kiwix-only" mode (no LLM, no RAG, no ingestion)
- **SHALL** calculate total storage requirements before download
- **SHALL** show visual breakdown of space usage
- **SHALL** warn about ingestion time for large knowledge bases

#### REQ-BUILD-005: Download Manager
- **SHALL** support resumable downloads (HTTP Range requests)
- **SHALL** verify integrity via BLAKE3 checksums
- **SHALL** support parallel downloads with configurable concurrency
- **SHALL** display progress with ETA and transfer speed in TUI
- **SHALL** retry failed downloads with exponential backoff

#### REQ-BUILD-006: Ingestion Engine
- **SHALL** be optional (skip for Kiwix-only builds)
- **SHALL** extract text from ZIM files using `libzim`
- **SHALL** stream articles without full extraction to disk
- **SHALL** chunk text with configurable size and overlap
- **SHALL** compute embeddings using `fastembed` (ONNX models)
- **SHALL** utilize host GPU (CUDA/MPS) when available for faster ingestion
- **SHALL** store embeddings in LanceDB format
- **SHALL** support incremental ingestion (skip already processed)
- **SHALL** display progress during ingestion in TUI with time estimates

#### REQ-BUILD-007: Image Generator
- **SHALL** assemble bootable ISO/IMG from components
- **SHALL** support Live mode image variant
- **SHALL** support multiple image types (Kiwix-only, AI-enabled)
- **SHALL** include all selected models and data
- **SHALL** configure autostart services and GRUB boot menu
- **SHALL** include custom Doomsday OS branding (GRUB theme, boot logo)
- **SHALL** produce reproducible images from same inputs
- **SHALL** support output formats: ISO (hybrid), raw IMG

> **Note:** Installable mode deferred to v1.1.

### 4.2 Configuration Schema

```toml
# doomsday.toml - Build Configuration

[target]
ram_gb = 16
gpu = "nvidia-rtx-3060"  # or "none", "amd-rx-6700", "intel-arc"
storage_gb = 128
mode = "ai-standard"     # "kiwix-only", "ai-standard", "ai-enhanced"

[builder]
# Host GPU for accelerated ingestion (auto-detected if not set)
host_gpu = "auto"        # "auto", "cuda", "mps", "none"

[models]
# Only required for ai-standard and ai-enhanced modes
llm = "mistral-7b-instruct-v0.3-Q4_K_M"  # GGUF format
embedder = "nomic-embed-text-v1.5"        # ONNX format
reranker = "ms-marco-MiniLM-L-6-v2"       # ONNX cross-encoder

[knowledge]
# Modules for AI ingestion (RAG) - only for ai-* modes
rag = [
    "wikipedia-medicine",
    "wikipedia-survival",
    "stackexchange-outdoors",
    "wikihow-first-aid",
]

# Modules for direct browsing only (all modes)
browse = [
    "wikipedia-en-all",
    "gutenberg-en",
    "wikibooks-en",
]

[build]
output = "./doomsday-os.iso"
image_variant = "ai-enabled"  # "kiwix-only" or "ai-enabled"
default_interface = "tui"    # "tui" or "gui" (GRUB default selection)
compression = "zstd"
locale = "en_US.UTF-8"
timezone = "UTC"

[ai]
tool_calling = true          # Enable LLM tool calling for Kiwix
```

### 4.3 CLI Interface

```
doomsday 1.0.0
Build your survival OS

USAGE:
    doomsday [OPTIONS] <COMMAND>

COMMANDS:
    init        Create a new configuration file (interactive)
    profile     Detect or configure target hardware
    catalog     List available knowledge modules
    download    Download selected assets
    ingest      Process knowledge for RAG
    build       Generate bootable image
    verify      Verify existing image integrity
    help        Print help information

OPTIONS:
    -c, --config <FILE>    Configuration file [default: doomsday.toml]
    -v, --verbose          Increase logging verbosity
    -q, --quiet            Suppress non-error output
    -j, --jobs <N>         Parallel job count [default: 4]
    -y, --yes              Skip confirmation prompts
    -h, --help             Print help
    -V, --version          Print version

EXAMPLES:
    doomsday init                    # Create config via prompts
    doomsday profile --ram 16        # Set target RAM manually
    doomsday catalog --rag           # Show RAG-recommended modules
    doomsday download --resume       # Download with resume
    doomsday build --output my.iso   # Build image
```

### 4.4 Interactive Prompts

The CLI uses Rich prompts for interactive mode:

| Prompt Type | Use Case |
|-------------|----------|
| **Confirm** | Yes/no decisions (overwrite file, start download) |
| **Select** | Choose from list (model selection, hardware profile) |
| **Multi-select** | Toggle multiple items (knowledge modules) |
| **Input** | Free-form text (output path, custom values) |
| **Progress** | Long operations (download, ingestion, build) |

All prompts can be bypassed with CLI flags for scripted/automated builds.

---

## 5. Runtime Environment Specifications

### 5.1 Requirements

#### REQ-RUNTIME-001: Boot Mode
- **SHALL** support Live mode with read-only root filesystem
- **SHALL** allow boot mode selection (TUI/GUI) via GRUB menu
- **SHALL** display custom Doomsday OS branding in GRUB and boot splash

> **Note:** Installable mode with Calamares installer deferred to v1.1 (high priority).

#### REQ-RUNTIME-002: TUI Interface
- **SHALL** provide Textual-based TUI as alternative to web UI
- **SHALL** support vim-like keybindings for navigation
- **SHALL** connect to same RAG API as web UI
- **SHALL** render markdown responses with syntax highlighting
- **SHALL** provide hotkey to switch to GUI mode (`F12` or `:gui`)

#### REQ-RUNTIME-003: Native Services
- **SHALL** start all services via systemd units
- **SHALL** run services natively (no container overhead for live USB performance)
- **SHALL** share data paths between services (/data)
- **SHALL** restart failed services automatically
- **SHALL** conditionally start services based on operational mode

#### REQ-RUNTIME-004: Offline Operation
- **SHALL** function with zero network connectivity
- **SHALL** include all assets locally (fonts, CSS, JS)
- **SHALL** not attempt network requests at runtime

#### REQ-RUNTIME-005: Resource Management
- **SHALL** allocate minimum resources to DE/TUI
- **SHALL** prioritize RAM for LLM inference
- **SHALL** support memory pressure handling

### 5.2 GRUB Configuration

Custom GRUB theme with Doomsday branding and TUI/GUI selection:

```bash
# /boot/grub/grub.cfg (generated)
set default=0
set timeout=10

# Load custom theme
set theme=/boot/grub/themes/doomsday/theme.txt

menuentry "Doomsday OS - Terminal Interface (TUI)" --class doomsday {
    linux /boot/vmlinuz root=live:LABEL=DOOMSDAY ro rd.live.image doomsday.interface=tui
    initrd /boot/initramfs.img
}

menuentry "Doomsday OS - Graphical Interface (GUI)" --class doomsday {
    linux /boot/vmlinuz root=live:LABEL=DOOMSDAY ro rd.live.image doomsday.interface=gui
    initrd /boot/initramfs.img
}
```

### 5.3 Boot Sequence

```
┌─────────────────────────────────────────────────────────────┐
│                      BOOT SEQUENCE                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  1. UEFI/BIOS → GRUB (custom Doomsday branding)             │
│                      │                                      │
│  2. Kernel + initramfs loaded                               │
│     Mode selected from GRUB menu (TUI or GUI)               │
│                      │                                      │
│  3. Root filesystem mounted                                 │
│     Live: SquashFS (read-only)                              │
│                      │                                      │
│  4. systemd initializes                                     │
│         │                                                   │
│         ├─► Enable zram (memory compression)                │
│         │                                                   │
│         ├─► Mount data partition (/data)                    │
│         │                                                   │
│         ├─► Start services (conditional on op-mode)         │
│         │      ├─► kiwix.service (always)                   │
│         │      ├─► ollama.service (if AI mode)              │
│         │      ├─► rag.service (if AI mode)                 │
│         │      └─► webui.service (if GUI mode)              │
│         │                                                   │
│         └─► Start interface                                 │
│              ├─► TUI mode: doomsday-tui.service             │
│              └─► GUI mode: labwc + Firefox                  │
│                                                             │
│  [ SYSTEM READY - ~30 seconds on SSD (no container I/O) ]   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 5.4 Directory Structure

```
/
├── boot/                    # Bootloader, kernel, initramfs
├── usr/                     # System binaries (SquashFS in live mode)
│   └── bin/
│       ├── ollama           # LLM server binary
│       ├── kiwix-serve      # ZIM server binary
│       ├── doomsday-rag     # RAG service binary
│       └── doomsday-tui     # TUI client binary
├── etc/                     # System configuration
├── var/                     # Runtime state
├── tmp/                     # Temporary files (tmpfs)
├── home/survivor/           # User home
│
└── data/                    # Data partition
    ├── models/
    │   ├── llm/
    │   │   └── mistral-7b-instruct-v0.3-Q4_K_M.gguf
    │   ├── embedder/
    │   │   └── nomic-embed-text-v1.5/  # ONNX model directory
    │   └── reranker/
    │       └── ms-marco-MiniLM-L-6-v2/ # ONNX cross-encoder
    ├── vectors/
    │   └── knowledge.lance/
    └── zim/
        ├── wikipedia-medicine.zim
        └── wikipedia-survival.zim
```

### 5.5 Service Definitions

All services run natively via systemd (no containers) for minimal boot time and RAM overhead.

#### Ollama Service
```ini
# /etc/systemd/system/ollama.service
[Unit]
Description=Ollama LLM Server
After=data.mount
ConditionPathExists=/data/models/llm

[Service]
Type=simple
Environment=OLLAMA_MODELS=/data/models/llm
ExecStart=/usr/bin/ollama serve
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

#### RAG Service
```ini
# /etc/systemd/system/rag.service
[Unit]
Description=RAG Service (FastAPI + LanceDB + Kiwix Tools)
After=ollama.service kiwix.service
Wants=ollama.service

[Service]
Type=simple
Environment=OLLAMA_HOST=http://localhost:11434
Environment=LANCEDB_PATH=/data/vectors/knowledge.lance
Environment=EMBEDDER_PATH=/data/models/embedder
Environment=RERANKER_PATH=/data/models/reranker
Environment=KIWIX_HOST=http://localhost:8081
ExecStart=/usr/bin/doomsday-rag --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

#### WebUI Service
```ini
# /etc/systemd/system/webui.service
[Unit]
Description=Doomsday WebUI (FastAPI static server)
After=rag.service

[Service]
Type=simple
Environment=WEBUI_PATH=/opt/doomsday/webui
ExecStart=/opt/doomsday/venv/bin/uvicorn doomsday.webui:app --host 0.0.0.0 --port 8080
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

#### TUI Service
```ini
# /etc/systemd/system/doomsday-tui.service
[Unit]
Description=Doomsday TUI Interface
After=rag.service
Requires=rag.service
ConditionKernelCommandLine=doomsday.interface=tui

[Service]
Type=simple
User=survivor
ExecStart=/usr/bin/doomsday-tui
StandardInput=tty
StandardOutput=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
```

### 5.6 Mode Switching

From TUI, user can switch to GUI mode:
- Press `F12` or type `:gui` command
- Triggers: `systemctl start labwc-session.target`
- Opens Firefox to `http://localhost:8080`

From GUI, user can return to TUI:
- Keyboard shortcut `Super+T` or terminal command
- Triggers: `systemctl stop labwc-session.target`

### 5.7 Graceful Degradation & Error Handling

> **Core Principle:** The user must ALWAYS know what's happening. Silent failures are forbidden.

The system handles failures with full transparency:

```
┌─────────────────────────────────────────────────────────────────┐
│                   GRACEFUL DEGRADATION HIERARCHY                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  FULL CAPABILITY                                                │
│  ├── Hybrid RAG (Vector + BM25) + Re-ranking + LLM              │
│  │                                                              │
│  │   ▼ If re-ranker fails/times out                             │
│  │                                                              │
│  ├── RAG without re-ranking                                     │
│  │   [!] "Re-ranker unavailable, results may be less precise"   │
│  │                                                              │
│  │   ▼ If vector search fails                                   │
│  │                                                              │
│  ├── BM25 keyword search only + LLM                             │
│  │   [!] "Semantic search unavailable, using keyword matching"  │
│  │                                                              │
│  │   ▼ If LLM fails/OOMs                                        │
│  │                                                              │
│  ├── Direct Kiwix search (no LLM)                               │
│  │   [!] "LLM offline. Showing Kiwix search results directly"   │
│  │                                                              │
│  │   ▼ If Kiwix fails                                           │
│  │                                                              │
│  └── Error state with diagnostics                               │
│      [!!] "All services offline. Run :diagnostics for details"  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Error Display Requirements:**
- Errors shown inline in TUI/WebUI, never hidden
- Service status always visible in status bar
- Failed queries show exactly WHY they failed
- Recovery suggestions provided (e.g., ":restart rag", ":kiwix" fallback)
- Log viewer accessible via `:logs` command

**Specific Failure Handling:**

| Failure | User Sees | Auto-Recovery |
|---------|-----------|---------------|
| LLM timeout (>60s) | "LLM taking too long. [Retry] [Cancel] [Kiwix]" | None (user choice) |
| LLM OOM | "LLM ran out of memory. Restarting with reduced context..." | Restart with smaller context |
| Vector search empty | "No semantic matches. Trying keyword search..." | Auto-fallback to BM25 |
| Kiwix unreachable | "Kiwix server not responding. [Restart Service]" | Auto-restart once |
| Re-ranker slow | "Re-ranking... (taking longer than usual)" | Show progress, don't timeout |

---

## 6. Data Pipeline

### 6.1 Ingestion Flow

```
┌──────────────────────────────────────────────────────────────────┐
│                    INGESTION PIPELINE                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────────┐    │
│  │  ZIM    │    │ libzim  │    │ Chunker │    │  fastembed  │    │
│  │  Files  │───►│ Stream  │───►│ (512t)  │───►│   (ONNX)    │    │
│  └─────────┘    └─────────┘    └─────────┘    └───────┬─────┘    │
│                                                       │          │
│                 No disk extraction needed!            │          │
│                 Articles streamed in memory           ▼          │
│                                              ┌─────────────────┐ │
│                                              │    LanceDB      │ │
│                                              │  Vector Store   │ │
│                                              └─────────────────┘ │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### 6.2 Chunking Strategy

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Chunk Size | 512 tokens | Optimal for embedding models |
| Overlap | 64 tokens | Context continuity |
| Separator | Paragraph/Section | Semantic boundaries |
| Min Chunk | 100 tokens | Avoid fragments |

### 6.3 RAG Query Flow (Hybrid Search)

The RAG pipeline uses **hybrid search** combining semantic (vector) and lexical (BM25) retrieval. This dramatically improves results for specific technical terms (e.g., drug names, scientific terminology) that pure vector search can miss.

```
┌──────────────────────────────────────────────────────────────────┐
│                 RAG QUERY FLOW (HYBRID SEARCH)                   │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  User Query: "What is the dosage for Amoxicillin?"               │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  1. EMBED QUERY (fastembed / ONNX)                          │ │
│  │     nomic-embed-text → [0.12, -0.34, 0.56, ...]             │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│              ┌────────────┴────────────┐                         │
│              ▼                         ▼                         │
│  ┌──────────────────────┐  ┌──────────────────────┐              │
│  │  2a. VECTOR SEARCH   │  │  2b. BM25 SEARCH     │              │
│  │  (LanceDB ANN)       │  │  (Tantivy FTS)       │              │
│  │  Top-K = 15          │  │  Top-K = 15          │              │
│  │  Semantic similarity │  │  Exact term matching │              │
│  └──────────┬───────────┘  └──────────┬───────────┘              │
│              │                         │                         │
│              └────────────┬────────────┘                         │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  3. MERGE & DEDUPLICATE                                     │ │
│  │     Union of results, remove duplicates → ~20-25 chunks     │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  4. RE-RANKING (Cross-Encoder / ONNX)                       │ │
│  │     Score each chunk against query, keep top 3-5            │ │
│  │     Target latency: <2 seconds on CPU                       │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  5. CONTEXT ASSEMBLY                                        │ │
│  │     [chunk1] + [chunk2] + [chunk3] → Context Window         │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  6. LLM GENERATION (Ollama)                                 │ │
│  │     System: "You are a survival expert..."                  │ │
│  │     Context: [retrieved chunks]                             │ │
│  │     Tools: [optional, if enabled]                           │ │
│  │     Query: "What is the dosage for Amoxicillin?"            │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  Response: "Amoxicillin dosage depends on the condition..."      │
│  + Source citations with ZIM article links                       │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

**Why Hybrid Search?**
- Vector search excels at semantic meaning ("heart attack" → "myocardial infarction")
- BM25 excels at exact terms ("Amoxicillin" → exact match, not "antibiotic")
- Combined, they catch both conceptual and specific queries
- LanceDB supports both via built-in Tantivy integration

### 6.4 Kiwix Tools (Optional LLM Tool Calling)

> **Important Feature:** Tool calling allows the LLM to autonomously search Kiwix when RAG retrieval is insufficient or when running in "AI without pre-computed embeddings" mode. This is implemented using Python tool-calling libraries (e.g., `instructor`, `outlines`, or native Ollama tools).

The LLM can autonomously search and retrieve information from Kiwix when:
- RAG retrieval doesn't find relevant results
- User asks for something outside the vector store
- LLM needs additional context during generation
- Running in AI mode without pre-computed embeddings (tool calling is the primary retrieval method)

| Tool | Description | Parameters |
|------|-------------|------------|
| `kiwix_search` | Full-text search across ZIM files | `query: str`, `limit: int` |
| `kiwix_article` | Retrieve full article by path | `zim: str`, `path: str` |
| `kiwix_suggest` | Get article suggestions | `prefix: str`, `limit: int` |

**Configuration:**
```toml
[ai]
tool_calling = true   # Enabled by default for AI modes
# Recommended models: Mistral 7B Instruct v0.3+, Llama 3.2 3B+
```

**Tool Calling Modes:**
- **AI with RAG:** Tool calling supplements hybrid search when results are insufficient
- **AI without RAG:** Tool calling is the PRIMARY retrieval method (no pre-computed embeddings)
- **Kiwix-only:** No LLM, no tool calling (browse only)

**Implementation:** Uses Python libraries (`instructor` or `outlines`) for structured output, with fallback to regex parsing if needed.

---

## 7. Hardware Profiles

### 7.1 Profile Definitions

| Profile | RAM | GPU | Mode | LLM | Context | Use Case |
|---------|-----|-----|------|-----|---------|----------|
| **Kiwix Only** | 4-7 GB | None | kiwix-only | None | N/A | Old laptops, low-resource systems |
| **AI Standard** | 8-12 GB | None | ai-standard | Llama 3.2 3B Q5_K_M | 4096 | Average laptop |
| **AI Enhanced** | 16-24 GB | None | ai-enhanced | Mistral 7B Q4_K_M | 8192 | Modern laptop/desktop |
| **AI Performance** | 16+ GB | NVIDIA 6GB+ | ai-enhanced | Mistral 7B Q5_K_M | 16384 | Gaming laptop/desktop |
| **AI Maximum** | 32+ GB | NVIDIA 12GB+ | ai-enhanced | Mistral 7B Q8_0 | 32768 | Workstation |

> **Important:** Systems with <8GB RAM are limited to **Kiwix Only** mode. LLM inference requires minimum 8GB RAM for reliable operation.

### 7.2 Model Specifications

#### LLM Models (GGUF Format)

| Model | Parameters | Quantization | Size | Min RAM | Quality |
|-------|------------|--------------|------|---------|---------|
| Llama 3.2 | 3B | Q5_K_M | 2.4 GB | 8 GB | Good |
| Mistral 7B v0.3 | 7B | Q4_K_M | 4.1 GB | 12 GB | Excellent |
| Mistral 7B v0.3 | 7B | Q5_K_M | 4.8 GB | 16 GB | Excellent+ |
| Mistral 7B v0.3 | 7B | Q8_0 | 7.2 GB | 24 GB | Best |

> **Note:** Phi-3 removed from recommendations. While it fits in 4GB, system overhead makes reliable operation infeasible on live USB.

#### Embedding Models (ONNX Format)

| Model | Dimensions | Size | Speed | Quality |
|-------|------------|------|-------|---------|
| all-MiniLM-L6-v2 | 384 | 90 MB | Fast | Good |
| nomic-embed-text-v1.5 | 768 | 280 MB | Medium | Excellent |
| BGE-small-en-v1.5 | 384 | 130 MB | Fast | Good |
| BGE-m3 | 1024 | 1.2 GB | Slow | Best |

#### Re-ranker Models (ONNX Cross-Encoders)

| Model | Size | Speed | Purpose |
|-------|------|-------|---------|
| ms-marco-MiniLM-L-6-v2 | 80 MB | Fast | Re-rank retrieved chunks |
| ms-marco-TinyBERT-L-2 | 17 MB | Very Fast | Lightweight alternative |

> **Re-ranking:** Retrieve 20 chunks via vector search, score each with cross-encoder, feed top 3-5 to LLM. Dramatically improves quality on small models.

### 7.3 Storage Requirements

| Component | Kiwix Only | AI Standard | AI Full |
|-----------|------------|-------------|---------|
| Base OS | 2 GB | 2 GB | 2 GB |
| Python Runtime (bundled) | 0.3 GB | 0.3 GB | 0.3 GB |
| Services + Source | 0.2 GB | 0.5 GB | 0.5 GB |
| LLM Model | - | 2.5 GB | 8 GB |
| Embedder + Re-ranker | - | 0.4 GB | 0.4 GB |
| Vector Store | - | 5 GB | 20 GB |
| ZIM Files (Browse) | 5 GB | 50 GB | 100 GB |
| ZIM Files (RAG-ingested) | - | 2 GB | 10 GB |
| **Total** | **~8 GB** | **~63 GB** | **~141 GB** |

### 7.3.1 RAG vs Browse-Only Knowledge Modules

Not all ZIM files need to be ingested into the vector store. Large archives like Wikipedia En All (95GB) would produce massive vector stores (~100GB+) and take hours to ingest.

**Strategy: Curated RAG + Comprehensive Browse**

| Module | RAG Ingest | Browse | Rationale |
|--------|------------|--------|----------|
| `wikipedia-medicine` | ✓ | ✓ | Critical, curated medical info |
| `wikipedia-survival` | ✓ | ✓ | Core survival knowledge |
| `stackexchange-outdoors` | ✓ | ✓ | Practical Q&A format |
| `wikihow-first-aid` | ✓ | ✓ | Step-by-step procedures |
| `wikipedia-en-all` | ✗ | ✓ | Too large for RAG, browse via Kiwix |
| `gutenberg-en` | ✗ | ✓ | Books don't need semantic search |
| `wikibooks-en` | ✗ | ✓ | Browse-oriented content |

**Builder UI allows users to:**
- Select which modules to include (browse-only)
- Select which modules to RAG-ingest (subset of above)
- See estimated vector store size before ingestion
- Skip ingestion entirely for Kiwix-only builds

**Vector Store Size Estimation:**
- ~1GB vector store per 10GB of source ZIM (after chunking + embedding)
- Wikipedia Medicine (1.2GB) → ~150MB vectors
- Wikipedia Survival (800MB) → ~100MB vectors
- Full Wikipedia En All (95GB) → ~10GB vectors (NOT recommended)

---

## 8. Security Considerations

### 8.1 Threat Model

| Threat | Mitigation |
|--------|------------|
| Physical theft of USB | No persistent user data; sensitive info stays in RAM |
| Malicious boot environment | Secure Boot support (optional) |
| Supply chain attacks | Reproducible builds, checksum verification |
| Model prompt injection | Input sanitization, system prompt hardening |

### 8.2 Security Features

- **Read-only filesystem** — Prevents persistent compromise
- **No network stack** — No remote attack surface at runtime
- **Minimal attack surface** — Only essential services run
- **No persistent storage** — Secrets cleared on reboot
- **Verified boot** — Checksums embedded in bootloader

---

## 9. Build Artifacts

### 9.1 Output Formats

| Format | Extension | Use Case |
|--------|-----------|----------|
| Hybrid ISO | `.iso` | USB or optical media |
| Raw Image | `.img` | Direct USB write |
| Compressed | `.iso.zst` | Distribution |

### 9.2 Image Variants

| Variant | Contents | Size (est.) | Use Case |
|---------|----------|-------------|----------|
| **Kiwix-Only** | Base OS + ZIM files | ~10-100 GB | Low-RAM systems, pure browsing |
| **AI-Enabled** | Base OS + ZIM + LLM + Embedder + Vectors | ~60-150 GB | Full AI experience |

### 9.3 Image Layout

```
doomsday-os.iso
├── EFI/
│   └── BOOT/
│       └── BOOTX64.EFI      # GRUB EFI binary
├── boot/
│   ├── grub/                # GRUB bootloader
│   │   ├── grub.cfg         # Boot menu (TUI/GUI selection)
│   │   ├── themes/          # Custom Doomsday branding
│   │   └── fonts/
│   ├── vmlinuz              # Linux kernel
│   └── initramfs.img        # Initial ramdisk
├── LiveOS/
│   └── rootfs.img           # SquashFS root filesystem
│                            # Contains /usr with native binaries
└── data/
    ├── models/              # LLM, embedding, and re-ranker models
    ├── vectors/             # LanceDB vector store (if AI mode)
    └── zim/                 # Knowledge ZIM files
```

### 9.4 Integrity Verification

```
doomsday-os.iso.blake3       # BLAKE3 checksum
doomsday-os.iso.manifest     # File listing with individual hashes
doomsday-os.iso.sig          # Optional GPG signature
```

---

## 10. User Interface

### 10.1 Dual Interface Architecture

The system supports two primary interfaces, both connecting to the same RAG API:

```
┌─────────────────────────────────────────────────────────────────┐
│                    INTERFACE ARCHITECTURE                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────────┐              ┌──────────────────┐         │
│   │   TUI CLIENT    │              │    WEB CLIENT    │         │
│   │   (Textual)     │              │   (SvelteKit)    │         │
│   │                 │              │                  │         │
│   │  • Terminal     │              │  • Browser       │         │
│   │  • Vim bindings │              │  • Rich UI       │         │
│   │  • Low resource │              │  • Touch-friendly│         │
│   │  • SSH-able     │              │  • Visual        │         │
│   └────────┬────────┘              └────────┬─────────┘         │
│            │                                │                   │
│            └──────────┬─────────────────────┘                   │
│                       │                                         │
│                       ▼                                         │
│            ┌─────────────────────┐                              │
│            │     RAG API         │                              │
│            │   (FastAPI :8000)   │                              │
│            │                     │                              │
│            │  POST /query        │                              │
│            │  GET  /health       │                              │
│            │  GET  /sources      │                              │
│            └─────────────────────┘                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 10.2 TUI Interface

The TUI is built with Textual and provides a full-featured terminal experience.

```
┌─────────────────────────────────────────────────────────────────┐
│  🛡️ DOOMSDAY OS                                    [F1:Help] 🔒 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ╭─────────────────────────────────────────────────────────────╮│
│  │                                                             ││
│  │  > How do I purify water in an emergency?                   ││
│  │                                                             ││
│  │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  ││
│  │                                                             ││
│  │  There are several effective methods to purify water:       ││
│  │                                                             ││
│  │    1. **Boiling** - Heat water to a rolling boil for        ││
│  │       at least 1 minute (3 minutes above 6,500 ft)          ││
│  │                                                             ││
│  │    2. **Chemical Treatment** - Use water purification       ││
│  │       tablets (iodine or chlorine dioxide)                  ││
│  │                                                             ││
│  │    3. **Filtration** - DIY filter with layers of:           ││
│  │       • Gravel (top)                                        ││
│  │       • Sand (middle)                                       ││
│  │       • Charcoal (bottom)                                   ││
│  │                                                             ││
│  │  ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄  ││
│  │  📚 [1] Wikipedia: Water Purification                       ││
│  │  📚 [2] WikiHow: Emergency Water Treatment                  ││
│  │                                                             ││
│  ╰─────────────────────────────────────────────────────────────╯│
│                                                                 │
│  ╭─────────────────────────────────────────────────────────────╮│
│  │ >                                                           ││
│  ╰─────────────────────────────────────────────────────────────╯│
│                                                                 │
│  [j/k] Navigate  [/] Search  [:gui] Switch to GUI  [q] Quit     │
│  ● LLM ● RAG ● Kiwix                          RAM: 4.2/16 GB    │
└─────────────────────────────────────────────────────────────────┘
```

### 10.3 TUI Keybindings (Vim-Style)

| Category | Key | Action |
|----------|-----|--------|
| **Navigation** | `j` / `↓` | Scroll down |
| | `k` / `↑` | Scroll up |
| | `g` / `Home` | Go to top |
| | `G` / `End` | Go to bottom |
| | `Ctrl+d` | Half page down |
| | `Ctrl+u` | Half page up |
| **Search** | `/` | Start search |
| | `n` | Next match |
| | `N` | Previous match |
| | `Esc` | Clear search |
| **Actions** | `Enter` | Send message |
| | `o` | Open source [N] in Kiwix |
| | `y` | Yank (copy) response |
| | `r` | Regenerate response |
| **Commands** | `:gui` | Switch to GUI mode |
| | `:kiwix` | Open Kiwix browser |
| | `:clear` | Clear chat history |
| | `:help` | Show help |
| | `:q` | Quit |
| **Panels** | `Tab` | Cycle focus |
| | `1` | Focus chat |
| | `2` | Focus sources |
| | `?` | Toggle help panel |

### 10.4 Web Interface

The web UI provides a richer graphical experience via SvelteKit.

#### Features
- **Chat Interface** — Conversational AI with RAG-enhanced responses
- **Source Citations** — Clickable links to source documents
- **Knowledge Browser** — Integrated Kiwix for browsing ZIM files
- **System Status** — Health indicators for all services
- **Offline Indicator** — Visual confirmation of air-gapped operation
- **Responsive** — Works on various screen sizes

### 10.5 Web Interface Mockup

```
┌─────────────────────────────────────────────────────────────────┐
│  🛡️ DOOMSDAY OS                             [Kiwix] [Status] 🔒 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                                                           │  │
│  │  👤 How do I purify water in an emergency?                │  │
│  │                                                           │  │
│  │  🤖 There are several effective methods to purify water:  │  │
│  │                                                           │  │
│  │     1. **Boiling** - Heat water to a rolling boil for     │  │
│  │        at least 1 minute (3 minutes above 6,500 ft)       │  │
│  │                                                           │  │
│  │     2. **Chemical Treatment** - Use water purification    │  │
│  │        tablets (iodine or chlorine dioxide)               │  │
│  │                                                           │  │
│  │     3. **Filtration** - DIY filter with layers of:        │  │
│  │        - Gravel (top)                                     │  │
│  │        - Sand (middle)                                    │  │
│  │        - Charcoal (bottom)                                │  │
│  │                                                           │  │
│  │     📚 Sources: [Wikipedia: Water Purification]           │  │
│  │                 [WikiHow: Emergency Water Treatment]      │  │
│  │                                                           │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  Ask anything...                              [Send] 📤   │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ────────────────────────────────────────────────────────────── │
│  ● LLM Ready  ● RAG Ready  ● Kiwix Ready     RAM: 4.2/16 GB     │
└─────────────────────────────────────────────────────────────────┘
```

### 10.6 Keyboard Shortcuts (Web UI)

| Shortcut | Action |
|----------|--------|
| `Ctrl+K` | Focus search/chat |
| `Ctrl+B` | Open Kiwix browser |
| `Ctrl+S` | View system status |
| `Ctrl+T` | Switch to TUI mode (if in terminal-capable env) |
| `Escape` | Clear current input |

---

## Appendix Y: Deferred to v1.1 (High Priority)

| Feature | Description | Priority |
|---------|-------------|----------|
| **Calamares Installer** | Installable mode with persistent storage, user data persistence | HIGH |
| **Cross-Platform Builder** | Windows/macOS support for the builder utility | MEDIUM |
| **aarch64 Support** | ARM64 (Raspberry Pi 5, Apple Silicon) support | MEDIUM |

---

## Appendix Z: Future Features (v2.0+)

Features intentionally deferred from v1.0 to maintain scope:

| Feature | Description | Complexity |
|---------|-------------|------------|
| **Power Management** | TLP integration, CPU governors, `:powersave` command | Medium |
| **Battery Saver Mode** | Kill LLM service, reduce polling, aggressive sleep | Medium |
| **Incremental Updates** | Update ZIM/models without full rebuild | High |
| **Multi-language Support** | Non-English ZIM files, multilingual embeddings | Medium |
| **Multiple Models** | Support multiple LLM and embedding models | High |

---

## Appendix A: Knowledge Module Catalog

| Module ID | Name | Size | Type | Description |
|-----------|------|------|------|-------------|
| `wikipedia-medicine` | Wikipedia Medicine | 1.2 GB | RAG | Medical articles |
| `wikipedia-survival` | Wikipedia Survival | 800 MB | RAG | Survival techniques |
| `wikipedia-en-all` | Wikipedia English | 95 GB | Browse | Complete English Wikipedia |
| `stackexchange-outdoors` | SE Outdoors | 200 MB | RAG | Outdoor survival Q&A |
| `wikihow-all` | WikiHow Complete | 15 GB | RAG/Browse | How-to guides |
| `gutenberg-en` | Project Gutenberg | 60 GB | Browse | Public domain books |
| `wikibooks-en` | Wikibooks English | 4 GB | Browse | Educational textbooks |
| `openstreetmap` | OpenStreetMap | Varies | Browse | Offline maps |

---

## Appendix B: Glossary

| Term | Definition |
|------|------------|
| **Air-gapped** | Physically isolated from networks |
| **GGUF** | GPT-Generated Unified Format for LLM weights |
| **ONNX** | Open Neural Network Exchange format for ML models |
| **Immutable** | Cannot be modified after creation |
| **LLM** | Large Language Model |
| **RAG** | Retrieval-Augmented Generation |
| **TUI** | Text User Interface (terminal-based) |
| **ZIM** | OpenZIM archive format for offline content |
| **Quantization** | Reducing model precision to decrease size/memory |

---

## Appendix C: References

- [Textual Documentation](https://textual.textualize.io/)
- [FastEmbed](https://github.com/qdrant/fastembed)
- [LanceDB Documentation](https://lancedb.github.io/lancedb/)
- [libzim Python Bindings](https://github.com/openzim/python-libzim)
- [Ollama Documentation](https://ollama.ai/docs)
- [Kiwix Project](https://www.kiwix.org/)
- [Fedora Silverblue](https://fedoraproject.org/silverblue/)
- [Podman](https://podman.io/)
- [GGUF Specification](https://github.com/ggerganov/ggml/blob/master/docs/gguf.md)
- [Calamares Installer](https://calamares.io/)

---

*This specification is a living document. Updates should be tracked via version control.*
