# Doomsday OS — Technical Specification

> **Version:** 4.0.0  
> **Last Updated:** January 30, 2026  
> **Status:** Draft — Fat Binary Architecture  

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Fat Binary Architecture](#2-fat-binary-architecture)
3. [Runtime Components](#3-runtime-components)
4. [Data Pack Format](#4-data-pack-format)
5. [Agent Framework](#5-agent-framework)
6. [Tool System](#6-tool-system)
7. [User Interface](#7-user-interface)
8. [Builder Utility](#8-builder-utility)
9. [OS Image Generation](#9-os-image-generation)
10. [Hardware Requirements](#10-hardware-requirements)

---

## 1. Executive Summary

**Doomsday OS** produces TWO artifacts that together form a complete AI-powered knowledge system:

| Artifact | Description | Typical Size |
|----------|-------------|--------------|
| `doomsday` | Fat binary with ALL runtime code | ~150-200 MB |
| `doomsday-data.tar.zst` | Compressed data pack (models + ZIM files) | 2-100 GB |

### Core Principle: "If it runs on your machine, it runs on the OS"

The fat binary is **identical** whether you run it on:
- Your development machine (Linux x86_64)
- The generated bootable Doomsday OS image
- Any Linux system with the data pack

### What's in the Fat Binary

```
doomsday (single executable)
├── Python 3.12 interpreter (python-build-standalone)
├── All Python dependencies (FastAPI, httpx, etc.)
├── Agent runtime code
├── Ollama binary
├── kiwix-serve binary
├── Rust TUI binary
├── Web UI static files (embedded)
└── Default agent configurations
```

### What's in the Data Pack

```
doomsday-data.tar.zst
├── models/
│   ├── qwen3-1.7b.gguf
│   └── (other models)
├── zim/
│   ├── wikipedia_en_medicine.zim
│   └── (other ZIM files)
└── config.toml (optional overrides)
```

### System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     DOOMSDAY v4.0                               │
│              "One Binary, One Data Pack"                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   $ ./doomsday --data /path/to/data                             │
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │                  FAT BINARY (doomsday)                  │   │
│   │                                                         │   │
│   │  ┌─────────┐  ┌──────────┐  ┌────────────┐             │   │
│   │  │ Python  │  │  Ollama  │  │  kiwix-    │             │   │
│   │  │ Runtime │  │  Server  │  │  serve     │             │   │
│   │  └────┬────┘  └────┬─────┘  └─────┬──────┘             │   │
│   │       │            │              │                     │   │
│   │       └────────────┼──────────────┘                     │   │
│   │                    ▼                                    │   │
│   │  ┌─────────────────────────────────────────────────┐   │   │
│   │  │              SUPERVISOR PROCESS                  │   │   │
│   │  │  • Spawns ollama serve on localhost:11434       │   │   │
│   │  │  • Spawns kiwix-serve on localhost:8080         │   │   │
│   │  │  • Runs FastAPI agent runtime on :8000          │   │   │
│   │  │  • Serves Web UI static files                   │   │   │
│   │  │  • Optionally launches TUI                      │   │   │
│   │  └─────────────────────────────────────────────────┘   │   │
│   │                                                         │   │
│   │  ┌─────────────────────────────────────────────────┐   │   │
│   │  │                   AGENTS                         │   │   │
│   │  │  Medical │ General │ Survival │ Custom          │   │   │
│   │  └─────────────────────────────────────────────────┘   │   │
│   └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │                  DATA PACK (on disk)                    │   │
│   │     /data/models/*.gguf  │  /data/zim/*.zim            │   │
│   └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Fat Binary Architecture

### 2.1 Design Goals

| Goal | Rationale |
|------|-----------|
| **Single File** | No installation, no dependencies, just download and run |
| **Self-Contained** | Includes Python, native binaries, all code |
| **Cross-Environment** | Same binary works on host machine and in OS image |
| **Fast Startup** | Extract to tmpfs if needed, but prefer direct execution |
| **Debuggable** | Can run individual components for testing |

### 2.2 Binary Structure

The fat binary uses a **self-extracting archive** approach:

```
┌─────────────────────────────────────────────────────────────┐
│  DOOMSDAY EXECUTABLE                                        │
├─────────────────────────────────────────────────────────────┤
│  Launcher stub (Rust, ~1MB)                                 │
│  ├── Parse CLI arguments                                    │
│  ├── Extract embedded archive to $TMPDIR or cache           │
│  ├── Set up environment variables                           │
│  └── Exec into Python or subcommand                         │
├─────────────────────────────────────────────────────────────┤
│  Archive Marker: __DOOMSDAY_ARCHIVE__ (20 bytes)            │
├─────────────────────────────────────────────────────────────┤
│  Embedded Archive (zstd compressed, ~150MB)                 │
│  ├── python/                                                │
│  │   ├── bin/python3.12                                     │
│  │   ├── lib/python3.12/                                    │
│  │   └── lib/python3.12/site-packages/                      │
│  ├── bin/                                                   │
│  │   ├── ollama                                             │
│  │   ├── kiwix-serve                                        │
│  │   ├── kiwix-manage                                       │
│  │   └── doomsday-tui                                       │
│  ├── app/                                                   │
│  │   └── doomsday/  (Python source code)                    │
│  ├── webui/                                                 │
│  │   └── (static HTML/JS/CSS)                               │
│  └── agents/                                                │
│      └── (built-in agent definitions)                       │
├─────────────────────────────────────────────────────────────┤
│  Trailer (28 bytes):                                        │
│  ├── Archive offset (8 bytes, little-endian)                │
│  ├── Archive size (8 bytes, little-endian)                  │
│  └── Magic: DOOMSDAY_END (12 bytes)                         │
└─────────────────────────────────────────────────────────────┘
```

**Binary Format Details:**
- The launcher reads the trailer from the last 28 bytes
- Archive offset points to where the compressed archive data starts (after the marker)
- The `__DOOMSDAY_ARCHIVE__` marker is used for validation during extraction
- The `DOOMSDAY_END` magic identifies the file as a valid fat binary

### 2.3 Execution Modes

```bash
# Run everything (default: TUI mode)
./doomsday --data ./data

# Run everything with Web UI in browser
./doomsday --data ./data --web

# Run API server only (headless mode, for systemd services)
./doomsday serve --data ./data

# Run just the TUI (connects to running API server)
./doomsday tui --api http://localhost:8000 --kiwix http://localhost:8080

# Extract the bundle for inspection/debugging
./doomsday extract --output ./extracted

# Show version and embedded component versions
./doomsday version --verbose
```

**Note:** The `serve` command always runs in headless mode (no UI). This is designed for 
running as a systemd service. To interact with the system, use `doomsday tui` after the
server is running.

### 2.4 Launcher Behavior

The Rust launcher stub:

1. **Check cache**: Look for `~/.cache/doomsday/{version}/` 
2. **Extract if needed**: Decompress embedded archive
3. **Validate**: Check extracted files are intact (quick hash check)
4. **Set environment**:
   - `PYTHONHOME` → extracted Python
   - `PYTHONPATH` → app directory (contains doomsday module)
   - `DOOMSDAY_ROOT` → extraction directory
   - `DOOMSDAY_DATA` → user-provided data path
   - `PATH` → prepend bin/ and python/bin/ directories
5. **Execute**: `exec` into appropriate component (using `python -m doomsday`)

### 2.5 Component Communication

All components communicate via localhost:

```
┌─────────────┐     HTTP/JSON      ┌─────────────┐
│   Agent     │◄──────────────────►│   Ollama    │
│   Runtime   │     :11434         │   Server    │
│   :8000     │                    └─────────────┘
│             │     HTTP/JSON      ┌─────────────┐
│             │◄──────────────────►│   kiwix-    │
│             │     :8080          │   serve     │
└─────────────┘                    └─────────────┘
      ▲
      │ HTTP/SSE
      ▼
┌─────────────┐                    ┌─────────────┐
│   Web UI    │       OR           │    TUI      │
│  (browser)  │                    │  (terminal) │
└─────────────┘                    └─────────────┘
```

---

## 3. Runtime Components

### 3.1 Python Runtime

**Source:** [python-build-standalone](https://github.com/astral-sh/python-build-standalone)

| Property | Value |
|----------|-------|
| Version | 3.13.11 |
| Build | Standalone, statically linked |
| Size | ~65MB compressed |
| Platform | x86_64-unknown-linux-gnu, aarch64-unknown-linux-gnu |

**Bundled packages:**
- FastAPI + Uvicorn (API server)
- httpx (async HTTP client)
- Pydantic (validation)
- Rich (CLI output)
- Typer (CLI framework)
- aiosqlite (conversation storage)
- ollama (client library, talks to Ollama server)
- tomli + tomli_w (TOML parsing and writing)
- pyyaml (YAML support)
- beautifulsoup4 (HTML parsing for Kiwix)
- blake3 (fast hashing)
- zstandard (compression)

### 3.2 LLM Server (Ollama)

**Source:** [Ollama](https://github.com/ollama/ollama)

| Property | Value |
|----------|-------|
| Binary | `ollama` |
| Version | 0.15.1 |
| Size | ~1.7GB (includes CUDA/ROCm libraries) |
| API | Ollama REST API (OpenAI-compatible) |
| Port | 11434 |

**Why Ollama:**
- Already integrated with existing codebase
- Model management built-in
- Well-tested with our agent framework
- Supports model switching at runtime

**Startup command:**
```bash
OLLAMA_HOST=127.0.0.1:11434 \
OLLAMA_MODELS=/data/models \
ollama serve
```

### 3.3 Knowledge Server (kiwix-serve)

**Source:** [kiwix-tools](https://github.com/kiwix/kiwix-tools)

| Property | Value |
|----------|-------|
| Binary | `kiwix-serve` + `kiwix-manage` |
| Version | 3.8.1 |
| Size | ~21MB |
| API | REST (search, content retrieval) |
| Port | 8080 |

**Startup command:**
```bash
# Build library index
kiwix-manage /data/zim/library.xml add /data/zim/*.zim

# Start server
kiwix-serve --port 8080 --library /data/zim/library.xml
```

### 3.4 TUI Client

**Source:** `tui/` (Rust, ratatui)

| Property | Value |
|----------|-------|
| Binary | `doomsday-tui` |
| Size | ~10MB |
| Framework | ratatui + crossterm |

Can run standalone or embedded in the fat binary.

### 3.5 Web UI

**Source:** `webui/` (SvelteKit, static build)

| Property | Value |
|----------|-------|
| Type | Static HTML/JS/CSS |
| Size | ~2MB |
| Framework | SvelteKit (adapter-static) |

Served directly by FastAPI's StaticFiles middleware.

---

## 4. Data Pack Format

### 4.1 Archive Format

```
doomsday-data.tar.zst
├── manifest.json          # Metadata and checksums
├── models/
│   ├── qwen3-1.7b.gguf   # Primary model
│   └── gemma2-2b.gguf    # Optional additional model
├── zim/
│   ├── wikipedia_en_medicine_mini.zim
│   ├── stackexchange_outdoors.zim
│   └── (other ZIM files)
└── config.toml            # Optional runtime overrides
```

### 4.2 Manifest Schema

```json
{
  "version": "1.0.0",
  "created": "2026-01-26T12:00:00Z",
  "created_by": "doomsday-builder 4.0.0",
  "models": [
    {
      "id": "qwen3-1.7b",
      "file": "models/qwen3-1.7b.gguf",
      "size_bytes": 1800000000,
      "blake3": "abc123...",
      "default": true
    }
  ],
  "zim_files": [
    {
      "id": "wikipedia_en_medicine_mini",
      "file": "zim/wikipedia_en_medicine_mini.zim",
      "size_bytes": 162733464,
      "blake3": "def456..."
    }
  ],
  "total_size_bytes": 2500000000,
  "checksum": "xyz789..."
}
```

### 4.3 Data Directory Layout (Extracted)

When extracted or used directly:

```
/data/                      # DOOMSDAY_DATA environment variable
├── models/
│   └── *.gguf
├── zim/
│   ├── *.zim
│   └── library.xml         # Generated at startup
├── conversations/
│   └── conversations.db    # SQLite (created at runtime)
├── agents/
│   └── (custom agent overrides)
└── config.toml             # Runtime configuration
```

### 4.4 Model Sources

The data pack supports two model formats:

1. **Ollama Models** (Recommended): Downloaded via `doomsday download` and stored in the standard Ollama format at `~/.ollama/models/`. These are automatically discovered when building the data pack.

2. **Standalone GGUF Files**: Raw GGUF model files placed in the downloads directory (`./downloads/models/`). The build process searches for `.gguf` files matching the configured model IDs.

**Build Process:**
1. Run `doomsday download` to download configured Ollama models
2. Run `doomsday build-data` to package models and ZIM files into the data pack
3. The build will fail with a clear error if models are not found, prompting to run the download command first

### 4.5 Runtime Configuration

```toml
# /data/config.toml (optional)

[llm]
model = "qwen3-1.7b"         # Default model to load
context_size = 4096
threads = 0                   # 0 = auto-detect

[server]
host = "0.0.0.0"
port = 8000

[agents]
default = "general"
enabled = ["medical", "general", "survival"]
```

---

## 5. Agent Framework

### 5.1 Agent Definition

Agents are defined as **system prompt + tools + settings**:

```yaml
# agents/medical/manifest.yaml
id: medical
name: Medical Assistant
description: Medical knowledge with safety-first responses
version: 1.0.0

tools:
  - kiwix_search
  - kiwix_get_article_outline
  - kiwix_read_article_section
  - kiwix_search_in_article
  - calculator

settings:
  max_tool_iterations: 6
  temperature: 0.3

prompt: |
  You are a medical knowledge assistant with access to offline medical references.
  
  CRITICAL SAFETY RULES:
  1. Always recommend consulting a healthcare professional
  2. Never provide definitive diagnoses
  3. Include dosage warnings for all medications
  4. Highlight emergency symptoms that require immediate care
  
  Use your tools to search medical references before answering.
  Always cite your sources with the article title.
```

### 5.2 Built-in Agents

| Agent | Purpose | Temperature |
|-------|---------|-------------|
| `medical` | Medical knowledge with safety focus | 0.3 |
| `general` | General knowledge assistant | 0.7 |
| `survival` | Wilderness/emergency survival | 0.5 |

### 5.3 Custom Agents

Users can add custom agents to `/data/agents/`:

```
/data/agents/
└── custom/
    └── manifest.yaml
```

These override or extend built-in agents.

---

## 6. Tool System

### 6.1 Built-in Tools

| Tool | Description | Parameters |
|------|-------------|------------|
| `kiwix_search` | Search for articles | query, book?, limit? |
| `kiwix_get_article_outline` | Get article structure | book, path |
| `kiwix_read_article_section` | Read specific section | book, path, section |
| `kiwix_search_in_article` | Find text in article | book, path, term |
| `kiwix_list_books` | List available ZIM files | — |
| `calculator` | Math operations | expression |

### 6.2 Tool Execution Flow

```
User Question
     │
     ▼
┌─────────────────────────────────────────────────────────────┐
│ AGENT LOOP                                                  │
│                                                             │
│  1. LLM decides: answer directly OR use tool                │
│  2. If tool: execute and add result to context              │
│  3. Repeat until ready_to_answer or max_iterations          │
│  4. Generate final answer with citations                    │
└─────────────────────────────────────────────────────────────┘
     │
     ▼
Response with Citations
```

---

## 7. User Interface

### 7.1 TUI (Terminal)

```
┌─────────────────────────────────────────────────────────────┐
│  DOOMSDAY v4.0                     [Medical Agent] ▼  [?]   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  User: What is the maximum daily dose of acetaminophen?     │
│                                                             │
│  ┌─ Tool: kiwix_search("acetaminophen dosage") ───────────┐ │
│  │ Found 3 articles...                                     │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                             │
│  Assistant: Based on medical references, the maximum        │
│  daily dose of acetaminophen for adults is **4,000 mg**     │
│  (4 grams) in 24 hours...                                   │
│                                                             │
│  ⚠️  WARNING: Exceeding this dose can cause severe liver    │
│  damage. Consult a healthcare provider.                     │
│                                                             │
│  Sources: [Acetaminophen - Wikipedia Medicine]              │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│  > Type your message...                              [Send] │
└─────────────────────────────────────────────────────────────┘
```

### 7.2 Web UI

Served at `http://localhost:8000/`:

- Modern chat interface (SvelteKit)
- Agent selection dropdown
- Conversation history sidebar
- Tool call visualization
- Mobile-responsive

### 7.3 API

```
POST /api/chat
  Body: { agent_id, conversation_id?, message }
  Returns: SSE stream

GET /api/agents
GET /api/conversations
GET /api/conversations/{id}
DELETE /api/conversations/{id}
GET /api/health
```

---

## 8. Builder Utility

### 8.1 Build Process

The builder creates BOTH artifacts:

```
┌──────────────────────────────────────────────────────────────┐
│                      BUILD PIPELINE                          │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  1. DOWNLOAD COMPONENTS                                      │
│     ├─► python-build-standalone (if not cached)              │
│     ├─► Ollama binary release                                │
│     ├─► kiwix-tools release                                  │
│     └─► Verify checksums                                     │
│                                                              │
│  2. BUILD APPLICATION                                        │
│     ├─► Build Rust TUI (cargo build --release)               │
│     ├─► Build Web UI (npm run build)                         │
│     ├─► Bundle Python app + dependencies                     │
│     └─► Generate agent configurations                        │
│                                                              │
│  3. CREATE FAT BINARY                                        │
│     ├─► Build Rust launcher stub                             │
│     ├─► Create embedded archive                              │
│     ├─► Compress with zstd                                   │
│     └─► Output: doomsday (executable)                        │
│                                                              │
│  4. CREATE DATA PACK                                         │
│     ├─► Download ZIM files (if not cached)                   │
│     ├─► Download models via Ollama (if not cached)            │
│     ├─► Verify models exist before packaging                 │
│     ├─► Generate manifest.json                               │
│     ├─► Compress with zstd                                   │
│     └─► Output: doomsday-data.tar.zst                        │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

### 8.2 CLI Commands

```bash
# Interactive setup
doomsday init

# Browse catalog
doomsday catalog zim
doomsday catalog models

# Download binary components (Python, Ollama, Kiwix)
doomsday download-components

# Download assets
doomsday download

# Build fat binary (auto-detects components from cache and Makefile paths)
doomsday build-binary

# Build fat binary (allow empty build for development)
doomsday build-binary --no-strict

# Build with specific component override (takes precedence over auto-detected)
doomsday build-binary --tui-binary ./custom/path/to/tui

# Disable auto-detection (require explicit paths)
doomsday build-binary --no-auto-detect

# Skip specific components
doomsday build-binary --skip-tui --skip-webui

# Build data pack
doomsday build data

# Build both
doomsday build

# Build OS image (includes fat binary + data)
doomsday build image
```

**Component Auto-Detection:**

By default, `build-binary` auto-detects components from:
1. **Cache**: `~/.cache/doomsday/downloads/extracted/` (downloaded via `download-components`)
2. **Makefile paths**: `launcher/target/release/`, `tui/target/release/`, `webui/build/`

**Strict Mode (default):**

The build fails if no components are provided or auto-detected. Use `--no-strict` to 
allow building a minimal binary without components (useful for development only).

### 8.3 Configuration

```toml
# doomsday.toml

[target]
ram_gb = 8
storage_gb = 32

[[models]]
id = "qwen3:1.7b"

[knowledge]
zim_files = [
    "wikipedia_en_medicine_mini",
    "stackexchange_outdoors",
]

[build]
output_dir = "./dist"
include_cuda = false           # CPU-only llama-server
compression_level = 19         # zstd level (1-22)
```

---

## 9. OS Image Generation

### 9.1 Simple Boot Architecture

The OS image uses a **tmux-based boot** instead of complex systemd services.
This is simpler, more debuggable, and works reliably.

**Why tmux instead of systemd?**
- No read-only filesystem issues during build
- Easy to debug (just look at the split panes)
- Works the same in development and production
- One script to rule them all

### 9.2 Image Contents

The bootable OS image contains just four files:

```
/opt/doomsday/
├── doomsday                    # THE FAT BINARY (~100-200 MB)
├── doomsday-data.tar.zst       # DATA PACK (compressed, 2-100 GB)
├── boot.sh                     # Main boot script (tmux launcher)
└── run-tui.sh                  # TUI warmup script

/opt/doomsday/data/             # EXTRACTED DATA (after first boot)
├── models/                     # Ollama model blobs
├── zim/                        # ZIM knowledge files
├── manifest.json               # Data pack manifest
└── config.toml                 # Optional configuration overrides
```

### 9.3 Boot Scripts

**boot.sh** - Main entry point:
```bash
./boot.sh /opt/doomsday
```

The boot script:
1. **Prompts for keyboard layout** (first thing on boot) - Allows selection of 27 common layouts
2. Validates the doomsday binary and data exist
3. Extracts the data archive if not already extracted
4. Launches tmux with a horizontal split:
   - **Top pane (80%)**: TUI interface (after warmup)
   - **Bottom pane (20%)**: Backend server (`doomsday serve`)

**Keyboard Layout Selection:**
On first boot (when not in tmux/SSH), the user is prompted to select a keyboard layout from a list of 27 common options including US, UK, German, French, Spanish, and many others. The selection is applied immediately using `loadkeys` and persisted to `/etc/vconsole.conf` for future boots.

**run-tui.sh** - TUI warmup script:
1. Waits for API server to be ready (port 8000)
2. Waits for Ollama to be ready (port 11434)
3. Warms up the model (loads it into memory)
4. Launches the TUI

### 9.4 Boot Sequence

```
BIOS/UEFI
    │
    ▼
GRUB
    │
    ▼
Linux Kernel + initramfs
    │
    ▼
systemd (minimal, just one service)
    │
    ▼
doomsday-boot.service (auto-login on tty1)
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│  boot.sh /opt/doomsday                                      │
│                                                             │
│  1. Prompt for keyboard layout (first thing)                │
│  2. Show Doomsday banner                                    │
│  3. Validate binary and data pack exist                     │
│  4. Extract data if needed (with progress bar)              │
│  5. Launch tmux session                                     │
└─────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│  TMUX SESSION                                               │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │  TOP PANE (80%) - run-tui.sh                            │ │
│ │                                                         │ │
│ │  1. Wait for API server (port 8000)                     │ │
│ │  2. Wait for Ollama (port 11434)                        │ │
│ │  3. Warm up model                                       │ │
│ │  4. Launch: doomsday tui                                │ │
│ ├─────────────────────────────────────────────────────────┤ │
│ │  BOTTOM PANE (20%) - Server                             │ │
│ │                                                         │ │
│ │  doomsday serve --data /opt/doomsday/data               │ │
│ │  (starts kiwix, ollama, API internally)                 │ │
│ └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

### 9.5 Development Usage

The same boot scripts work during development:

```bash
# Build the fat binary and data pack
uv run doomsday build-binary --output ./dist/doomsday
uv run doomsday build-data --output ./dist/doomsday-data.tar.zst

# Run with boot script (same as ISO!)
./boot-script/boot.sh ./dist
```

This ensures what you test locally is exactly what runs on the ISO.

### 9.6 Building the Bootable Image

Doomsday OS uses **bootc** (bootable containers) to create bootable images. This modern approach uses a Containerfile to define the OS and converts it to bootable media using bootc-image-builder.

#### Build Process

```bash
# Step 1: Build the fat binary
uv run doomsday build-binary

# Step 2: Build the data pack  
uv run doomsday build-data

# Step 3: Build the bootable ISO
uv run doomsday build-bootc \
    --binary ./dist/doomsday \
    --data ./dist/doomsday-data.tar.zst \
    --output ./dist/doomsday.iso
```

#### Alternative Output Formats

The `build-bootc` command supports multiple output formats:

```bash
# ISO (default) - for USB/CD boot
doomsday build-bootc --type iso --output ./dist/doomsday.iso

# QCOW2 - for QEMU/KVM VMs
doomsday build-bootc --type qcow2 --output ./dist/doomsday.qcow2

# VMDK - for VMware
doomsday build-bootc --type vmdk --output ./dist/doomsday.vmdk

# Raw disk image
doomsday build-bootc --type raw --output ./dist/doomsday.raw
```

#### Containerfile

The OS is defined in `Containerfile.doomsday`:

```dockerfile
FROM quay.io/centos-bootc/centos-bootc:stream9

# Install only runtime dependencies (NOT Python/Ollama/Kiwix - these are in the fat binary!)
RUN dnf install -y tmux curl tar zstd util-linux kbd

# Copy fat binary and data pack
COPY doomsday /opt/doomsday/
COPY doomsday-data.tar.zst /opt/doomsday/
COPY boot-script/ /opt/doomsday/

# Configure systemd service for auto-boot
RUN systemctl enable doomsday-boot.service
```

#### Why bootc?

- **Container-based**: Easy to debug and understand
- **Multiple formats**: One build, many outputs (ISO, QCOW2, VMDK, AMI)
- **Modern tooling**: Actively maintained by Red Hat
- **Better UEFI support**: Built-in Secure Boot support
- **No mkosi complexity**: Simpler, more reliable builds

### 9.7 Testing with QEMU

```bash
# Test the ISO in QEMU
qemu-system-x86_64 \
    -m 8G \
    -enable-kvm \
    -drive file=./dist/doomsday.iso,format=raw

# Or write to USB
sudo dd if=./dist/doomsday.iso of=/dev/sdX bs=4M status=progress
```

### 9.8 tmux Controls

When running:
- `Ctrl+B` then `D` - Detach from session (leave running)
- `Ctrl+B` then `↑`/`↓` - Switch between panes
- `Ctrl+C` in bottom pane - Stop the server
- `tmux attach -t doomsday` - Reattach to session

---

## 10. Hardware Requirements

### 10.1 Minimum (Kiwix-only mode)

| Resource | Requirement |
|----------|-------------|
| CPU | x86_64, 2 cores |
| RAM | 4 GB |
| Storage | 8 GB + data pack size |

### 10.2 Recommended (AI mode)

| Resource | Requirement |
|----------|-------------|
| CPU | x86_64, 4+ cores |
| RAM | 8-16 GB |
| Storage | 32 GB + data pack size |

### 10.3 Model RAM Requirements

| Model | Min RAM | Recommended |
|-------|---------|-------------|
| Qwen3 1.7B (Q8) | 4 GB | 6 GB |
| Qwen3 4B (Q4) | 6 GB | 8 GB |
| Qwen2.5 7B (Q4) | 10 GB | 16 GB |

---

## Appendix A: File Sizes (Estimated)

| Component | Compressed | Uncompressed |
|-----------|------------|--------------|
| Python standalone | 30 MB | 100 MB |
| Ollama binary | 40 MB | 100 MB |
| kiwix-tools | 5 MB | 15 MB |
| TUI binary | 3 MB | 10 MB |
| Web UI | 1 MB | 3 MB |
| Python app + deps | 10 MB | 30 MB |
| **Fat Binary Total** | **~100 MB** | **~260 MB** |

| Data | Compressed | Notes |
|------|------------|-------|
| Qwen3 1.7B Q8 | 1.8 GB | GGUF |
| Wikipedia Medicine Mini | 160 MB | ZIM |
| StackExchange Outdoors | 140 MB | ZIM |
| **Minimal Data Pack** | **~2.2 GB** | |

---

## Appendix B: Why This Architecture?

### Problems with Multi-Service Approach

1. **Systemd complexity** — 5 services with dependencies, ordering, users, permissions
2. **Missing binaries** — Ollama not installed? Build fails silently with placeholder
3. **Environment drift** — Works on dev machine, breaks in OS image
4. **Debugging hell** — Which service failed? Check 5 different logs

### Benefits of Fat Binary

1. **One thing to ship** — Binary + data, that's it
2. **Testable** — Run `./doomsday --data ./data` anywhere
3. **Debuggable** — One process tree, one log stream
4. **Reproducible** — Same binary everywhere
5. **Simple OS integration** — tmux-based boot, no systemd complexity

### Benefits of tmux-Based Boot

1. **Same in dev and prod** — `boot.sh ./dist` works everywhere
2. **Visual debugging** — See server logs in bottom pane
3. **No read-only filesystem issues** — No systemd service installation
4. **Easy to understand** — Just bash scripts
5. **Interactive** — Switch panes, check status, restart easily

### Trade-offs

| Concern | Mitigation |
|---------|------------|
| Large binary size | zstd compression, cached extraction |
| Startup time | Extract once, cache in ~/.cache/doomsday |
| Updates | Replace binary, data pack versioned separately |
| Memory usage | Subprocesses still isolated, same total footprint |
