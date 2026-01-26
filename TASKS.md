# Doomsday OS — Project Tasks

> **Version:** 3.0.0  
> **Created:** January 24, 2026  
> **Updated:** January 25, 2026  
> **Status:** Pivot to Agent Architecture  

---

## Project Structure

```
doomsday-os/
├── src/
│   └── doomsday/                 # Main Python package
│       ├── __init__.py
│       ├── __main__.py           # Entry point
│       ├── cli/                  # CLI commands (Typer + Rich)
│       │   ├── __init__.py
│       │   ├── main.py
│       │   ├── init.py
│       │   ├── catalog.py
│       │   ├── download.py
│       │   └── build.py
│       ├── config/               # Configuration
│       │   ├── __init__.py
│       │   ├── schema.py         # Pydantic models
│       │   └── loader.py
│       ├── download/             # Download manager
│       │   ├── __init__.py
│       │   ├── client.py
│       │   └── progress.py
│       ├── agents/               # Agent framework
│       │   ├── __init__.py
│       │   ├── base.py           # BaseAgent class
│       │   ├── loader.py         # Agent discovery/loading
│       │   ├── registry.py       # Agent registry
│       │   └── builtin/          # Built-in agents
│       │       ├── medical/
│       │       │   ├── manifest.yaml
│       │       │   ├── agent.py
│       │       │   └── prompts/
│       │       ├── general/
│       │       │   └── manifest.yaml
│       │       └── survival/
│       │           └── manifest.yaml
│       ├── tools/                # Tool framework
│       │   ├── __init__.py
│       │   ├── base.py           # Tool base classes
│       │   ├── registry.py       # Tool discovery/loading
│       │   └── builtin/          # Built-in tools
│       │       ├── kiwix_search/
│       │       │   ├── manifest.json
│       │       │   └── tool.py
│       │       ├── kiwix_read/
│       │       ├── kiwix_outline/
│       │       ├── kiwix_search_in_article/
│       │       └── calculator/
│       ├── runtime/              # Agent runtime service
│       │   ├── __init__.py
│       │   ├── api.py            # FastAPI app
│       │   ├── chat.py           # Chat endpoint
│       │   ├── conversations.py  # Conversation management
│       │   └── kiwix_client.py   # Kiwix API client
│       └── image/                # Image generation
│           ├── __init__.py
│           └── builder.py
│
├── runtime/                      # Runtime OS configuration
│   ├── systemd/                  # Service definitions
│   │   ├── ollama.service
│   │   ├── kiwix.service
│   │   ├── agent-runtime.service
│   │   └── doomsday-tui.service
│   ├── mkosi/                    # Image build config
│   └── grub/                     # Bootloader config
│
├── tui/                          # Rust TUI client
│   ├── Cargo.toml               # Rust project config
│   ├── SPECS.md                 # TUI specification
│   ├── TASKS.md                 # TUI task tracking
│   └── src/
│       ├── lib.rs               # Library exports
│       ├── main.rs              # Binary entry point
│       ├── api.rs               # HTTP API client
│       ├── app.rs               # Application state
│       ├── events.rs            # Event handling
│       ├── ui.rs                # UI rendering
│       └── widgets.rs           # Custom widgets
│
├── webui/                        # SvelteKit Web interface
│   ├── package.json
│   ├── svelte.config.js
│   ├── vite.config.ts
│   └── src/
│       ├── app.html             # HTML template
│       ├── lib/
│       │   ├── api.ts           # API client
│       │   ├── stores.ts        # Svelte stores
│       │   ├── types.ts         # TypeScript types
│       │   └── components/
│       │       ├── ChatMessage.svelte
│       │       ├── ChatInput.svelte
│       │       ├── ChatPanel.svelte
│       │       └── Sidebar.svelte
│       └── routes/
│           ├── +layout.svelte
│           └── +page.svelte
│
├── prototype/                    # Vertical slice (reference)
│   ├── ai_tools_mode.py          # Two-phase agent reference
│   ├── tool_calling_test.py      # Tool calling reference
│   └── ...
│
├── data/                         # Data definitions
│   ├── catalog.toml              # ZIM file catalog
│   └── models.toml               # LLM model definitions
│
├── tests/
├── docs/
├── pyproject.toml
├── SPECS.md
├── TASKS.md
└── README.md
```

---

## Task Categories

| Category | Description | Priority |
|----------|-------------|----------|
| 🧪 **Prototype** | Vertical slice validation | ✅ DONE |
| 🏗️ **Infrastructure** | Project setup, packaging | P0 |
| 🔧 **Tool Framework** | Tool system implementation | P0 |
| 🤖 **Agent Framework** | Agent system implementation | P0 |
| 📥 **Builder CLI** | Download and config | P1 |
| 🌐 **Runtime Service** | FastAPI agent runtime | P1 |
| 🖥️ **TUI Client** | Textual chat interface | P1 |
| 💿 **Image Builder** | ISO generation | P2 |
| 🌐 **Web UI** | SvelteKit interface | P2 |
| 🐧 **Runtime OS** | Base OS configuration | P2 |
| 📚 **Documentation** | User & dev docs | P3 |

---

## Phase 0: Prototype Validation ✅ COMPLETED

> **Status:** The prototype in `prototype/` validates the agent approach works.

### Key Learnings from Prototype

- [x] **VS-013**: Kiwix-serve API works for tool-based retrieval
- [x] **VS-014**: Tool calling with JSON output works reliably
- [x] **VS-015**: Two-phase (gather → answer) pattern is effective
- [x] **VS-016**: Agent can use multiple tools iteratively
- [x] **VS-017**: Safety-first medical responses are achievable

