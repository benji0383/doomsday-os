# Doomsday OS — Technical Specification

> **Version:** 2.0.0  
> **Last Updated:** January 18, 2026  
> **Status:** Draft  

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

**Doomsday OS** is a build system that generates custom, bootable, air-gapped operating systems tailored for offline knowledge retrieval and AI-assisted survival guidance. The system supports both **live** and **installable** modes.

### Core Principles

| Principle | Description |
|-----------|-------------|
| **Offline-First** | Zero network dependency at runtime; all assets bundled |
| **Dual-Mode** | Live (immutable) or Installable (persistent) operation |
| **Portable** | Boots from USB on any x86_64 hardware |
| **Resource-Aware** | Adapts to hardware constraints (4GB–64GB+ RAM) |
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
│  │ • TUI Interface      │      │ • Immutable/Persistent OS    │ │
│  │ • Hardware Profiler  │      │ • Container Orchestration    │ │
│  │ • Content Selector   │      │ • LLM Inference Engine       │ │
│  │ • Download Manager   │      │ • RAG Service                │ │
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

1. **TUI Interface** — Rich terminal interface for guided setup (Textual)
2. **Configuration** — Hardware profiling and model selection
3. **Acquisition** — Downloading models, knowledge bases, and OS components
4. **Processing** — ZIM extraction, embedding generation, vector store creation
5. **Assembly** — Compiling all components into a bootable/installable image

### 2.2 Runtime Environment (Target-Side)

The runtime boots from USB or installed disk and provides:

1. **Base System** — Minimal Linux distribution (immutable live or persistent install)
2. **Service Layer** — Containerized applications via Podman
3. **Dual Interface** — TUI (Textual) or Web UI, selectable at boot

### 2.3 Boot Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| **Live TUI** | Boots to TTY with Textual TUI app | Low-resource, emergency, SSH |
| **Live GUI** | Boots to Wayland with browser | Full graphical experience |
| **Installed** | Persistent storage, writable data | Long-term deployment |

Boot mode selection via kernel parameter: `doomsday.mode=tui|gui`

### 2.4 Container Architecture

