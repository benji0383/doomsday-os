# Doomsday OS — Technical Specification

> **Version:** 1.0.0  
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

**Doomsday OS** is a build system that generates custom, bootable, immutable, air-gapped operating systems tailored for offline knowledge retrieval and AI-assisted survival guidance.

### Core Principles

| Principle | Description |
|-----------|-------------|
| **Offline-First** | Zero network dependency at runtime; all assets bundled |
| **Immutable** | Read-only root filesystem; clean slate on every boot |
| **Portable** | Boots from USB on any x86_64 hardware |
| **Resource-Aware** | Adapts to hardware constraints (4GB–64GB+ RAM) |
| **Reproducible** | Deterministic builds from configuration |

### System Components

```
┌─────────────────────────────────────────────────────────────────┐
│                     DOOMSDAY OS ARCHITECTURE                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────────┐      ┌──────────────────────────────┐ │
│  │   BUILDER UTILITY    │      │     RUNTIME ENVIRONMENT      │ │
│  │   (Host Machine)     │ ───► │     (Bootable USB)           │ │
│  └──────────────────────┘      └──────────────────────────────┘ │
│           │                              │                       │
│           ▼                              ▼                       │
│  ┌──────────────────────┐      ┌──────────────────────────────┐ │
│  │ • Hardware Profiler  │      │ • Immutable Base OS          │ │
│  │ • Content Selector   │      │ • Container Orchestration    │ │
│  │ • Download Manager   │      │ • LLM Inference Engine       │ │
│  │ • Ingestion Engine   │      │ • RAG Middleware             │ │
│  │ • Image Generator    │      │ • Knowledge Browser          │ │
│  └──────────────────────┘      └──────────────────────────────┘ │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. System Architecture

### 2.1 Builder Utility (Host-Side)

The builder runs on the user's current machine pre-event. It orchestrates:

1. **Configuration** — Hardware profiling and model selection
2. **Acquisition** — Downloading models, knowledge bases, and OS components
3. **Processing** — Text extraction, embedding generation, vector store creation
4. **Assembly** — Compiling all components into a bootable image

### 2.2 Runtime Environment (Target-Side)

The runtime boots from USB and provides:

1. **Base System** — Minimal, immutable Linux distribution
2. **Service Layer** — Containerized applications via Podman
3. **Interface** — Browser-based UI accessible via localhost

### 2.3 Container Architecture

```
┌────────────────────────────────────────────────────────────┐
│                    CONTAINER TOPOLOGY                      │
├────────────────────────────────────────────────────────────┤
│                                                            │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│   │   WEBUI     │    │    RAG      │    │   KIWIX     │    │
│   │  :8080      │◄──►│  :8000      │    │  :8081      │    │
│   │  (Frontend) │    │ (Middleware)│    │  (Search)   │    │
│   └─────────────┘    └──────┬──────┘    └─────────────┘    │
│                             │                              │
│                             ▼                              │
│   ┌─────────────────────────────────────────────────────┐  │
│   │                     OLLAMA                          │  │
│   │                     :11434                          │  │
│   │               (LLM Inference Server)                │  │
│   └─────────────────────────────────────────────────────┘  │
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
| **Language** | Rust | Memory safety, cross-platform, single binary distribution, excellent error handling |
| **CLI Framework** | `clap` | Industry standard, auto-generated help, shell completions |
| **TUI** | `ratatui` | Rich terminal interface for progress visualization |
| **HTTP Client** | `reqwest` | Async downloads with resume support |
| **Hashing** | `blake3` | Fast integrity verification |
| **Embedding** | `candle` / `ort` | Native Rust ML inference for embedding generation |
| **Configuration** | `TOML` | Human-readable, well-supported in Rust ecosystem |
| **Image Building** | `mkosi` / shell scripts | Reproducible image generation |

### 3.2 Runtime Environment

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Base OS** | Fedora IoT / CoreOS | Immutable by design, OSTree-based, excellent hardware support |
| **Init System** | systemd | Standard, reliable service management |
| **Container Runtime** | Podman | Daemonless, rootless, systemd integration |
| **Desktop** | labwc + Waybar | Lightweight Wayland compositor, minimal resource footprint |
| **Terminal** | foot | Fast, minimal Wayland terminal |
| **Browser** | Firefox ESR | Reliable, offline-capable |