**Prototype Files (Reference Implementation):**
- `ai_tools_mode.py` — Two-phase agent with gather/answer
- `tool_calling_test.py` — Tool calling mechanics
- `zim_extractor.py` — ZIM file handling (for future RAG tool)

---

## Phase 1: Foundation (Weeks 1-2)

### 🏗️ Infrastructure Setup

- [x] **INFRA-001**: Initialize project with pyproject.toml ✅ *2026-01-24*
  ```toml
  [project]
  name = "doomsday"
  version = "1.0.0"
  dependencies = [
      "typer[all]>=0.9.0",
      "rich>=13.7.0",
      "textual>=0.47.0",
      "httpx>=0.26.0",
      "pydantic>=2.5.0",
      "tomli>=2.0.0",
      "fastapi>=0.109.0",
      "uvicorn>=0.27.0",
      "ollama>=0.1.0",
      "aiosqlite>=0.19.0",
  ]
  ```
- [x] **INFRA-002**: Create package structure (`src/doomsday/`) ✅ *2026-01-24*
- [x] **INFRA-003**: Set up `__main__.py` entry point ✅ *2026-01-24*
- [x] **INFRA-004**: Configure uv for dependency management ✅ *2026-01-24*
- [x] **INFRA-005**: Create comprehensive .gitignore ✅ *2026-01-24*
- [x] **INFRA-007**: Create README.md ✅ *2026-01-24*

### 🔧 Tool Framework

- [x] **TOOL-001**: Define `ToolContext` class ✅ *2026-01-24*
  ```python
  @dataclass
  class ToolContext:
      kiwix: KiwixClient
      config: ToolConfig
  ```
- [x] **TOOL-002**: Define `ToolResult` class ✅ *2026-01-24*
  ```python
  @dataclass
  class ToolResult:
      success: bool
      data: Any
      summary: str
      error: str | None = None
  ```
- [x] **TOOL-003**: Create `Tool` base protocol ✅ *2026-01-24*
- [x] **TOOL-004**: Implement tool manifest JSON schema ✅ *2026-01-24*
- [x] **TOOL-005**: Create `ToolRegistry` for tool discovery ✅ *2026-01-24*
- [x] **TOOL-006**: Implement dynamic tool loading from directories ✅ *2026-01-24*

### 🔧 Built-in Tools

- [x] **TOOL-010**: Implement `kiwix_search` tool ✅ *2026-01-24*
  - manifest.json with parameter schema
  - tool.py with execute function
  - Unit tests
- [x] **TOOL-011**: Implement `kiwix_get_article_outline` tool ✅ *2026-01-24*
- [x] **TOOL-012**: Implement `kiwix_read_article_section` tool ✅ *2026-01-24*
- [x] **TOOL-013**: Implement `kiwix_search_in_article` tool ✅ *2026-01-24*
- [x] **TOOL-014**: Implement `kiwix_list_books` tool ✅ *2026-01-24*
- [x] **TOOL-015**: Implement `calculator` tool (basic math) ✅ *2026-01-24*
  - Safe expression evaluation using AST
  - Supports arithmetic, math functions, constants
  - Unit tests included
- [x] **TOOL-016**: Write unit tests for built-in tools ✅ *2026-01-24*

---

## Phase 2: Agent Framework (Weeks 3-4)

### 🤖 Agent Base Classes

- [x] **AGENT-001**: Define `Conversation` model ✅ *2026-01-24*
  ```python
  @dataclass
  class Conversation:
      id: str
      agent_id: str
      messages: list[Message]
      created_at: datetime
      updated_at: datetime
  ```
- [x] **AGENT-002**: Define `Message` model ✅ *2026-01-24*
  ```python
  @dataclass
  class Message:
      role: Literal["user", "assistant", "tool"]
      content: str
      tool_name: str | None = None
      tool_result: str | None = None
      citations: list[Citation] = field(default_factory=list)
  ```
- [x] **AGENT-003**: Create `BaseAgent` abstract class ✅ *2026-01-24*
  ```python
  class BaseAgent(ABC):
      id: str
      name: str
      description: str
      tools: list[str]
      
      @abstractmethod
      async def process(self, question: str, conversation: Conversation) -> AsyncIterator[str]:
          ...
  ```
- [x] **AGENT-004**: Create `SimpleAgent` for YAML-defined agents ✅ *2026-01-24*
  - Agentic loop with tool calling
  - JSON response parsing
  - Automatic tool discovery
- [x] **AGENT-005**: Create agent manifest YAML schema ✅ *2026-01-24*
- [x] **AGENT-006**: Implement `AgentRegistry` for agent discovery ✅ *2026-01-24*
- [x] **AGENT-007**: Implement agent loading from YAML ✅ *2026-01-24*
- [x] **AGENT-008**: Implement agent loading from Python modules ✅ *2026-01-24*
  - Dynamic loading of Python agent classes using importlib
  - Naming convention support (e.g., MedicalAgent for medical)
  - AgentRegistry.create_agent_instance() factory method
  - Falls back to SimpleAgent for YAML-only agents
  - Comprehensive test suite added

### 🤖 Built-in Agents

- [x] **AGENT-010**: Implement Medical Agent (YAML with safety prompt) ✅ *2026-01-24*
  - Safety-first system prompt
  - Low temperature for consistency
  - Emergency symptom guidance
  - Python implementation added with two-phase gather/answer pattern