```
┌────────────────────────────────────────────────────────────┐
│                    CONTAINER TOPOLOGY                      │
├────────────────────────────────────────────────────────────┤
│                                                            │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│   │   WEBUI     │    │    RAG      │    │   KIWIX     │    │
│   │  :8080      │◄──►│  :8000      │    │  :8081      │    │
│   │ (SvelteKit) │    │  (FastAPI)  │    │  (Browser)  │    │
│   └─────────────┘    └──────┬──────┘    └─────────────┘    │
│                             │                              │
│          ┌──────────────────┼──────────────────┐           │
│          │                  │                  │           │
│          ▼                  ▼                  ▼           │
│   ┌─────────────┐    ┌─────────────┐    ┌───────────────┐  │
│   │  TUI CLIENT │    │   OLLAMA    │    │   LANCEDB     │  │
│   │  (Textual)  │    │   :11434    │    │  (Embedded)   │  │
│   │             │    │   (LLM)     │    │               │  │
│   └─────────────┘    └─────────────┘    └───────────────┘  │
│                             │                              │
│   ┌─────────────────────────▼─────────────────────────┐    │
│   │              SHARED DATA VOLUMES                  │    │
│   │  /data/models  /data/vectors  /data/zim           │    │
│   └───────────────────────────────────────────────────┘    │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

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
| **Embeddings** | `fastembed` | Fast ONNX-based embeddings, local inference |
| **Vector Database** | `lancedb` | Embedded, file-based, no server required |
| **Configuration** | `Pydantic` + `TOML` | Type-safe config with validation |
| **Distribution** | `PyInstaller` / `Nuitka` | Single executable distribution |
| **Image Building** | `mkosi` / shell scripts | Reproducible image generation |

### 3.2 Runtime Environment

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Base OS** | Fedora IoT / Silverblue | Immutable by design, OSTree-based, excellent hardware support |
| **Init System** | systemd | Standard, reliable service management |
| **Container Runtime** | Podman | Daemonless, rootless, systemd integration |
| **Desktop (GUI mode)** | labwc + Waybar | Lightweight Wayland compositor |
| **Terminal** | foot | Fast, minimal Wayland terminal |
| **Browser** | Firefox ESR | Reliable, offline-capable |
| **Installer** | Calamares | User-friendly graphical installer |

### 3.3 AI Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **LLM Server** | Ollama | Simple API, model management, CPU/GPU support |
| **Vector Database** | LanceDB | Embedded, file-based, fast, no server required |
| **Embedding Model** | `nomic-embed-text-v1.5` (ONNX) | High quality, runs on CPU, Apache 2.0 license |
| **LLM Models** | Mistral 7B / Llama 3.2 3B / Phi-3 (GGUF) | Tiered options based on hardware |
| **RAG Framework** | Custom FastAPI + LanceDB | Lightweight, purpose-built |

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
| **API** | REST / SSE | Simple, streaming support |

---

## 4. Builder Utility Specifications

### 4.1 Requirements

#### REQ-BUILD-001: Cross-Platform Support
- **SHALL** run on Linux (x86_64, aarch64)
- **SHALL** run on Windows 10/11 (x86_64)
- **SHALL** run on macOS (x86_64, aarch64)
- **SHALL** be distributable as single executable via PyInstaller/Nuitka
- **SHALL** also be installable via `pip` / `pipx`

#### REQ-BUILD-002: User Interface
- **SHALL** provide rich TUI via Textual for guided setup
- **SHALL** support vim-like keybindings (`j/k` navigation, `/` search, `q` quit)
- **SHALL** support CLI-only mode for scripting/automation
- **SHALL** display real-time progress for long operations

#### REQ-BUILD-003: Hardware Profiler
- **SHALL** accept hardware specifications via CLI flags or interactive prompts
- **SHALL** detect host system specifications automatically (optional)
- **SHALL** recommend appropriate model quantization based on target RAM
- **SHALL** recommend embedding model based on target hardware

#### REQ-BUILD-004: Content Selection
- **SHALL** present a catalog of available knowledge modules in TUI
- **SHALL** allow selection of modules for ZIM browsing (Kiwix)
- **SHALL** allow selection of modules for RAG ingestion
- **SHALL** calculate total storage requirements before download
- **SHALL** show visual breakdown of space usage

#### REQ-BUILD-005: Download Manager
- **SHALL** support resumable downloads (HTTP Range requests)
- **SHALL** verify integrity via BLAKE3 checksums
- **SHALL** support parallel downloads with configurable concurrency
- **SHALL** display progress with ETA and transfer speed in TUI
- **SHALL** retry failed downloads with exponential backoff

#### REQ-BUILD-006: Ingestion Engine
- **SHALL** extract text from ZIM files using `libzim`
- **SHALL** stream articles without full extraction to disk
- **SHALL** chunk text with configurable size and overlap
- **SHALL** compute embeddings using `fastembed` (ONNX models)
- **SHALL** store embeddings in LanceDB format
- **SHALL** support incremental ingestion (skip already processed)
- **SHALL** display progress during ingestion in TUI

#### REQ-BUILD-007: Image Generator
- **SHALL** assemble bootable ISO/IMG from components
- **SHALL** support both Live and Installable image variants
- **SHALL** include all selected models and data
- **SHALL** configure autostart services and boot mode
- **SHALL** produce reproducible images from same inputs
- **SHALL** support output formats: ISO (hybrid), raw IMG

### 4.2 Configuration Schema

```toml
# doomsday.toml - Build Configuration

[target]
ram_gb = 16
gpu = "nvidia-rtx-3060"  # or "none", "amd-rx-6700", "intel-arc"
storage_gb = 128

[models]
llm = "mistral-7b-instruct-v0.3-Q4_K_M"  # GGUF format
embedder = "nomic-embed-text-v1.5"        # ONNX format

[knowledge]
# Modules for AI ingestion (RAG)
rag = [
    "wikipedia-medicine",
    "wikipedia-survival",
    "stackexchange-outdoors",
    "wikihow-first-aid",
]

# Modules for direct browsing only
browse = [
    "wikipedia-en-all",
    "gutenberg-en",
    "wikibooks-en",
]

[build]
output = "./doomsday-os.iso"
mode = "live"              # "live" or "installable"
default_interface = "tui"  # "tui" or "gui"
compression = "zstd"
locale = "en_US.UTF-8"
timezone = "UTC"

[tui]
vim_bindings = true
theme = "dark"
```

### 4.3 CLI Interface

```
doomsday 1.0.0
Build your survival OS

USAGE:
    doomsday [OPTIONS] <COMMAND>

COMMANDS:
    tui         Launch interactive TUI (default)
    init        Create a new configuration file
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
    --no-tui               Run in CLI-only mode (no interactive TUI)
    -h, --help             Print help
    -V, --version          Print version

EXAMPLES:
    doomsday                         # Launch TUI
    doomsday init                    # Create config via prompts
    doomsday download --resume       # Download with resume
    doomsday build --output my.iso   # Build image
