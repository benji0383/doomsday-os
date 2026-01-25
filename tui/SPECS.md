# Doomsday TUI — Technical Specification (Rust)

> **Version:** 0.1.0  
> **Created:** January 25, 2026  
> **Status:** Initial Development  

---

## 1. Overview

**Doomsday TUI** is a Rust-based terminal user interface for interacting with the Doomsday Agent Runtime API. It provides a fast, reliable, and visually appealing chat interface that works in any terminal.

### Why Rust?

| Reason | Description |
|--------|-------------|
| **Performance** | Native binary, instant startup, low memory footprint |
| **Reliability** | Strong type system, no runtime panics from null/undefined |
| **Single Binary** | Easy distribution, no Python environment needed at runtime |
| **TUI Ecosystem** | Excellent libraries: ratatui, crossterm |
| **Cross-Platform** | Compiles for Linux, macOS, Windows |

### Goals

1. **Replace Python TUI** — Provide a more stable, performant alternative
2. **Full API Coverage** — Support all Doomsday runtime API endpoints
3. **Great UX** — Vim keybindings, smooth scrolling, markdown rendering
4. **Standalone** — Single binary that connects to the runtime API

---

## 2. Architecture

### 2.1 High-Level Design

```
┌─────────────────────────────────────────────────────────────────┐
│                      DOOMSDAY TUI (Rust)                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐         │
│  │   Events    │───►│    App      │───►│     UI      │         │
│  │   Handler   │    │   State     │    │   Render    │         │
│  └─────────────┘    └─────────────┘    └─────────────┘         │
│        ▲                  │                   │                 │
│        │                  ▼                   │                 │
│  ┌─────────────┐    ┌─────────────┐          │                 │
│  │  Crossterm  │    │  API Client │          │                 │
│  │   Input     │    │   (HTTP)    │          │                 │
│  └─────────────┘    └─────────────┘          │                 │
│                          │                   │                 │
│                          ▼                   ▼                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    Terminal (ratatui)                    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                 Doomsday Agent Runtime API                      │
│                      (Python FastAPI)                           │
│                    http://localhost:8000                        │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Module Structure

```
tui/
├── Cargo.toml              # Rust project configuration
├── README.md               # Usage instructions
├── SPECS.md                # This file
├── TASKS.md                # Task tracking
├── src/
│   ├── lib.rs              # Library exports
│   ├── main.rs             # Binary entry point
│   ├── api.rs              # HTTP API client
│   ├── app.rs              # Application state and main loop
│   ├── events.rs           # Keyboard/terminal event handling
│   ├── ui.rs               # UI layout and rendering
│   └── widgets.rs          # Custom widgets
└── tests/
    └── api_integration.rs  # API integration tests
```

### 2.3 Key Dependencies

| Crate | Purpose |
|-------|---------|
| `ratatui` | Terminal UI framework |
| `crossterm` | Cross-platform terminal handling |
| `tokio` | Async runtime |
| `reqwest` | HTTP client |
| `serde` / `serde_json` | JSON serialization |
| `anyhow` / `thiserror` | Error handling |
| `clap` | CLI argument parsing |
| `termimad` | Markdown rendering in terminal |

---

## 3. API Client

### 3.1 Doomsday Runtime API Endpoints

The TUI communicates with the Doomsday Agent Runtime via REST API:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check with service statuses |
| `/api/agents` | GET | List all available agents |
| `/api/agents/{id}` | GET | Get specific agent info |
| `/api/models` | GET | List all available LLM models |
| `/api/models/{id}` | GET | Get specific model info |
| `/api/models/{id}/select` | POST | Select active model |
| `/api/conversations` | GET | List all conversations |
| `/api/conversations/{id}` | GET | Get conversation with messages |
| `/api/conversations/{id}` | DELETE | Delete conversation |
| `/api/chat` | POST | Send message (SSE streaming response) |

### 3.2 API Types (Rust)

```rust
// Health check response
pub struct HealthResponse {
    pub status: String,           // "healthy" or "degraded"
    pub services: Services,       // Individual service statuses
    pub timestamp: String,        // ISO timestamp
    pub active_model: Option<String>,
}

// Agent information
pub struct AgentInfo {
    pub id: String,
    pub name: String,
    pub description: String,
    pub version: String,
    pub tools: Vec<String>,
}