- [x] **AGENT-011**: Implement General Agent (YAML, simple) ✅ *2026-01-24*
  - System prompt for general knowledge
  - All Kiwix tools enabled
- [x] **AGENT-012**: Implement Survival Agent (YAML, simple) ✅ *2026-01-24*
  - System prompt for survival guidance
  - Step-by-step procedural formatting
  - Rule of 3s priority framework
  - Environmental considerations and safety warnings
- [x] **AGENT-013**: Write agent test suite ✅ *2026-01-24*
  - Tests for Message, Conversation, AgentConfig
  - Tests for AgentRegistry discovery
  - Tests for OllamaClient parsing
  - Integration tests for SimpleAgent

### 🤖 LLM Integration

- [x] **AGENT-020**: Create Ollama client wrapper ✅ *2026-01-24*
  ```python
  class OllamaClient:
      async def chat(self, messages, format="json") -> LLMResponse: ...
      async def chat_stream(self, messages) -> AsyncIterator[str]: ...
      async def health_check(self) -> bool: ...
  ```
- [x] **AGENT-021**: Implement JSON output parsing with fallbacks ✅ *2026-01-24*
- [x] **AGENT-022**: Implement streaming response handling ✅ *2026-01-24*
- [x] **AGENT-023**: Add retry logic for LLM calls ✅ *2026-01-24*
- [x] **AGENT-024**: Implement tool call extraction from LLM output ✅ *2026-01-24*

---

## Phase 3: Runtime Service (Weeks 5-6)

### 🌐 Agent Runtime API

- [x] **API-001**: Create FastAPI application ✅ *2026-01-24*
- [x] **API-002**: Implement `/api/health` endpoint ✅ *2026-01-24*
- [x] **API-003**: Implement `/api/agents` endpoint ✅ *2026-01-24*
  - List available agents
  - Return agent metadata
- [x] **API-004**: Implement `/api/chat` endpoint ✅ *2026-01-24*
  - Accept: agent_id, conversation_id?, message
  - Return: SSE stream of response chunks
  - Support tool call visibility in stream
- [x] **API-005**: Implement conversation management (in-memory) ✅ *2026-01-24*
  - `GET /api/conversations` — list all
  - `GET /api/conversations/{id}` — get history
  - `DELETE /api/conversations/{id}` — delete
- [x] **API-006**: Implement conversation persistence (SQLite) ✅ *2026-01-24*
  - `ConversationStore` class with async SQLite operations
  - Full CRUD for conversations and messages
  - Citation storage with foreign key relationships
  - Search functionality for conversations
  - Comprehensive test suite (12 tests)
  ```sql
  CREATE TABLE conversations (id, agent_id, title, created_at, updated_at);
  CREATE TABLE messages (id, conversation_id, role, content, tool_name, tool_result, timestamp);
  CREATE TABLE citations (id, message_id, book, path, title, section);
  ```
- [x] **API-007**: Add CORS configuration for web UI ✅ *2026-01-24*
- [x] **API-008**: Write runtime API tests ✅ *2026-01-24*

### 🌐 Kiwix Client

- [x] **KIWIX-001**: Create async Kiwix API client ✅ *2026-01-24*
  ```python
  class KiwixClient:
      async def search(query, book?, limit) -> list[SearchResult]: ...
      async def get_article(book, path) -> str: ...
      async def get_outline(book, path) -> ArticleOutline: ...
      async def search_in_article(book, path, term) -> list[Match]: ...
      async def list_books() -> list[Book]: ...
      async def health_check() -> bool: ...
  ```
- [x] **KIWIX-002**: Implement article parsing (HTML → sections) ✅ *2026-01-24*
- [x] **KIWIX-003**: Implement section extraction ✅ *2026-01-24*
- [x] **KIWIX-004**: Add connection pooling and retries ✅ *2026-01-24*
  - httpx.Limits for connection pool management
  - Automatic retries with exponential backoff
  - Configurable max_retries, retry_delay, retry_backoff
  - Retry on transient errors (ConnectError, Timeout, NetworkError)
- [x] **KIWIX-005**: Write Kiwix client tests ✅ *2026-01-24*

---

## Phase 4: Builder CLI (Weeks 7-8)

### 📥 CLI Framework

- [x] **CLI-001**: Create Typer CLI application ✅ *2026-01-24*
  - Main CLI with version, help commands
  - Subcommands: init, catalog, download, build, serve
- [x] **CLI-002**: Implement `doomsday init` command ✅ *2026-01-24*
  - Interactive TUI for configuration using Rich prompts
  - RAM/storage input with validation and minimum enforcement
  - Model selection based on RAM tier with recommendations
  - ZIM file selection with size budgeting
  - Configuration summary and TOML save
  - 19 unit tests for init module
- [x] **CLI-003**: Implement `doomsday catalog` command ✅ *2026-01-24*
  - Show available ZIM files with filtering
  - Show available models with RAM filtering
  - Display sizes and recommendations
  - Subcommands: zim, models, info
  - Rich tables with color-coded RAM tiers
- [x] **CLI-004**: Implement configuration schema (Pydantic) ✅ *2026-01-24*
  - DoomsdayConfig, HardwareConfig, ModelConfig, ZimConfig
- [x] **CLI-005**: Implement TOML config loader/writer ✅ *2026-01-24*
  - load_config(), save_config(), create_default_config()

### 📥 Download Manager

- [x] **DL-001**: Create async httpx download client ✅ *2026-01-24*
  - `DownloadClient` class with async context manager
  - Configurable chunk size, timeout, retries
  - Connection pooling via httpx.Limits
