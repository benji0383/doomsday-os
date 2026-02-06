# Doomsday OS — Technical Specification

> **Version:** 1.0.0  
> **Last Updated:** February 6, 2026  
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
9. [Hardware Requirements](#9-hardware-requirements)

---

## 1. Executive Summary

**Doomsday OS** produces TWO artifacts that together form a complete AI-powered knowledge system:

| Artifact | Description | Typical Size |
|----------|-------------|--------------|
| `doomsday` | Fat binary with ALL runtime code | ~2-5 GB (with GPU libs) |
| `doomsday-data.tar` | Data pack (models + ZIM files) | 2-100 GB |

### Core Principle: "If it runs on your machine, it runs anywhere"

The fat binary is **identical** whether you run it on:
- Your development machine (Linux x86_64)
- Any Linux system with the data pack

### What's in the Fat Binary

```
doomsday (single executable)
├── Python 3.13 interpreter (python-build-standalone)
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
doomsday-data.tar (or .tar.zst with --compressed)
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
│                     DOOMSDAY v1.0                               │
│              "One Binary, One Data Pack"                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   $ ./doomsday serve --data /path/to/data                       │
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
│  Embedded Archive (tar, optionally zstd compressed)             │
│  ├── python/                                                │
│  │   ├── bin/python3.13                                     │
│  │   ├── lib/python3.13/                                    │
│  │   └── lib/python3.13/site-packages/                      │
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
# Run everything (default: TUI mode) - launcher commands (fat binary)
./doomsday serve --data ./data

# Run just the TUI (connects to running API server)
./doomsday tui --api http://localhost:8000 --kiwix http://localhost:8080

# Extract the bundle for inspection/debugging
./doomsday extract --output ./extracted

# Show version and embedded component versions
./doomsday version --verbose

# Development mode (using Python CLI)
uv run doomsday run ./data           # Run with TUI
uv run doomsday run ./data --web     # Run with Web UI in browser
uv run doomsday run ./data --headless  # API server only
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
| Version | 3.13.x |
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

By default, the data pack is an uncompressed tar archive. Use `--compressed` flag
to create a zstd-compressed archive (`.tar.zst`).

```
doomsday-data.tar (or .tar.zst with --compressed)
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

2. **Standalone GGUF Files**: Raw GGUF model files placed in the downloads directory (`~/.cache/doomsday/data/models/`). The build process searches for `.gguf` files matching the configured model IDs.

**Build Process:**
1. Run `doomsday download` to download configured Ollama models
2. Run `doomsday build-data` to package models and ZIM files into the data pack
3. The build will fail with a clear error if models are not found, prompting to run the download command first

### 4.5 Runtime Configuration (Optional)

An optional `config.toml` can be included in the data pack for runtime overrides.
This file is currently reserved for future use.

```toml
# /data/config.toml (optional, planned feature)

[llm]
model = "qwen3:1.7b"         # Default model to load

[server]
host = "0.0.0.0"
port = 8000

[agents]
default = "general"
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
  - kiwix_outline
  - kiwix_read_section
  - kiwix_search_in_article
  - calculator

settings:
  max_tool_iterations: 7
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

| Agent | Purpose | Temperature | Max Tool Iterations |
|-------|---------|-------------|---------------------|
| `medical` | Medical knowledge with safety focus | 0.3 | 7 |
| `general` | General knowledge assistant | 0.7 | 5 |
| `survival` | Wilderness/emergency survival | 0.4 | 6 |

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
| `kiwix_search` | Search for articles | query, limit? |
| `kiwix_outline` | Get article structure | book, path |
| `kiwix_read_section` | Read specific section | book, path, section_path |
| `kiwix_search_in_article` | Find text in article | book, path, query |
| `kiwix_list_books` | List available ZIM files | — |
| `calculator` | Evaluate math expressions | expression |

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
│  DOOMSDAY v1.0                     [Medical Agent] ▼  [?]   │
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
GET  /api/health                     # Health check with service status
GET  /api/agents                     # List available agents
GET  /api/agents/{id}                # Get specific agent info
GET  /api/models                     # List available models
GET  /api/models/{id}                # Get specific model info
POST /api/models/{id}/select         # Set active model
POST /api/chat                       # Chat with agent (SSE stream)
  Body: { agent_id, message, conversation_id?, model_id? }
GET  /api/conversations              # List conversations
GET  /api/conversations/{id}         # Get conversation details
DELETE /api/conversations/{id}       # Delete conversation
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
│     ├─► Download models via Ollama (if not cached)           │
│     ├─► Verify models exist before packaging                 │
│     ├─► Generate manifest.json                               │
│     ├─► Create tar archive (optionally compress with zstd)   │
│     └─► Output: doomsday-data.tar (or .tar.zst)              │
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

# Download ZIM files and models
doomsday download
doomsday download --zim-only
doomsday download --model-only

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

# Build data pack (uncompressed tar by default)
doomsday build-data
doomsday build-data --compressed  # zstd compressed

# Build both binary and data pack
doomsday build-all

# Run with all services (development mode)
doomsday run ./data              # TUI mode
doomsday run ./data --web        # Web UI mode
doomsday run ./data --headless   # API only

# Start API server only (development mode, requires external Ollama/Kiwix)
doomsday serve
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

# Build configuration metadata
version = "1.0.0"
name = "My Doomsday OS"

# Target hardware specifications
[hardware]
ram_gb = 8
storage_gb = 32

# Models to include (supports multiple for runtime selection)
[[models]]
id = "qwen3:1.7b"
name = "Qwen 3 1.7B"
min_ram_gb = 2
size_gb = 1.4

# ZIM files to include
[[zim_files]]
id = "wikipedia_en_medicine_mini"
name = "Wikipedia Medicine (Mini)"
url = "https://download.kiwix.org/zim/wikipedia/wikipedia_en_medicine_mini_2026-01.zim"
size_gb = 0.16

[[zim_files]]
id = "stackexchange_outdoors"
name = "StackExchange Outdoors"
url = "https://download.kiwix.org/zim/stack_exchange/outdoors.stackexchange.com_en_all_2025-12.zim"
size_gb = 0.14

# Build options
include_webui = true
include_tui = true
```

---

## 9. Hardware Requirements

### 9.1 Minimum (Kiwix-only mode)

| Resource | Requirement |
|----------|-------------|
| CPU | x86_64, 2 cores |
| RAM | 4 GB |
| Storage | 8 GB + data pack size |

### 9.2 Recommended (AI mode)

| Resource | Requirement |
|----------|-------------|
| CPU | x86_64, 4+ cores |
| RAM | 8-16 GB |
| Storage | 32 GB + data pack size |

### 9.3 Model RAM Requirements

| Model | Min RAM | Recommended |
|-------|---------|-------------|
| Qwen3 1.7B (Q8) | 4 GB | 6 GB |
| Qwen3 4B (Q4) | 6 GB | 8 GB |
| Qwen2.5 7B (Q4) | 10 GB | 16 GB |

---

## Appendix A: File Sizes (Estimated)

| Component | Size | Notes |
|-----------|------|-------|
| Python standalone | ~65 MB | x86_64 (42 MB for aarch64) |
| Ollama binary | ~1.7 GB | Includes CUDA/ROCm libraries |
| kiwix-tools | ~21 MB | kiwix-serve + kiwix-manage |
| TUI binary | ~10 MB | Rust ratatui |
| Web UI | ~2 MB | SvelteKit static build |
| Python app + deps | ~30 MB | Installed site-packages |
| **Fat Binary Total** | **~2-5 GB** | Depends on GPU lib inclusion |

Note: Use `--skip-gpu-libs` during build to create a smaller binary (~200MB) 
that only includes CPU optimization libraries.

| Data | Size | Notes |
|------|------|-------|
| Qwen3 1.7B | ~1.4 GB | Ollama format |
| Wikipedia Medicine Mini | ~160 MB | ZIM |
| StackExchange Outdoors | ~140 MB | ZIM |
| **Minimal Data Pack** | **~1.7 GB** | |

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
5. **Simple deployment** — No complex installation or configuration

### Trade-offs

| Concern | Mitigation |
|---------|------------|
| Large binary size | zstd compression, cached extraction |
| Startup time | Extract once, cache in ~/.cache/doomsday |
| Updates | Replace binary, data pack versioned separately |
| Memory usage | Subprocesses still isolated, same total footprint |