```

### 4.4 TUI Keybindings

| Key | Action |
|-----|--------|
| `j` / `↓` | Move down |
| `k` / `↑` | Move up |
| `h` / `←` | Go back / collapse |
| `l` / `→` | Enter / expand |
| `g` / `Home` | Go to top |
| `G` / `End` | Go to bottom |
| `/` | Search |
| `n` | Next search result |
| `N` | Previous search result |
| `Space` | Toggle selection |
| `Enter` | Confirm / activate |
| `q` | Quit / back |
| `?` | Help |
| `Ctrl+C` | Force quit |

---

## 5. Runtime Environment Specifications

### 5.1 Requirements

#### REQ-RUNTIME-001: Dual Boot Mode
- **SHALL** support Live mode with read-only root filesystem
- **SHALL** support Installable mode with persistent writable storage
- **SHALL** allow boot mode selection (TUI/GUI) via kernel parameter
- **SHALL** provide installer (Calamares) in installable images

#### REQ-RUNTIME-002: TUI Interface
- **SHALL** provide Textual-based TUI as alternative to web UI
- **SHALL** support vim-like keybindings for navigation
- **SHALL** connect to same RAG API as web UI
- **SHALL** render markdown responses with syntax highlighting
- **SHALL** provide hotkey to switch to GUI mode (`F12` or `:gui`)

#### REQ-RUNTIME-003: Container Services
- **SHALL** start all services via systemd units
- **SHALL** use Podman for container orchestration
- **SHALL** share data volumes between containers
- **SHALL** restart failed containers automatically

#### REQ-RUNTIME-004: Offline Operation
- **SHALL** function with zero network connectivity
- **SHALL** include all assets locally (fonts, CSS, JS)
- **SHALL** not attempt network requests at runtime

#### REQ-RUNTIME-005: Resource Management
- **SHALL** allocate minimum resources to DE/TUI
- **SHALL** prioritize RAM for LLM inference
- **SHALL** support memory pressure handling

### 5.2 Boot Sequence

```
┌─────────────────────────────────────────────────────────────┐
│                      BOOT SEQUENCE                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  1. UEFI/BIOS → Bootloader (systemd-boot)                   │
│                      │                                      │
│  2. Kernel + initramfs loaded                               │
│     Parse: doomsday.mode=tui|gui                            │
│                      │                                      │
│  3. Root filesystem mounted                                 │
│     Live: SquashFS (read-only)                              │
│     Installed: ext4/btrfs (read-write)                      │
│                      │                                      │
│  4. systemd initializes                                     │
│         │                                                   │
│         ├─► Mount data partition (/data)                    │
│         │                                                   │
│         ├─► Start Podman socket                             │
│         │                                                   │
│         ├─► Start containers (parallel)                     │
│         │      ├─► ollama.service                           │
│         │      ├─► rag.service                              │
│         │      ├─► kiwix.service                            │
│         │      └─► webui.service (if GUI mode)              │
│         │                                                   │
│         └─► Start interface                                 │
│              ├─► TUI mode: doomsday-tui.service             │
│              └─► GUI mode: labwc + Firefox                  │
│                                                             │
│  [ SYSTEM READY - ~45 seconds on SSD ]                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 5.3 Directory Structure

```
/
├── boot/                    # Bootloader, kernel, initramfs
├── usr/                     # System binaries (SquashFS in live mode)
├── etc/                     # System configuration
├── var/                     # Runtime state
├── tmp/                     # Temporary files (tmpfs)
├── home/survivor/           # User home
│
└── data/                    # Data partition
    ├── models/
    │   ├── llm/
    │   │   └── mistral-7b-instruct-v0.3-Q4_K_M.gguf
    │   └── embedder/
    │       └── nomic-embed-text-v1.5/  # ONNX model directory
    ├── vectors/
    │   └── knowledge.lance/
    ├── zim/
    │   ├── wikipedia-medicine.zim
    │   └── wikipedia-survival.zim
    ├── containers/
    │   └── images/          # Pre-pulled container images
    └── user/                # User data (installed mode only)
        ├── history/         # Chat history
        └── bookmarks/       # Saved articles
```

### 5.4 Service Definitions

#### Ollama Service
```ini
# /etc/systemd/system/ollama.service
[Unit]
Description=Ollama LLM Server
After=data.mount

[Service]
Type=simple
ExecStart=/usr/bin/podman run --rm \
    --name ollama \
    -v /data/models/llm:/models:ro \
    -e OLLAMA_MODELS=/models \
    -p 11434:11434 \
    ollama/ollama:latest serve
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

#### RAG Service
```ini
# /etc/systemd/system/rag.service
[Unit]
Description=RAG Service (FastAPI + LanceDB)
After=ollama.service
Requires=ollama.service

[Service]
Type=simple
ExecStart=/usr/bin/podman run --rm \
    --name rag \
    -v /data/vectors:/vectors:ro \
    -v /data/models/embedder:/embedder:ro \
    -e OLLAMA_HOST=http://host.containers.internal:11434 \
    -e LANCEDB_PATH=/vectors/knowledge.lance \
    -p 8000:8000 \
    doomsday/rag:latest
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
ConditionKernelCommandLine=doomsday.mode=tui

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