- [x] **DL-002**: Implement HTTP Range request support (resume) ✅ *2026-01-24*
  - Automatic resume from partial downloads
  - Server capability detection via Accept-Ranges header
  - Handles 206 Partial Content responses
- [x] **DL-003**: Implement download state persistence ✅ *2026-01-24*
  - `DownloadState` dataclass with JSON serialization
  - State files saved alongside partial downloads
  - Tracks URL, progress, timestamps, errors
- [x] **DL-004**: Implement BLAKE3 checksum verification ✅ *2026-01-24*
  - `compute_checksum()` method for BLAKE3 hashing with progress callback
  - `verify_checksum()` method for validating files against expected hashes
  - Integration with download flow - automatic verification after download
  - Support for "blake3:..." prefixed checksums and raw hex hashes
  - Case-insensitive comparison
  - 8 new unit tests for checksum functionality
- [x] **DL-005**: Create Rich progress bar integration ✅ *2026-01-24*
  - `DownloadProgress` class for real-time progress
  - Shows filename, progress bar, size, speed, ETA
  - `DownloadSummary` for multi-file status display
- [x] **DL-006**: Implement parallel downloads with semaphore ✅ *2026-01-24*
  - `DownloadTask` dataclass for download specifications
  - `ParallelDownloadResults` for aggregated results
  - `download_parallel()` method with configurable concurrency
  - Semaphore-controlled concurrent downloads (default: 3)
  - Skip already-completed downloads
  - Per-file progress callback support
  - 11 new unit tests for parallel download functionality
- [x] **DL-007**: Implement `doomsday download` command ✅ *2026-01-24*
  - Download ZIM files from config
  - Resume interrupted downloads
  - Progress display with Rich
  - Options: --force, --zim-only, --model-only
- [x] **DL-008**: Write download module tests ✅ *2026-01-24*
  - 41 unit tests for DownloadClient, DownloadState, DownloadResult
  - Tests for DownloadTask, ParallelDownloadResults
  - Tests for progress display components
  - Tests for BLAKE3 checksum verification
  - Tests for parallel downloads with semaphore control

### 📥 Catalog Management

- [x] **CAT-001**: Create `data/catalog.toml` schema ✅ *2026-01-24*
  - ZimEntry model (id, name, description, url, size_gb, checksum, recommended_for, language)
  - ModelEntry model (id, name, description, size_gb, min_ram_gb, recommended_for, supports_tools)
  - Catalog model with helper methods (get_zim, get_model, get_models_for_ram, get_recommended_zims)
  ```toml
  [[zim]]
  id = "wikipedia_en_medicine_maxi"
  name = "Wikipedia Medicine"
  url = "https://download.kiwix.org/zim/..."
  size_gb = 2.1
  checksum = "blake3:..."
  recommended_for = ["medical"]
  
  [[model]]
  id = "qwen2.5:7b"
  name = "Qwen 2.5 7B"
  min_ram_gb = 16
  size_gb = 4.3
  ```
- [x] **CAT-002**: Populate catalog with initial entries ✅ *2026-01-24*
  - Wikipedia Medicine (Maxi & Mini)
  - Wikipedia All (Full & No Pictures)
  - WikiHow
  - Wiktionary
  - StackExchange Outdoors
  - StackExchange DIY
- [x] **CAT-003**: Add model entries ✅ *2026-01-24*
  - qwen3:1.7b, qwen2.5:1.5b, qwen2.5:3b, qwen2.5:7b
  - mistral:7b
  - llama3.2:3b
  - phi3:mini
- [x] **CAT-004**: Write catalog tests ✅ *2026-01-24*
  - Tests for ZimEntry, ModelEntry, Catalog models
  - Tests for catalog loading and filtering
  - 15 tests total

---

## Phase 4.5: Multi-Model Support (Week 8.5)

> **Goal:** Support multiple LLM models per image with runtime selection.

### 🔧 Configuration Schema Updates

- [x] **MULTI-001**: Update `DoomsdayConfig` to support multiple models ✅ *2026-01-25*
  - Change from `model: ModelConfig` to `models: list[ModelConfig]`
  - Add backwards-compatible loading for old `[model]` format
  - Add `active_model_id` field for default selection
  ```python
  class DoomsdayConfig(BaseModel):
      models: list[ModelConfig] = Field(default_factory=list)
      active_model_id: str | None = None
  ```
- [x] **MULTI-002**: Update config loader for backwards compatibility ✅ *2026-01-25*

### 🖥️ CLI Updates for Multi-Model