// Model information
pub struct ModelInfo {
    pub id: String,
    pub name: String,
    pub active: bool,
    pub min_ram_gb: i32,
    pub size_gb: f64,
}

// Chat request
pub struct ChatRequest {
    pub agent_id: String,
    pub message: String,
    pub conversation_id: Option<String>,
    pub model_id: Option<String>,
}

// SSE events from chat stream
pub enum ChatEvent {
    Message { content: String },
    ToolCall { tool: String, params: String },
    ToolResult { tool: String, result: String },
    Done { conversation_id: String, message_count: usize },
    Error { error: String },
}
```

### 3.3 SSE Streaming

The chat endpoint returns Server-Sent Events for streaming responses:

```
event: message
data: {"type":"message","content":"Hello"}

event: tool_call
data: {"type":"tool_call","tool":"kiwix_search","params":{"query":"aspirin"}}

event: done
data: {"type":"done","conversation_id":"abc123","message_count":4}
```

---

## 4. User Interface

### 4.1 Layout

```
┌─────────────────────────────────────────────────────────────────┐
│ DOOMSDAY OS v1.0           [qwen3:1.7b]    [Medical] ⚕️         │
├─────────────────────────────────────────────────────────────────┤
│ Conversations    │ Chat                                         │
│ ───────────────  │ ────────────────────────────────────────     │
│ > Flu meds ⚕️    │ You: What is aspirin used for?               │
│   Water 🏕️      │                                              │
│   Snake 🏕️      │ Medical Assistant:                           │
│                  │ Aspirin (acetylsalicylic acid) is used for:  │
│                  │ - Pain relief                                │
│                  │ - Fever reduction                            │
│                  │ - Anti-inflammatory effects                  │
│                  │                                              │
│                  │ [Sources: Aspirin - Wikipedia]               │
│                  │                                              │
├──────────────────┴──────────────────────────────────────────────┤
│ > Type your message...                                       [⏎]│
├─────────────────────────────────────────────────────────────────┤
│ [Tab] Agent  [m] Model  [n] New  [/] Search  [?] Help  [q] Quit │
└─────────────────────────────────────────────────────────────────┘
```

### 4.2 Components

| Component | Description |
|-----------|-------------|
| **Header** | App name, active model, current agent |
| **Sidebar** | Conversation list with agent icons |
| **Chat Area** | Message history with markdown rendering |
| **Input** | Multi-line text input with send indicator |
| **Status Bar** | Keybinding hints and shortcuts |

### 4.3 Keybindings

| Key | Action |
|-----|--------|
| `Tab` | Cycle through focus areas |
| `a` | Open agent selector modal |
| `m` | Open model selector modal |
| `n` | New conversation |
| `c` | Focus conversations sidebar |
| `o` | Open Kiwix book browser |
| `j` / `k` | Scroll down/up |
| `g` / `G` | Go to top/bottom |
| `{` / `}` | Page up/down |
| `Ctrl+u` / `Ctrl+d` | Half page up/down |
| `i` | Enter input mode |
| `Enter` | Send message (input) / Load conversation (sidebar) |
| `Shift+Enter` | New line in input |
| `Esc` | Return to normal mode (does not quit) |
| `?` | Show help |
| `q` | Quit |

**Note**: On first startup, the agent selection modal is shown automatically. After selecting an agent, the TUI enters input mode directly.

### 4.4 Commands

Type `:` to enter command mode:

| Command | Action |
|---------|--------|
| `:model <id>` | Switch to specified model |
| `:models` | List available models |
| `:agents` | List available agents |
| `:refresh` / `:r` | Refresh data from API |
| `:help` | Show help modal |
| `:q` / `:quit` | Quit |

---

## 5. Application State

### 5.1 State Structure

```rust
pub struct App {
    // Connection
    api_client: DoomsdayClient,
    kiwix_url: String,
    
    // UI State
    mode: Mode,                    // Normal, Input, Command, Modal
    focus: Focus,                  // Sidebar, Chat, Input
    
    // Data
    agents: Vec<AgentInfo>,
    models: Vec<ModelInfo>,
    conversations: Vec<ConversationInfo>,
    current_conversation: Option<ConversationDetail>,
    
    // Selection
    selected_agent_idx: usize,
    selected_conversation_idx: usize,
    active_model_id: String,
    
