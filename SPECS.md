# Doomsday OS — Technical Specification

> **Version:** 3.0.0  
> **Last Updated:** January 25, 2026  
> **Status:** Draft — Pivot to Agent Architecture  

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [System Architecture](#2-system-architecture)
3. [Agent Framework](#3-agent-framework)
4. [Tool System](#4-tool-system)
5. [Technology Stack](#5-technology-stack)
6. [Builder Utility](#6-builder-utility)
7. [Runtime Environment](#7-runtime-environment)
8. [User Interface](#8-user-interface)
9. [Data Storage](#9-data-storage)
10. [Hardware Requirements](#10-hardware-requirements)

---

## 1. Executive Summary

**Doomsday OS** is a build system that generates custom, bootable, air-gapped operating systems powered by **AI Agents**. Unlike traditional RAG systems that rely on pre-computed embeddings, Doomsday OS uses an agentic architecture where LLMs autonomously use tools to retrieve and synthesize information.

### Core Principles

| Principle | Description |
|-----------|-------------|
| **Agent-First** | AI Agents with tools are the primary interface, not search |
| **Offline-First** | Zero network dependency at runtime; all assets bundled |
| **Tool-Based Retrieval** | LLMs use Kiwix tools instead of pre-computed embeddings |
| **Portable** | Boots from USB on any x86_64 hardware |
| **Multi-Agent** | Specialized agents for different domains (medical, survival, general) |
| **Conversational** | Persistent conversations with agent context |

### What's Different from v2.0

| v2.0 (RAG-First) | v3.0 (Agent-First) |
|------------------|-------------------|
| Pre-computed embeddings | Tool-based retrieval |
| Hours of ingestion time | No ingestion required |
| Fixed retrieval pipeline | Agentic reasoning loops |
| Single RAG service | Multiple specialized agents |
| Query → Retrieve → Generate | Query → Think → Tool → Think → Answer |

### System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     DOOMSDAY OS v3.0                            │
│                   "An OS of AI Agents"                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  USER ──► AGENT ──► TOOLS ──► KNOWLEDGE                         │
│            │                      │                             │
│            │    ┌─────────────────┘                             │
│            │    │                                               │
│            ▼    ▼                                               │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    AGENT RUNTIME                         │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐                  │   │
│  │  │ Medical │  │ General │  │Survival │  ... more        │   │
│  │  │  Agent  │  │  Agent  │  │  Agent  │                  │   │
│  │  └────┬────┘  └────┬────┘  └────┬────┘                  │   │
│  │       │            │            │                        │   │
│  │       └────────────┼────────────┘                        │   │
│  │                    ▼                                     │   │
│  │  ┌─────────────────────────────────────────────────┐    │   │
│  │  │              TOOL LIBRARY                        │    │   │
│  │  │  kiwix_search │ kiwix_read │ calculator │ ...   │    │   │
│  │  └─────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    SERVICES                              │   │
│  │     Ollama (LLM)  │  Kiwix (ZIM)  │  Agent API          │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. System Architecture

### 2.1 Builder Utility (Host-Side)

The builder runs on the user's machine before deployment:

1. **CLI Interface** — Interactive setup with Rich/Textual TUI
2. **ZIM Selection** — Choose which knowledge bases to include
3. **Model Selection** — Choose LLM model based on target hardware
4. **Download Manager** — Resumable downloads with verification
5. **Image Generator** — Create bootable ISO/IMG

**No ingestion phase.** Unlike v2.0, there's no embedding generation or vector database creation. The builder simply bundles ZIM files and the LLM model.

### 2.2 Runtime Environment (Target-Side)

The runtime boots from USB and provides:

1. **Agent Runtime** — Loads and manages AI agents
2. **Tool Library** — Executes tools on behalf of agents
3. **Ollama** — LLM inference server
4. **Kiwix** — ZIM file server for knowledge retrieval
5. **User Interfaces** — TUI and Web UI

### 2.3 Request Flow

```
User Question
     │
     ▼
┌─────────────────────────────────────────────────────────────┐
│ 1. AGENT SELECTION                                          │
│    User selects agent or system routes based on question    │
└─────────────────────────────────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────────────────────────────────┐
│ 2. GATHER PHASE (Agentic Loop)                              │
│    Agent uses tools to gather information:                  │
│    - kiwix_search("acetaminophen")                          │
│    - kiwix_get_article_outline(book, path)                  │
│    - kiwix_read_article_section(book, path, section)        │
│    - kiwix_search_in_article(book, path, term)              │
│    Repeat until ready_to_answer()                           │
└─────────────────────────────────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────────────────────────────────┐
│ 3. ANSWER PHASE                                             │
│    Agent synthesizes gathered information into response     │
│    with citations and safety warnings where appropriate     │
└─────────────────────────────────────────────────────────────┘
     │
     ▼
Response with Citations
```

### 2.4 Operational Modes

| Mode | RAM | Capability |
|------|-----|------------|
| **AI Mode** | 8GB+ | Full agent capability with LLM |
| **Kiwix-Only** | 4-7GB | Manual Kiwix browsing, no AI agents |

---

## 3. Agent Framework

### 3.1 Agent Definition

Agents are defined as **system prompt + tools + optional logic**. Two formats are supported:

#### Simple Agents (YAML)

For agents that just need a prompt and tool list:

```yaml
# agents/general.yaml
id: general
name: General Assistant
description: General-purpose knowledge assistant
version: 1.0.0

prompt: |
  You are a helpful knowledge assistant with access to an offline encyclopedia.
  
  Use your tools to search for information before answering.
  Always cite your sources.
  If you can't find information, say so clearly.

tools:
  - kiwix_search
  - kiwix_get_article_outline
  - kiwix_read_article_section
  - kiwix_search_in_article

settings:
  max_tool_iterations: 5
  temperature: 0.7
```

#### Complex Agents (Python)

For agents that need custom logic (like the two-phase gather/answer pattern):

```python
# agents/medical/agent.py
from doomsday.agents import BaseAgent, AgentConfig
from doomsday.tools import ToolRegistry

class MedicalAgent(BaseAgent):
    """Medical assistant with two-phase reasoning."""
    
    id = "medical"
    name = "Medical Assistant"
    description = "Medical knowledge with safety-first responses"
    
    def __init__(self, config: AgentConfig, tools: ToolRegistry):
        super().__init__(config, tools)
        self.gather_prompt = """..."""  # Phase 1 prompt
        self.answer_prompt = """..."""  # Phase 2 prompt
    
    async def process(self, question: str, conversation: Conversation) -> str:
        # Phase 1: Gather information
        context = await self.gather_phase(question)
        
        # Phase 2: Generate answer
        return await self.answer_phase(question, context)
```

### 3.2 Default Agents

#### Medical Assistant
- **ID:** `medical`
- **Type:** Python (complex two-phase logic)
- **Purpose:** Medical questions with safety-first responses
- **Special Features:**
  - Two-phase reasoning (gather → answer)
  - Safety warnings for medication interactions
  - Dosage information with explicit caveats
  - Emergency guidance with clear action steps

#### General Assistant
- **ID:** `general`
- **Type:** YAML (simple)
- **Purpose:** General knowledge questions
- **Tools:** All Kiwix tools
- **Behavior:** Search → Read → Answer with citations

#### Survival Guide
- **ID:** `survival`
- **Type:** YAML (simple)
- **Purpose:** Wilderness survival, emergency preparedness
- **Tools:** All Kiwix tools
- **Special Features:**
  - Step-by-step procedural guidance
  - Priority-ordered action lists
  - Environmental considerations

### 3.3 Agent Manifest

Each agent directory contains:

```
agents/
├── medical/
│   ├── manifest.yaml      # Agent metadata
│   ├── agent.py           # Python implementation (if complex)
│   ├── prompts/
│   │   ├── gather.md      # Gather phase prompt
│   │   └── answer.md      # Answer phase prompt
│   └── tests/
│       └── test_cases.yaml
├── general/
│   └── manifest.yaml      # Simple YAML agent
└── survival/
    └── manifest.yaml
```

**manifest.yaml schema:**

```yaml
id: medical
name: Medical Assistant
description: Medical knowledge assistant with safety-first responses
version: 1.0.0
type: python  # or "simple"
entrypoint: agent:MedicalAgent  # for Python agents

tools:
  - kiwix_search
  - kiwix_get_article_outline
  - kiwix_read_article_section
  - kiwix_search_in_article

settings:
  max_tool_iterations: 6
  temperature: 0.3
  
# For simple agents, include prompt directly
prompt: null  # or inline prompt for simple agents
prompt_file: prompts/system.md  # or reference external file
```

---

## 4. Tool System

### 4.1 Tool Definition

Tools are Python functions with metadata manifests:

```
tools/
├── kiwix_search/
│   ├── manifest.json
│   └── tool.py
├── kiwix_read_article/
│   ├── manifest.json
│   └── tool.py
├── calculator/
│   ├── manifest.json
│   └── tool.py
└── ...
```

#### manifest.json

```json
{
  "name": "kiwix_search",
  "description": "Search Kiwix encyclopedia for articles matching a query",
  "version": "1.0.0",
  "entrypoint": "tool:execute",
  "parameters": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "Search query (article titles and content)"
      },
      "book": {
        "type": "string",
        "description": "Optional: specific ZIM book to search"
      },
      "limit": {
        "type": "integer",
        "description": "Maximum results to return",
        "default": 5
      }
    },
    "required": ["query"]
  },
  "returns": {
    "type": "array",
    "description": "List of matching articles with title, path, and snippet"
  }
}
```

#### tool.py

```python
# tools/kiwix_search/tool.py
from doomsday.tools import ToolContext, ToolResult

async def execute(ctx: ToolContext, query: str, book: str = None, limit: int = 5) -> ToolResult:
    """Search Kiwix for articles."""
    results = await ctx.kiwix.search(query, book=book, limit=limit)
    return ToolResult(
        success=True,
        data=results,
        summary=f"Found {len(results)} articles for '{query}'"
    )
```

### 4.2 Core Tools (v1.0)

| Tool | Description | Parameters |
|------|-------------|------------|
| `kiwix_search` | Search for articles | query, book?, limit? |
| `kiwix_get_article_outline` | Get article intro + TOC | book, path |
| `kiwix_read_article_section` | Read specific section | book, path, section_index |
| `kiwix_search_in_article` | Find text in article | book, path, search_term |
| `kiwix_list_books` | List available ZIM books | — |
| `calculator` | Basic math operations | expression |

### 4.3 Future Tools (v1.1+)

| Tool | Description | Version |
|------|-------------|---------|
| `rag_search` | Vector + BM25 hybrid search | v1.1 |
| `code_execute` | Safe Python code execution | v1.1 |
| `unit_convert` | Unit conversions | v1.1 |
| `timer` | Set reminders/timers | v1.2 |

---

## 5. Technology Stack

### 5.1 Builder Utility

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Language** | Python 3.12+ | Rich ecosystem, rapid development |
| **CLI Framework** | Typer + Rich | Beautiful CLI output |
| **HTTP Client** | httpx | Async downloads with resume |
| **Hashing** | BLAKE3 | Fast integrity verification |
| **Configuration** | Pydantic + TOML | Type-safe config |
| **Image Building** | mkosi | Reproducible images |

### 5.2 Runtime Environment

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Base OS** | Fedora IoT | Immutable, OSTree-based |
| **Init** | systemd | Standard service management |
| **LLM Server** | Ollama | Simple API, model management |
| **Knowledge Server** | kiwix-serve | ZIM file serving |
| **Agent Runtime** | Custom Python | FastAPI-based service |
| **Python** | python-build-standalone | Bundled, isolated interpreter |

### 5.3 Agent Runtime

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Framework** | FastAPI | Async, modern, fast |
| **Agent Loading** | Dynamic imports | Hot-reload agents |
| **Tool Registry** | Plugin system | Extensible tool library |
| **LLM Client** | ollama-python | Official Ollama bindings |
| **Kiwix Client** | httpx | Async HTTP to kiwix-serve |
| **Conversation Store** | SQLite | Lightweight, file-based |

### 5.4 User Interfaces

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **TUI** | Rust (ratatui + crossterm) | Fast startup, single binary, native performance |
| **Web UI** | SvelteKit (static) | Fast, minimal JS, SSG |
| **API** | REST + SSE | Streaming responses |

### 5.5 TUI Architecture (Rust)

The Rust-based TUI client provides a terminal chat interface with excellent performance and reliability:

```
tui/                          # Standalone Rust project
├── Cargo.toml               # Rust project configuration
├── SPECS.md                 # TUI specification
├── TASKS.md                 # TUI task tracking
├── src/
│   ├── lib.rs               # Library exports
│   ├── main.rs              # Binary entry point
│   ├── api.rs               # HTTP API client (reqwest + SSE)
│   ├── app.rs               # Application state and event loop
│   ├── events.rs            # Keyboard/terminal events (crossterm)
│   ├── ui.rs                # UI layout (ratatui)
│   └── widgets.rs           # Custom widgets
└── tests/
    └── api_integration.rs   # API integration tests (11 tests)
```

**Key Features:**
- Single native binary (~10MB)
- Instant startup (<100ms)
- Low memory usage (<20MB)
- Full API client with SSE streaming
- Vim-style keybindings (j/k, g/G, Tab, etc.)
- Agent and model selection modals
- Conversation management

**Building and Running:**
```bash
cd tui
cargo build --release
./target/release/doomsday-tui --api-url http://localhost:8000
```

See [tui/SPECS.md](tui/SPECS.md) for detailed TUI specification.

---

## 6. Builder Utility

### 6.1 Commands

```
doomsday 1.0.0
Build your AI-powered survival OS

COMMANDS:
    init        Create configuration (interactive TUI)
    catalog     Browse available ZIM files and models
    download    Download selected assets
    build       Generate bootable image
    serve       Start agent runtime server (development)
    tui         Launch terminal chat interface
    verify      Verify image integrity

OPTIONS:
    -c, --config <FILE>    Config file [default: doomsday.toml]
    -v, --verbose          Increase verbosity
    -y, --yes              Skip confirmations
```

### 6.2 Configuration Schema

```toml
# doomsday.toml

[target]
ram_gb = 16                    # Target system RAM
storage_gb = 64                # Target storage size
mode = "ai"                    # "ai" or "kiwix-only"

# Multi-Model Support
# -------------------
# Users can include multiple LLM models in their image, providing flexibility
# to choose different models at runtime based on:
# - Task complexity (larger model for complex reasoning)
# - Speed requirements (smaller model for quick responses)
# - Resource availability (swap models based on current RAM usage)

[[models]]
id = "qwen3:4b"                # Primary model - best balance
name = "Qwen 3 4B"
min_ram_gb = 4

[[models]]
id = "qwen3:1.7b"              # Fallback model - for low resources
name = "Qwen 3 1.7B"
min_ram_gb = 2

# For single model, omit additional entries:
# [[models]]
# id = "qwen2.5:7b-instruct"
# name = "Qwen 2.5 7B"
# min_ram_gb = 16

[knowledge]
# ZIM files to include
zim_files = [
    "wikipedia_en_medicine_maxi",
    "wikipedia_en_all_maxi",
    "wikihow_en_all_maxi",
    "stackexchange_outdoors",
]

[agents]
# Agents to include (all included by default)
enabled = ["medical", "general", "survival"]

[build]
output = "./doomsday-os.iso"
default_interface = "tui"      # "tui" or "gui"
compression = "zstd"
```

### 6.3 Build Process

```
┌──────────────────────────────────────────────────────────────┐
│                      BUILD PIPELINE                          │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  1. VALIDATE CONFIG                                          │
│     ├─► Check target RAM supports all selected models        │
│     ├─► Calculate total storage requirements                 │
│     └─► Warn if ZIM/models selection exceeds storage         │
│                                                              │
│  2. DOWNLOAD ASSETS                                          │
│     ├─► Download ZIM files (with resume support)             │
│     ├─► Download all LLM models (GGUF via Ollama)            │
│     └─► Verify BLAKE3 checksums                              │
│                                                              │
│  3. ASSEMBLE IMAGE                                           │
│     ├─► Create base OS (mkosi)                               │
│     ├─► Copy ZIM files to /data/zim/                         │
│     ├─► Configure Ollama with all models                     │
│     ├─► Install agent runtime + tools                        │
│     ├─► Configure systemd services                           │
│     └─► Set up GRUB bootloader with branding                 │
│                                                              │
│  4. GENERATE OUTPUT                                          │
│     ├─► Create hybrid ISO                                    │
│     ├─► Generate checksum file                               │
│     └─► Print final statistics                               │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

---

## 7. Runtime Environment

### 7.1 Service Architecture

```
┌────────────────────────────────────────────────────────────┐
│                    RUNTIME SERVICES                        │
├────────────────────────────────────────────────────────────┤
│                                                            │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐   │
│   │   AGENT     │    │   OLLAMA    │    │   KIWIX     │   │
│   │   RUNTIME   │◄──►│   :11434    │    │   :8080     │   │
│   │   :8000     │    │   (LLM)     │    │ (kiwix-     │   │
│   │  (FastAPI)  │◄───┼─────────────┼───►│   serve)    │   │
│   │   + WebUI   │    └─────────────┘    └─────────────┘   │
│   └─────────────┘                                          │
│          │                                                 │
│          │ REST + SSE                                      │
│          ▼                                                 │
│   ┌─────────────┐    ┌─────────────┐                      │
│   │   WEB UI    │    │     TUI     │                      │
│   │  (browser)  │    │   (Rust)    │                      │
│   │             │    │             │                      │
│   └─────────────┘    └─────────────┘                      │
│                                                            │
│   ┌───────────────────────────────────────────────────┐   │
│   │              SHARED DATA PATHS                     │   │
│   │  /data/zim/         ZIM knowledge files            │   │
│   │  /data/models/      Ollama models                  │   │
│   │  /data/conversations/  Conversation history        │   │
│   │  /data/agents/      Custom agent configs           │   │
│   └───────────────────────────────────────────────────┘   │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

### 7.2 Agent Runtime API

```
POST /api/chat
  Body: { agent_id, conversation_id?, message, model_id? }
  Returns: SSE stream of response chunks

GET /api/agents
  Returns: List of available agents

GET /api/conversations
  Returns: List of conversations with metadata

GET /api/conversations/{id}
  Returns: Conversation history

DELETE /api/conversations/{id}
  Deletes conversation

GET /api/models
  Returns: List of available LLM models with compatibility info
  
GET /api/models/{id}
  Returns: Detailed model information (size, RAM requirements, etc.)

POST /api/models/{id}/select
  Body: { }
  Selects a model as the active model for new chats
  Returns: { status, model_id, model_name }

GET /api/health
  Returns: Service health status including active model
```

### 7.3 Streaming Event Architecture

The `/api/chat` endpoint returns a Server-Sent Event (SSE) stream that provides
real-time visibility into the agent's reasoning and tool usage. Events are
streamed as JSON objects with a `type` field.

**Two-Phase Processing:**
1. **Gather Phase**: Agent uses tools to collect information (JSON mode for structured output)
2. **Answer Phase**: Agent streams the final answer token-by-token (natural language mode)

```
Event Types:
  - tool_call:   Agent is calling a tool (before execution)
  - tool_result: Tool execution completed (after execution)
  - message:     A chunk of the agent's response text (streamed token-by-token)
  - done:        Response is complete
  - error:       An error occurred

Example Stream (simple question):
  data: {"type": "message", "content": "Hello"}
  data: {"type": "message", "content": ","}
  data: {"type": "message", "content": " how"}
  data: {"type": "message", "content": " can"}
  data: {"type": "message", "content": " I"}
  data: {"type": "message", "content": " help"}
  data: {"type": "message", "content": "?"}
  data: {"type": "done", "conversation_id": "abc123", "message_count": 2}

Example Stream (with tool usage):
  data: {"type": "tool_call", "name": "kiwix_search", "arguments": {"query": "aspirin dosage"}}
  data: {"type": "tool_result", "name": "kiwix_search", "success": true, "result": "Found 5 articles..."}
  data: {"type": "tool_call", "name": "kiwix_read_article_section", "arguments": {...}}
  data: {"type": "tool_result", "name": "kiwix_read_article_section", "success": true, "result": "..."}
  data: {"type": "message", "content": "The"}
  data: {"type": "message", "content": " maximum"}
  data: {"type": "message", "content": " daily"}
  data: {"type": "message", "content": " dose"}
  ... (more tokens)
  data: {"type": "done", "conversation_id": "abc123", "message_count": 2}
```

This architecture enables:
- **Real-time token streaming** of the agent's response as it's generated
- Real-time display of tool usage in both TUI and Web UI
- Progress indicators during tool execution
- Debugging of agent reasoning
- Cancellation of long-running operations

### 7.4 Boot Sequence

```
┌─────────────────────────────────────────────────────────────┐
│                      BOOT SEQUENCE                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  1. GRUB → Select TUI or GUI mode                           │
│                                                             │
│  2. Kernel + initramfs                                      │
│                                                             │
│  3. systemd starts services:                                │
│     ├─► zram.service (memory compression)                   │
│     ├─► kiwix.service (ZIM server)                          │
│     ├─► ollama.service (LLM server)                         │
│     └─► agent-runtime.service (Agent API + Web UI)          │
│                                                             │
│  4. First-boot init TUI shows:                              │
│     ├─► Loading Ollama...                                   │
│     ├─► Warming up model...                                 │
│     ├─► Starting Kiwix...                                   │
│     ├─► Loading agents...                                   │
│     └─► System ready!                                       │
│                                                             │
│  5. Launch interface:                                       │
│     ├─► TUI mode: doomsday-tui                              │
│     └─► GUI mode: labwc + Firefox → localhost:8000          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 7.5 Data Partition Handling

The `/data` directory contains all mutable data (ZIM files, models, conversations).
When booting, the system handles two scenarios:

1. **Persistent Data Partition** (DOOMSDAY_DATA label exists):
   - The partition is mounted at `/data`
   - Data persists across reboots
   - Ideal for installed systems or USB with separate data partition

2. **Tmpfs Fallback** (no DOOMSDAY_DATA partition):
   - A tmpfs is mounted at `/data` with 50% of RAM
   - Bundled ZIM files and models are copied from `/opt/doomsday/`
   - **WARNING**: Data does NOT persist across reboots
   - System displays warning about non-persistence
   - Suitable for quick testing or read-only USB boot

The fstab uses `nofail` and `x-systemd.device-timeout=0` to allow graceful
boot when the data partition is absent. The first-boot script handles the
tmpfs fallback automatically.

---

## 8. User Interface

### 8.1 TUI Interface

```
┌─────────────────────────────────────────────────────────────┐
│ DOOMSDAY OS v1.0                    [Medical] ⚕️  RAM: 12GB │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Conversations          │  Chat                             │
│  ─────────────────────  │  ─────────────────────────────    │
│  > Flu medication ⚕️    │  Model: [Qwen 3 4B ▾]             │
│    Water purification 🏕️│                                   │
│    Snake bites 🏕️      │  You: I took Theraflu for my     │
│    General questions    │  cold. Can I take Tylenol too?   │
│                         │                                   │
│                         │  Medical Agent:                   │
│                         │  ⚠️ CAUTION - CHECK LABELS FIRST  │
│                         │                                   │
│                         │  Theraflu typically contains      │
│                         │  acetaminophen (paracetamol),     │
│                         │  which is the same active...      │
│                         │                                   │
│                         │  [Sources: Acetaminophen,         │
│                         │   Cold medicine - Wikipedia]      │
│                         │                                   │
├─────────────────────────┴───────────────────────────────────┤
│ [Tab] Switch agent  [m] Models  [/] Search  [?] Help  [:q] Quit │
└─────────────────────────────────────────────────────────────┘
```

**Key Bindings:**
- `Tab` — Cycle between agents
- `m` — Open model selector
- `/` — Search conversations
- `j/k` — Navigate messages
- `g/G` — Top/bottom
- `o` — Open source in Kiwix browser
- `:kiwix` — Open Kiwix browser
- `:model [name]` — Switch to specified model
- `:models` — List available models
- `:gui` — Switch to GUI mode
- `:q` — Quit

### 8.2 Web UI

The Web UI is built with SvelteKit and served as static files by the FastAPI agent runtime:

- **Technology:** SvelteKit with adapter-static for production builds
- **Serving:** Static files served by FastAPI at `http://localhost:8000`
- **No separate server:** Web UI is bundled with the agent runtime (no nginx/caddy needed)

**Features:**
- Chat interface with agent selector
- Conversation sidebar
- Source citations as clickable links to Kiwix
- Markdown rendering with syntax highlighting
- Dark theme optimized for low-light reading
- Real-time streaming via SSE
- Tool call visibility (collapsible panels)

---

## 9. Data Storage

### 9.1 Conversation Schema

```sql
-- conversations.db (SQLite)

CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    title TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,  -- 'user', 'assistant', 'tool'
    content TEXT NOT NULL,
    tool_name TEXT,      -- for tool messages
    tool_params TEXT,    -- JSON
    tool_result TEXT,    -- JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
);

CREATE TABLE citations (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL,
    book TEXT NOT NULL,
    path TEXT NOT NULL,
    title TEXT,
    section TEXT,
    FOREIGN KEY (message_id) REFERENCES messages(id)
);
```

### 9.2 Directory Structure

```
/data/
├── zim/                    # ZIM knowledge files
│   ├── wikipedia_en_medicine_maxi_2025-09.zim
│   ├── wikipedia_en_all_maxi_2025-09.zim
│   └── wikihow_en_all_maxi_2025-09.zim
├── models/                 # Ollama models
│   └── manifests/
│       └── registry.ollama.ai/
├── conversations/          # SQLite database
│   └── conversations.db
└── agents/                 # Custom user agents (future)
    └── custom/
```

---

## 10. Hardware Requirements

### 10.1 Minimum Requirements

| Component | AI Mode | Kiwix-Only |
|-----------|---------|------------|
| **RAM** | 8 GB | 4 GB |
| **Storage** | 32 GB+ | 16 GB+ |
| **CPU** | x86_64, 4 cores | x86_64, 2 cores |
| **Boot** | UEFI or Legacy BIOS | UEFI or Legacy BIOS |

### 10.2 Model Compatibility

The model recommender shows which models will run on the target hardware and which won't, without forcing a specific choice. Users can include multiple models in their image.

| Model | Min RAM | Size | Use Case |
|-------|---------|------|----------|
| `qwen3:1.7b` | 2 GB | 1.4 GB | Ultra-lightweight, basic capability |
| `gemma2:2b` | 2 GB | 1.6 GB | Simple tasks, summarization |
| `llama3.2:3b` | 4 GB | 2.0 GB | Fast general-purpose |
| `phi4-mini` | 4 GB | 2.4 GB | Strong math/logic |
| `qwen3:4b` | 4 GB | 2.5 GB | Best balance of size/quality |
| `nemotron-mini:4b` | 4 GB | 2.7 GB | Optimized RAG/function calling |
| `mistral:7b` | 8 GB | 4.1 GB | Premium quality |

**Multi-Model Strategy:**
- Include a primary model for best quality (e.g., `qwen3:4b`)
- Include a fallback model for resource-constrained scenarios (e.g., `qwen3:1.7b`)
- Users can switch models at runtime via TUI (:model command) or API

### 10.3 Storage Estimates

| Content | Size |
|---------|------|
| Base OS | ~2 GB |
| LLM Model (7B Q4) | ~4 GB |
| Wikipedia Medicine | ~2 GB |
| Wikipedia All | ~100 GB |
| WikiHow | ~20 GB |

---

## Appendix A: Comparison with RAG

| Aspect | RAG (v2.0) | Agents (v3.0) |
|--------|------------|---------------|
| **Build Time** | Hours (embedding) | Minutes (download only) |
| **Storage** | ZIM + Vectors | ZIM only |
| **Retrieval** | Fixed pipeline | Dynamic tool use |
| **Flexibility** | Query → Retrieve → Generate | Agent decides what to search |
| **Multi-step** | Single retrieval | Iterative tool calls |
| **Transparency** | Black box retrieval | Visible tool calls |

---

## Appendix B: Future Roadmap

### v1.1 (RAG as Tool)
- Add `rag_search` tool for hybrid vector + BM25 search
- Optional embedding generation during build
- Best of both worlds: agent reasoning + semantic search

### v1.2 (Installable Mode)
- Calamares installer for persistent installation
- User data persistence across reboots

### v1.3 (Cross-Platform Builder)
- Windows/macOS builder support
- aarch64 runtime support

---

*Last Updated: January 26, 2026*