### 5.5 Mode Switching

From TUI, user can switch to GUI mode:
- Press `F12` or type `:gui` command
- Triggers: `systemctl start labwc-session.target`
- Opens Firefox to `http://localhost:8080`

From GUI, user can return to TUI:
- Keyboard shortcut `Super+T` or terminal command
- Triggers: `systemctl stop labwc-session.target`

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

### 6.3 RAG Query Flow

```
┌──────────────────────────────────────────────────────────────────┐
│                      RAG QUERY FLOW                              │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  User Query: "How do I purify water in the wilderness?"          │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  1. EMBED QUERY (fastembed / ONNX)                          │ │
│  │     nomic-embed-text → [0.12, -0.34, 0.56, ...]             │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  2. VECTOR SEARCH (LanceDB)                                 │ │
│  │     Top-K similar chunks (k=5, threshold=0.7)               │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  3. CONTEXT ASSEMBLY                                        │ │
│  │     [chunk1] + [chunk2] + [chunk3] → Context Window         │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  4. LLM GENERATION (Ollama)                                 │ │
│  │     System: "You are a survival expert..."                  │ │
│  │     Context: [retrieved chunks]                             │ │
│  │     Query: "How do I purify water..."                       │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  Response: "There are several methods to purify water..."        │
│  + Source citations with ZIM article links                       │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

---

## 7. Hardware Profiles

### 7.1 Profile Definitions

| Profile | RAM | GPU | LLM | Context | Use Case |
|---------|-----|-----|-----|---------|----------|
| **Minimal** | 4-6 GB | None | Phi-3 Mini 3.8B Q4_K_M | 2048 | Old laptops, Raspberry Pi 5 |
| **Standard** | 8-12 GB | None | Llama 3.2 3B Q5_K_M | 4096 | Average laptop |
| **Enhanced** | 16-24 GB | None | Mistral 7B Q4_K_M | 8192 | Modern laptop/desktop |
| **Performance** | 16+ GB | NVIDIA 6GB+ | Mistral 7B Q5_K_M | 16384 | Gaming laptop/desktop |
| **Maximum** | 32+ GB | NVIDIA 12GB+ | Mistral 7B Q8_0 | 32768 | Workstation |

### 7.2 Model Specifications

#### LLM Models (GGUF Format)

| Model | Parameters | Quantization | Size | Min RAM | Quality |
|-------|------------|--------------|------|---------|---------|
| Phi-3 Mini | 3.8B | Q4_K_M | 2.2 GB | 4 GB | Good |
| Llama 3.2 | 3B | Q5_K_M | 2.4 GB | 6 GB | Better |
| Mistral 7B v0.3 | 7B | Q4_K_M | 4.1 GB | 8 GB | Excellent |
| Mistral 7B v0.3 | 7B | Q5_K_M | 4.8 GB | 12 GB | Excellent+ |
| Mistral 7B v0.3 | 7B | Q8_0 | 7.2 GB | 16 GB | Best |

#### Embedding Models (ONNX Format)

| Model | Dimensions | Size | Speed | Quality |
|-------|------------|------|-------|---------|
| all-MiniLM-L6-v2 | 384 | 90 MB | Fast | Good |
| nomic-embed-text-v1.5 | 768 | 280 MB | Medium | Excellent |
| BGE-small-en-v1.5 | 384 | 130 MB | Fast | Good |
| BGE-m3 | 1024 | 1.2 GB | Slow | Best |

### 7.3 Storage Requirements

| Component | Minimal | Standard | Full |
|-----------|---------|----------|------|
| Base OS | 2 GB | 2 GB | 2 GB |
| Containers | 3 GB | 3 GB | 3 GB |
| LLM Model | 2.5 GB | 4.5 GB | 8 GB |
| Embedder | 0.1 GB | 0.3 GB | 0.3 GB |
| Vector Store | 1 GB | 5 GB | 20 GB |
| ZIM Files | 5 GB | 20 GB | 100 GB |
| **Total** | **~14 GB** | **~35 GB** | **~135 GB** |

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

### 9.2 Image Layout

```
doomsday-os.iso
├── EFI/
│   └── BOOT/
│       └── BOOTX64.EFI      # systemd-boot
├── boot/
│   ├── vmlinuz              # Linux kernel
│   └── initramfs.img        # Initial ramdisk
├── LiveOS/
│   └── rootfs.img           # SquashFS root filesystem
└── data/
    ├── models/              # LLM and embedding models
    ├── vectors/             # LanceDB vector store
    ├── zim/                 # Knowledge ZIM files
    └── containers/          # Podman image tarballs
```

### 9.3 Integrity Verification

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