    // Input
    input_buffer: String,
    command_buffer: String,
    
    // Chat state
    is_streaming: bool,
    pending_response: String,
    
    // Health
    health: HealthStatus,
}

pub enum Mode {
    Normal,
    Input,
    Command,
    AgentModal,
    ModelModal,
    HelpModal,
}

pub enum Focus {
    Sidebar,
    Chat,
    Input,
}
```

### 5.2 Event Loop

```rust
loop {
    // 1. Render UI
    terminal.draw(|f| ui::render(f, &app))?;
    
    // 2. Handle events
    if let Some(event) = events.next().await {
        match event {
            Event::Key(key) => app.handle_key(key),
            Event::Resize(w, h) => app.resize(w, h),
            Event::ChatChunk(chunk) => app.handle_chat_chunk(chunk),
        }
    }
    
    // 3. Check if should quit
    if app.should_quit {
        break;
    }
}
```

---

## 6. Error Handling

### 6.1 Error Types

```rust
#[derive(thiserror::Error, Debug)]
pub enum AppError {
    #[error("API connection failed: {0}")]
    ConnectionFailed(String),
    
    #[error("API error: {status} - {message}")]
    ApiError { status: u16, message: String },
    
    #[error("Stream error: {0}")]
    StreamError(String),
    
    #[error("Agent not found: {0}")]
    AgentNotFound(String),
    
    #[error("Model not found: {0}")]
    ModelNotFound(String),
    
    #[error("Terminal error: {0}")]
    TerminalError(String),
}
```

### 6.2 Recovery Strategies

| Error Type | Recovery |
|------------|----------|
| Connection failed | Show error in status bar, retry on next action |
| API error | Show error message, allow retry |
| Stream error | Cancel stream, show partial response |
| Terminal error | Attempt to restore terminal state, exit cleanly |

---

## 7. Testing

### 7.1 Test Categories

| Category | Description |
|----------|-------------|
| **Unit Tests** | API type serialization, SSE parsing |
| **Integration Tests** | API client against live server |
| **UI Tests** | Widget rendering (snapshot tests) |

### 7.2 Running Tests

```bash
# Unit tests
cargo test

# Integration tests (requires running server)
cargo test --test api_integration -- --test-threads=1

# With verbose output
cargo test -- --nocapture
```

### 7.3 Integration Test Prerequisites

1. Start the Doomsday runtime: `uv run doomsday serve`
2. Ensure Ollama is running with `qwen3:1.7b`
3. Ensure Kiwix server is running on `http://localhost:8080`

---

## 8. Build & Distribution

### 8.1 Building

```bash
# Debug build
cargo build

# Release build (optimized)
cargo build --release

# Cross-compile for specific target
cargo build --release --target x86_64-unknown-linux-musl
```

### 8.2 Binary Output

- Debug: `target/debug/doomsday-tui`
- Release: `target/release/doomsday-tui`

### 8.3 Installation

```bash
# Install to ~/.cargo/bin
cargo install --path .

# Or copy binary directly
cp target/release/doomsday-tui /usr/local/bin/
```

---

## 9. CLI Interface

```
doomsday-tui 0.1.0
Terminal User Interface for Doomsday OS

USAGE:
    doomsday-tui [OPTIONS]

OPTIONS:
    -a, --api-url <URL>     API server URL [default: http://localhost:8000]
    -k, --kiwix-url <URL>   Kiwix server URL [default: http://localhost:8080]
    -d, --debug             Enable debug logging
    -h, --help              Print help
    -V, --version           Print version
```

---

## 10. Future Enhancements

### 10.1 Planned Features

| Feature | Description | Priority |
|---------|-------------|----------|
| **Syntax Highlighting** | Code blocks in responses | P1 |
| **Mouse Support** | Click to select, scroll | P2 |
| **Search** | Search within conversations | P2 |
| **Export** | Export conversation to markdown | P3 |
| **Themes** | Configurable color schemes | P3 |
| **Vim Mode** | Full vim-style navigation | P3 |

### 10.2 Performance Goals

| Metric | Target |
|--------|--------|
| Startup time | < 100ms |
| Memory usage | < 20 MB |
| Input latency | < 16ms |
| Binary size | < 10 MB |

---

*Last Updated: January 25, 2026*