### 3.3 AI Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **LLM Server** | Ollama | Simple API, model management, CPU/GPU support |
| **Vector Database** | LanceDB | Embedded, file-based, fast, no server required |
| **Embedding Model** | `nomic-embed-text-v1.5` (GGUF) | High quality, runs on CPU, Apache 2.0 license |
| **LLM Models** | Mistral 7B / Llama 3.2 3B / Phi-3 | Tiered options based on hardware |
| **RAG Framework** | Custom Python service | Lightweight, purpose-built |

### 3.4 Knowledge Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Knowledge Format** | OpenZIM (.zim) | Compressed, indexed, standard format |
| **ZIM Server** | Kiwix-serve | Battle-tested, low resource usage |
| **Model Format** | GGUF | Universal, quantization support |

### 3.5 Frontend

| Component | Technology | Rationale |
|-----------|------------|-----------|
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
- **SHALL** be distributed as a single static binary

#### REQ-BUILD-002: Hardware Profiler
- **SHALL** accept hardware specifications via CLI flags or interactive prompts
- **SHALL** detect host system specifications automatically (optional)
- **SHALL** recommend appropriate model quantization based on target RAM
- **SHALL** recommend embedding model based on target hardware

#### REQ-BUILD-003: Content Selection
- **SHALL** present a catalog of available knowledge modules
- **SHALL** allow selection of modules for ZIM browsing (Kiwix)
- **SHALL** allow selection of modules for RAG ingestion
- **SHALL** calculate total storage requirements before download

#### REQ-BUILD-004: Download Manager
- **SHALL** support resumable downloads (HTTP Range requests)
- **SHALL** verify integrity via BLAKE3 checksums
- **SHALL** support parallel downloads with configurable concurrency
- **SHALL** display progress with ETA and transfer speed
- **SHALL** retry failed downloads with exponential backoff

#### REQ-BUILD-005: Ingestion Engine
- **SHALL** extract text from ZIM files
- **SHALL** chunk text with configurable size and overlap
- **SHALL** compute embeddings using local model
- **SHALL** store embeddings in LanceDB format
- **SHALL** support incremental ingestion (skip already processed)
- **SHALL** display progress during ingestion

#### REQ-BUILD-006: Image Generator
- **SHALL** assemble bootable ISO/IMG from components
- **SHALL** include all selected models and data
- **SHALL** configure autostart services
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
llm = "mistral-7b-instruct-v0.3-Q4_K_M"
embedder = "nomic-embed-text-v1.5-Q8_0"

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
compression = "zstd"
locale = "en_US.UTF-8"
timezone = "UTC"
```

### 4.3 CLI Interface

```
doomsday-builder 1.0.0
Build your survival OS

USAGE:
    doomsday [OPTIONS] <COMMAND>

COMMANDS:
    init        Create a new configuration file interactively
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
    -h, --help             Print help
    -V, --version          Print version

EXAMPLES:
    doomsday init                    # Interactive setup
    doomsday download --resume       # Download with resume
    doomsday build --output my.iso   # Build image
```

---

## 5. Runtime Environment Specifications

### 5.1 Requirements

#### REQ-RUNTIME-001: Immutable Base
- **SHALL** use read-only root filesystem
- **SHALL** boot without requiring persistent storage
- **SHALL** provide tmpfs for runtime state
- **SHALL** boot to graphical interface automatically

#### REQ-RUNTIME-002: Container Services
- **SHALL** start all services via systemd units
- **SHALL** use Podman for container orchestration
- **SHALL** share data volumes between containers
- **SHALL** restart failed containers automatically

#### REQ-RUNTIME-003: Offline Operation
- **SHALL** function with zero network connectivity
- **SHALL** include all assets locally (fonts, CSS, JS)
- **SHALL** not attempt network requests at runtime

#### REQ-RUNTIME-004: Resource Management
- **SHALL** allocate minimum resources to DE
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
│                      │                                      │
│  3. Root filesystem mounted (SquashFS, read-only)           │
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
│         │      └─► webui.service                            │
│         │                                                   │
│         └─► Start labwc (Wayland compositor)                │
│                      │                                      │
│  5. Firefox launches → http://localhost:8080                │
│                                                             │
│  [ SYSTEM READY - ~45 seconds on SSD ]                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 5.3 Directory Structure

```
/
├── boot/                    # Bootloader, kernel, initramfs
├── usr/                     # Immutable system binaries (SquashFS)
├── etc/                     # System configuration (tmpfs overlay)
├── var/                     # Runtime state (tmpfs)
├── tmp/                     # Temporary files (tmpfs)
├── home/survivor/           # User home (tmpfs)
│
└── data/                    # Persistent data partition (read-only)
    ├── models/
    │   ├── llm/
    │   │   └── mistral-7b-instruct-v0.3-Q4_K_M.gguf
    │   └── embedder/
    │       └── nomic-embed-text-v1.5.gguf
    ├── vectors/
    │   └── knowledge.lance/
    ├── zim/
    │   ├── wikipedia-medicine.zim
    │   └── wikipedia-survival.zim
    └── containers/
        └── images/          # Pre-pulled container images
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
Description=RAG Middleware Service
After=ollama.service
Requires=ollama.service