- [x] **MULTI-010**: Update `doomsday init` for multi-model selection ✅ *2026-01-25*
  - Show model compatibility table (will run / won't run)
  - Allow selecting multiple models
  - Show total storage required
  - No longer force single model recommendation
- [x] **MULTI-011**: Update `doomsday download` for multiple models ✅ *2026-01-25*
  - Download all selected models via Ollama
  - Show progress for each model
- [x] **MULTI-012**: Add `doomsday catalog models` improvements ✅ *2026-01-25*
  - Show compatibility status per model given target RAM
  - Color-code: green (will run), yellow (tight), red (won't run)

### 🌐 Runtime API Updates

- [x] **MULTI-020**: Add `/api/models` endpoint ✅ *2026-01-25*
  - List all available models
  - Show current active model
  - Include RAM requirements and compatibility
- [x] **MULTI-021**: Add `/api/models/{id}` endpoint ✅ *2026-01-25*
- [x] **MULTI-022**: Add `/api/models/{id}/select` endpoint ✅ *2026-01-25*
  - Switch active model at runtime
  - Validate model exists
- [x] **MULTI-023**: Update `/api/chat` to support `model_id` parameter ✅ *2026-01-25*
  - Optional model override per request
  - Default to active model
- [x] **MULTI-024**: Update `/api/health` to include model info ✅ *2026-01-25*
- [x] **MULTI-025**: Update RuntimeState to manage multiple models ✅ *2026-01-25*
  - Track available models
  - Track currently active model
  - Support model switching

### 🖥️ TUI Updates

- [x] **MULTI-030**: Add model selector to TUI ✅ *2026-01-25*
  - Show current model in header
  - `m` key binding to open model selector modal
- [x] **MULTI-031**: Add `:model` command ✅ *2026-01-25*
  - `:model qwen3:4b` - switch to model
  - `:models` - list available models
- [x] **MULTI-032**: Update status bar with model info ✅ *2026-01-25*
- [x] **MULTI-033**: Add ModelSelectorModal widget ✅ *2026-01-25*
- [x] **MULTI-034**: Update TUI client for model endpoints ✅ *2026-01-25*

---

## Phase 5: TUI Client (Rust)

> **Note:** The Python TUI (Textual) has been removed. The TUI is now implemented in Rust.
> See [tui/TASKS.md](tui/TASKS.md) for detailed task tracking.

### 🦀 Rust TUI Status

The Rust TUI is a standalone project in `tui/` with its own SPECS.md and TASKS.md.

**Completed Features:**
- [x] API client with all endpoints (health, agents, models, conversations, chat)
- [x] SSE parsing for streaming chat responses
- [x] 11 integration tests (all passing)
- [x] Application state management (Mode, Focus, etc.)
- [x] Main event loop with crossterm
- [x] UI layout with ratatui (header, sidebar, chat, input, status bar)
- [x] Keyboard navigation (j/k, g/G, Tab, Enter, Esc)
- [x] Chat flow (send message, streaming response display)
- [x] Conversation sidebar with selection
- [x] Agent selector modal
- [x] Model selector modal
- [x] Help modal
- [x] Tool call display in chat
- [x] Auto-scroll on new messages

**Remaining Tasks:**
- [ ] Markdown rendering for responses
- [ ] Agent switching during chat
- [ ] README and documentation

**Building and Running:**
```bash
cd tui
cargo build --release
./target/release/doomsday-tui --api-url http://localhost:8000

# Or run integration tests (requires doomsday serve running):
cargo test --test api_integration -- --test-threads=1
```

### 🗑️ Python TUI (Removed)

The Python TUI (`doomsday tui` command using Textual) has been removed from the codebase
due to stability issues. The `doomsday tui` command now displays instructions to use the
Rust TUI instead.

---

## Phase 6: Image Builder (Weeks 11-13)

### 💿 Build Pipeline

- [x] **IMG-001**: Implement `doomsday build` command ✅ *2026-01-25*
  - `ImageBuilder` class with async build pipeline
  - `BuildOptions` Pydantic model for configuration
  - `BuildProgress` tracking with callback support
  - `BuildResult` dataclass with success/error/checksum
  - CLI integration with Rich progress display
- [x] **IMG-002**: Create mkosi configuration for Fedora IoT ✅ *2026-01-25*
  - `MkosiConfig` Pydantic model
  - mkosi.conf generation with base packages
  - Skeleton directory structure generator
  - GRUB theme generation
  - Post-installation script generator
- [x] **IMG-003**: Configure SquashFS for live root ✅ *2026-01-26*
  - `LiveBootConfig` and `LiveBootMode` classes
  - Dracut configuration for live boot initramfs
  - OverlayFS support for read-write operations
  - Fstab configuration for live system
  - `mksquashfs` command generation
  - 18 unit tests for SquashFS module
- [x] **IMG-004**: Set up /data partition structure ✅ *2026-01-25*
  - `/data/zim/` for ZIM files
  - `/data/models/` for Ollama models
  - `/data/conversations/` for chat history
  - `/data/agents/` for custom agents
- [x] **IMG-005**: Bundle python-build-standalone ✅ *2026-01-26*
  - `python_bundle.py` module for standalone Python builds
  - `PythonBundleConfig` dataclass for configuration
  - Support for Python 3.12 and 3.13
  - Support for x86_64 and aarch64 architectures
  - Support for glibc and musl platforms
  - Download URL generation from astral-sh/python-build-standalone
  - Environment setup script for PATH and PYTHONHOME
  - Venv setup script with runtime dependencies
  - Python installation and download scripts
  - 32 unit tests for Python bundling module
- [x] **IMG-006**: Create venv with runtime dependencies ✅ *2026-01-25*
  - `_step_install_runtime()` creates requirements.txt
  - Post-install script sets up venv
- [x] **IMG-007**: Install agent runtime and tools ✅ *2026-01-25*
  - `_step_install_runtime()` installs doomsday package
  - `_step_install_tui()` copies TUI binary
- [x] **IMG-008**: Copy ZIM files to /data/zim ✅ *2026-01-25*
  - Build step to copy downloaded ZIM files
- [x] **IMG-009**: Configure Ollama with selected model ✅ *2026-01-25*
  - First-boot model setup script
  - Ollama environment configuration
- [x] **IMG-010**: Write systemd service files ✅ *2026-01-25*
  - `ollama.service` - LLM inference server with security hardening
  - `kiwix.service` - ZIM knowledge server
  - `agent-runtime.service` - FastAPI agent API
  - `doomsday-tui.service` - Terminal UI (TUI mode)
  - `doomsday-gui.service` - Web UI (GUI mode)
  - `doomsday-first-boot.service` - First boot initialization
  - `doomsday-zram.service` - Memory compression
  - Helper scripts: wait-for-services, first-boot, zram-setup
- [x] **IMG-011**: Configure GRUB bootloader ✅ *2026-01-25*
  - GRUB theme with Doomsday branding
  - Configuration generator
- [x] **IMG-012**: Create first-boot init TUI ✅ *2026-01-25*
  - `first_boot.py` module with TUI script generator
  - Shows branded banner with progress indicators
  - Waits for Ollama, Kiwix, Agent Runtime services
  - Health check display with model info
  - Boot mode selector (TUI/GUI via GRUB)
  - Getty override for autologin
- [x] **IMG-013**: Generate hybrid ISO ✅ *2026-01-26*
  - `mkosi_runner.py` module for mkosi execution
  - `MkosiRunner` class with async build support
  - `HybridIsoCreator` for xorriso-based ISO generation
  - Progress callback support for real-time updates
  - Auto-detection of required tools (mkosi, xorriso, mksquashfs)
  - Fallback to generated build scripts if tools unavailable
  - Updated `ImageBuilder._step_run_mkosi()` to use new integration
  - 31 unit tests for mkosi runner module
- [x] **IMG-014**: Generate checksum file ✅ *2026-01-25*
  - BLAKE3 checksum computation
  - SHA256 fallback if BLAKE3 unavailable
- [x] **IMG-015**: Add QEMU testing utilities ✅ *2026-01-26*
  - `QemuConfig` dataclass for VM configuration
  - `generate_qemu_command()` for command line generation
  - `generate_qemu_test_script()` for test script generation
  - Persistence disk setup script
  - Port forwarding for Agent API, Kiwix, Ollama
  - 26 unit tests for QEMU module
- [ ] **IMG-016**: Test boot in QEMU (manual verification)

### 🧪 Image Builder Tests ✅ *2026-01-26*

- [x] **IMG-TEST-001**: Unit tests for `BuildStep`, `BuildProgress`, `BuildResult`
- [x] **IMG-TEST-002**: Unit tests for `BuildOptions` model
- [x] **IMG-TEST-003**: Unit tests for `ImageBuilder` class
- [x] **IMG-TEST-004**: Unit tests for all systemd service generators
- [x] **IMG-TEST-005**: Unit tests for helper script generators
- [x] **IMG-TEST-006**: Unit tests for first-boot TUI module ✅ *2026-01-25*
- [x] **IMG-TEST-007**: Unit tests for SquashFS module ✅ *2026-01-26*
- [x] **IMG-TEST-008**: Unit tests for QEMU module ✅ *2026-01-26*
- [x] **IMG-TEST-009**: Unit tests for Python bundling module ✅ *2026-01-26*
- [x] **IMG-TEST-010**: Unit tests for mkosi runner module ✅ *2026-01-26*
- **Total: 199 tests passing**

---

## Phase 7: Web UI (Weeks 14-15)

### 🌐 SvelteKit Frontend

- [x] **WEB-001**: Initialize SvelteKit project with static adapter ✅ *2026-01-25*
- [x] **WEB-002**: Configure Tailwind CSS (bundled) ✅ *2026-01-25*
- [x] **WEB-003**: Create chat layout component ✅ *2026-01-25*
- [x] **WEB-004**: Implement agent selector component ✅ *2026-01-25*
- [x] **WEB-005**: Implement conversation sidebar ✅ *2026-01-25*
- [x] **WEB-006**: Implement message list with markdown ✅ *2026-01-25*
- [x] **WEB-007**: Implement SSE client for streaming ✅ *2026-01-25*
- [x] **WEB-008**: Add tool call visibility (collapsible) ✅ *2026-01-25*
  - ToolCallDisplay component for message history
  - StreamingToolCalls component for live tool usage
  - Shows tool name, arguments, result, and success/failure status
- [x] **WEB-009**: Implement citation display with Kiwix links ✅ *2026-01-25*
  - CitationDisplay component with numbered references
  - Links to Kiwix server for viewing articles
  - Shows book name and section information
- [x] **WEB-010**: Add dark theme ✅ *2026-01-25*

### 🌐 Web UI Production Serving ✅ *2026-01-26*

- [x] **WEB-020**: Configure adapter-static for production builds ✅ *2026-01-26*
  - Changed from `adapter-auto` to `adapter-static`
  - Added `+layout.ts` with `prerender=true` and `ssr=false`
  - Static output in `webui/build/` directory
- [x] **WEB-021**: Add static file serving to FastAPI runtime ✅ *2026-01-26*
  - `_get_webui_path()` function for detecting webui location
  - Mounts `/_app` for static assets
  - Root endpoint serves index.html
  - SPA fallback route for client-side routing
- [x] **WEB-022**: Update GUI systemd service ✅ *2026-01-26*
  - Changed from `localhost:8080` (Kiwix) to `localhost:8000` (Agent Runtime)
  - Web UI now served by FastAPI, no separate server needed
- [x] **WEB-023**: Add webui installation to image builder ✅ *2026-01-26*
  - `_step_install_webui()` build step
  - Copies `webui/build/` to `/opt/doomsday/webui/`
  - Placeholder HTML if webui not built

### 🐛 Bug Fixes ✅ *2026-01-25*

- [x] **BUG-001**: Fix conversation history click not working
  - Root cause: Messages from API were missing `id` field
  - Added optional `id` field to `Message` dataclass in `base.py`
  - Updated `conversation_store.py` to include message ID when loading
  - Updated API to include `id` field for each message (with fallback to `msg-{idx}`)
  - Updated frontend `loadConversation` to generate fallback IDs
  - Citation type added to `types.ts`


### 🔄 Streaming Architecture (NEW) ✅ *2026-01-25*

- [x] **STREAM-001**: Create AgentEvent types ✅ *2026-01-25*
  - ThinkingEvent, ToolCallEvent, ToolResultEvent
  - MessageChunkEvent, DoneEvent, ErrorEvent
  - Located in `src/doomsday/agents/events.py`
  
- [x] **STREAM-002**: Refactor SimpleAgent.process_events() ✅ *2026-01-25*
  - Yields events during agentic loop
  - Tool call events streamed BEFORE execution
  - Tool result events streamed AFTER execution
  - Message content streamed when complete
  
- [x] **STREAM-003**: Update API _stream_chat_response() ✅ *2026-01-25*
  - Converts AgentEvent objects to SSE JSON events
  - Proper event type mapping
  - Error handling with ErrorEvent
  
- [x] **STREAM-004**: Update Web UI event handling ✅ *2026-01-25*
  - Updated ChatEvent type discriminated union
  - Updated api.chatStream() to parse new format
  - Updated stores.sendMessage() for new events
  - StreamingToolCalls shows result and success status

- [x] **STREAM-005**: Token-level streaming for agent responses ✅ *2026-01-26*
  - Added `StreamChunk` dataclass and `chat_stream_with_response()` to OllamaClient
  - Refactored SimpleAgent to two-phase processing:
    - Phase 1 (Gather): JSON mode for tool calling, events streamed
    - Phase 2 (Answer): Natural language mode with token-by-token streaming
  - Message events now stream individual tokens as they're generated
  - Updated Rust TUI SSE parser to read event type from JSON `type` field
  - Real-time response display in both TUI and Web UI

---

## Phase 8: Testing & Polish (Weeks 16-18)

### ✅ Testing

- [ ] **TEST-001**: Unit tests for tool framework
- [ ] **TEST-002**: Unit tests for agent framework
- [ ] **TEST-003**: Integration tests for Kiwix client
- [ ] **TEST-004**: Integration tests for agent runtime API
- [ ] **TEST-005**: E2E tests for medical agent queries
- [ ] **TEST-006**: E2E tests for TUI client
- [ ] **TEST-007**: Boot tests in QEMU

### 🎨 Polish

- [ ] **POLISH-001**: Create Doomsday logo
- [ ] **POLISH-002**: Design GRUB theme
- [ ] **POLISH-003**: Design boot splash (Plymouth)
- [ ] **POLISH-004**: Finalize TUI color scheme
- [ ] **POLISH-005**: Optimize first-boot experience

### 📚 Documentation

- [ ] **DOC-001**: Write README.md
- [ ] **DOC-002**: Create user guide (building an image)
- [ ] **DOC-003**: Document hardware requirements
- [ ] **DOC-004**: Create agent development guide
- [ ] **DOC-005**: Create tool development guide
- [ ] **DOC-006**: Write troubleshooting guide

---

## Milestones

| Milestone | Target | Deliverable |
|-----------|--------|-------------|
| **M0: Prototype** | ✅ Done | Validated agent approach |
| **M1: Tool Framework** | ✅ Done | Working tool system |
| **M2: Agent Framework** | ✅ Done | Working agent system |
| **M3: Runtime API** | ✅ Done | FastAPI service with chat and persistence |
| **M4: CLI + Download** | ✅ Done | Can download ZIMs and models |
| **M5: TUI Client (Rust)** | ✅ Done | Rust TUI with streaming chat |
| **M6: Bootable Image** | 🚧 In Progress | Image builder framework done, mkosi integration pending |
| **M7: Web UI** | ✅ Done | Working web interface with streaming and citations |
| **M8: Release** | Week 18 | Tested, documented v1.0 |

### M4 Progress
- [x] CLI framework with Typer
- [x] Catalog command with rich tables
- [x] Catalog schema (Pydantic models)
- [x] Default catalog.toml with ZIMs and models
- [x] Download manager with resume support
- [x] Download CLI command implemented
- [x] BLAKE3 checksum verification
- [x] Init command with interactive TUI ✅ *2026-01-24*
- [x] Parallel downloads ✅ *2026-01-24*

### M5 Progress (Rust TUI) ✅ Complete *2026-01-25*
- [x] Rust project setup (Cargo.toml, module structure)
- [x] API client implementation (all endpoints)
- [x] SSE parsing for chat streaming
- [x] Integration tests (11 tests, all passing)
- [x] SPECS.md and TASKS.md documentation
- [x] TUI layout with ratatui
- [x] Event handling with crossterm
- [x] Chat flow implementation
- [x] Modal system (agent, model, help)
- [x] Auto-scroll on new messages
- [x] Tool call display

**Note:** The Python TUI (Textual) has been removed from the codebase.

See [tui/TASKS.md](tui/TASKS.md) for detailed Rust TUI progress.

### M6 Progress (Image Builder) 🚧 *2026-01-26*
- [x] ImageBuilder class with async build pipeline
- [x] BuildOptions, BuildProgress, BuildResult dataclasses
- [x] CLI `doomsday build` command with Rich progress
- [x] mkosi configuration generation (MkosiConfig)
- [x] Skeleton directory structure generator
- [x] GRUB theme and configuration
- [x] Post-installation script generator
- [x] All systemd service files (7 services)
- [x] Helper scripts (wait-for-services, first-boot, zram)
- [x] First-boot TUI with service progress display ✅ *2026-01-25*
- [x] Boot mode selector (TUI/GUI) ✅ *2026-01-25*
- [x] Runtime installation step ✅ *2026-01-25*
- [x] TUI binary installation step ✅ *2026-01-25*
- [x] SquashFS/live boot configuration ✅ *2026-01-26*
  - LiveBootConfig and LiveBootMode classes
  - Dracut configuration for initramfs
  - OverlayFS support for read-write on live system
  - Fstab configuration for live boot
- [x] QEMU testing utilities ✅ *2026-01-26*
  - QemuConfig for VM configuration
  - Test script generation with port forwarding
  - Persistence disk setup scripts
- [x] Python bundling (python-build-standalone) ✅ *2026-01-26*
  - PythonBundleConfig for version/architecture selection
  - Download URL generation from astral-sh releases
  - Environment, install, and venv setup scripts
  - Support for x86_64/aarch64 and glibc/musl
- [x] mkosi runner / ISO generation ✅ *2026-01-26*
  - MkosiRunner class with async mkosi execution
  - HybridIsoCreator for xorriso-based ISO generation
  - Progress callback and tool detection
  - Fallback build scripts if tools unavailable
- [x] Unit tests (199 tests passing) ✅ *2026-01-26*
- [x] Boot failure fix for missing data partition ✅ *2026-01-26*
  - Fixed fstab to use `nofail` with `x-systemd.device-timeout=0` and fsck pass 0
  - Added tmpfs fallback in first-boot script when DOOMSDAY_DATA partition is missing
  - System now boots gracefully without separate data partition (data on tmpfs, non-persistent)
  - Added tests for fstab nofail configuration and tmpfs fallback behavior
- [ ] QEMU boot testing (manual verification)

### M7 Progress (Web UI) ✅ *2026-01-25*
- [x] SvelteKit project initialized with TypeScript
- [x] Tailwind CSS v4 with typography plugin
- [x] API client service (all endpoints)
- [x] Svelte stores for state management
- [x] ChatMessage component with styling
- [x] ChatInput component with auto-resize
- [x] ChatPanel component with streaming
- [x] Sidebar component (agents, models, conversations)
- [x] Dark theme support
- [x] SSE client for streaming responses
- [x] Tool call visibility (collapsible) ✅ *2026-01-25*
  - ToolCallDisplay component for message history
  - StreamingToolCalls component for live tool usage
- [x] Citation display with Kiwix links ✅ *2026-01-25*
  - CitationDisplay component with numbered references
  - Links to Kiwix server for viewing articles
- [x] Bug fix: Conversation history click not working ✅ *2026-01-25*
  - Messages now include IDs in API response

---

## Risk Register

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **LLM output parsing fails** | Medium | High | JSON mode + regex fallback (prototype validated) |
| **Tool calls are slow** | Low | Medium | Async execution, caching |
| **Agent reasoning quality** | Medium | High | Two-phase pattern, prompt engineering |
| **Kiwix API limitations** | Low | Medium | Local caching, retry logic |
| **Model RAM usage** | Medium | High | Recommend models by RAM tier |
| **Boot time too slow** | Medium | Medium | First-boot TUI with progress |
| **ZIM file size** | Low | Medium | Warn user, modular selection |

---

## Dependencies

| Component | Depends On | Technology |
|-----------|------------|------------|
| CLI | - | `typer`, `rich` |
| Config | CLI | `pydantic`, `tomli` |
| Download | Config | `httpx`, `blake3` |
| Tool Framework | - | - |
| Kiwix Client | Tool Framework | `httpx` |
| Agent Framework | Tool Framework | `ollama` |
| Runtime API | Agent + Tools | `fastapi`, `uvicorn` |
| Conversation DB | Runtime API | `aiosqlite` |
| TUI | Runtime API | Rust (`ratatui`, `crossterm`) |
| Web UI | Runtime API | SvelteKit |
| Image Builder | All above | `mkosi` |

---

## Notes

### Design Decisions

1. **Agents over RAG:** Tool-based retrieval is more flexible and eliminates build-time embedding. RAG becomes a future tool option.

2. **Two-Phase Pattern:** Medical agent uses gather → answer for better reasoning quality. Simple agents use single-phase.

3. **YAML + Python Agents:** Simple agents in YAML for easy customization, complex agents in Python for custom logic.

4. **Tool Manifests:** JSON schema for tool parameters enables validation and documentation.

5. **Conversation Persistence:** SQLite for lightweight, portable storage. Conversations bound to agents.

6. **Ollama:** Proven reliable in prototype. Simple API, handles model management.

### Prototype Reference

The `prototype/` directory contains working implementations to reference:

- `ai_tools_mode.py` — Two-phase agent pattern
- `tool_calling_test.py` — Tool execution and parsing
- `zim_extractor.py` — ZIM handling (for future RAG tool)
- `chunker.py` — Text chunking (for future RAG tool)
- `ingest.py` — Embedding pipeline (for future RAG tool)

### Future: RAG as Tool (v1.1)

The RAG pipeline from v2.0 becomes a tool in v1.1:

```json
{
  "name": "rag_search",
  "description": "Semantic search using pre-computed embeddings",
  "parameters": {
    "query": { "type": "string" },
    "limit": { "type": "integer", "default": 5 }
  }
}
```

This requires optional embedding generation during build, but agents can choose whether to use RAG or Kiwix tools based on the query.

---

*Last Updated: January 26, 2026*