[Service]
Type=simple
ExecStart=/usr/bin/podman run --rm \
    --name rag \
    -v /data/vectors:/vectors:ro \
    -v /data/models/embedder:/embedder:ro \
    -e OLLAMA_HOST=http://host.containers.internal:11434 \
    -p 8000:8000 \
    doomsday/rag:latest
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

---

## 6. Data Pipeline

### 6.1 Ingestion Flow

```
┌──────────────────────────────────────────────────────────────────┐
│                    INGESTION PIPELINE                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────────┐    │
│  │  ZIM    │    │  Text   │    │ Chunks  │    │  Embeddings │    │
│  │  Files  │───►│ Extract │───►│ Split   │───►│  Compute    │    │
│  └─────────┘    └─────────┘    └─────────┘    └───────┬─────┘    │
│                                                       │          │
│                                                       ▼          │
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
│  │  1. EMBED QUERY                                             │ │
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

#### LLM Models

| Model | Parameters | Quantization | Size | Min RAM | Quality |
|-------|------------|--------------|------|---------|---------|
| Phi-3 Mini | 3.8B | Q4_K_M | 2.2 GB | 4 GB | Good |
| Llama 3.2 | 3B | Q5_K_M | 2.4 GB | 6 GB | Better |
| Mistral 7B v0.3 | 7B | Q4_K_M | 4.1 GB | 8 GB | Excellent |
| Mistral 7B v0.3 | 7B | Q5_K_M | 4.8 GB | 12 GB | Excellent+ |
| Mistral 7B v0.3 | 7B | Q8_0 | 7.2 GB | 16 GB | Best |

#### Embedding Models

| Model | Dimensions | Size | Speed | Quality |
|-------|------------|------|-------|---------|
| all-MiniLM-L6-v2 | 384 | 90 MB | Fast | Good |
| nomic-embed-text-v1.5 | 768 | 280 MB | Medium | Excellent |
| BGE-small-en-v1.5 | 384 | 130 MB | Fast | Good |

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

### 10.1 Main Interface

The primary interface is a web application served at `http://localhost:8080`.

#### Features
- **Chat Interface** — Conversational AI with RAG-enhanced responses
- **Source Citations** — Links to source documents for each response
- **Knowledge Browser** — Direct access to Kiwix for browsing ZIM files
- **System Status** — Health indicators for all services
- **Offline Indicator** — Visual confirmation of air-gapped operation

### 10.2 Interface Mockup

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

### 10.3 Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+K` | Focus search/chat |
| `Ctrl+B` | Open Kiwix browser |
| `Ctrl+S` | View system status |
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
| **Immutable** | Cannot be modified after creation |
| **LLM** | Large Language Model |
| **RAG** | Retrieval-Augmented Generation |
| **ZIM** | OpenZIM archive format for offline content |
| **Quantization** | Reducing model precision to decrease size/memory |

---

## Appendix C: References

- [Ollama Documentation](https://ollama.ai/docs)
- [LanceDB Documentation](https://lancedb.github.io/lancedb/)
- [Kiwix Project](https://www.kiwix.org/)
- [Fedora CoreOS](https://fedoraproject.org/coreos/)
- [Podman](https://podman.io/)
- [GGUF Specification](https://github.com/ggerganov/ggml/blob/master/docs/gguf.md)

---

*This specification is a living document. Updates should be tracked via version control.*
