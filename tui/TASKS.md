# Doomsday TUI (Rust) — Project Tasks

> **Version:** 0.1.0  
> **Created:** January 25, 2026  
> **Status:** Initial Development  

---

## Project Structure

```
tui/
├── Cargo.toml              # ✅ Project configuration
├── README.md               # 📝 TODO
├── SPECS.md                # ✅ Technical specification
├── TASKS.md                # ✅ This file
├── src/
│   ├── lib.rs              # ✅ Library exports
│   ├── main.rs             # ✅ Binary entry point (stub)
│   ├── api.rs              # ✅ HTTP API client (complete)
│   ├── app.rs              # 📝 TODO: Application state
│   ├── events.rs           # 📝 TODO: Event handling
│   ├── ui.rs               # 📝 TODO: UI rendering
│   └── widgets.rs          # 📝 TODO: Custom widgets
└── tests/
    └── api_integration.rs  # ✅ API integration tests (11 tests passing)
```

---

## Task Categories

| Category | Description | Priority |
|----------|-------------|----------|
| 🔌 **API Client** | HTTP client for runtime API | ✅ DONE |
| 🧪 **Integration Tests** | API endpoint verification | ✅ DONE |
| 🏗️ **App Structure** | State management, event loop | P0 |
| 🎨 **UI Layout** | Main layout with ratatui | P0 |
| 📝 **Input Handling** | Keyboard events, commands | P1 |
| 💬 **Chat Widget** | Message display, streaming | P1 |
| 📋 **Sidebar** | Conversation list | P1 |
| 🔧 **Modals** | Agent/Model selection | P2 |
| 📄 **Markdown** | Render markdown in responses | P2 |
| 📚 **Documentation** | README, usage guide | P3 |

---

## Phase 0: Foundation ✅ COMPLETED

### 🔌 API Client

- [x] **API-001**: Define API response types ✅ *2026-01-25*
  - HealthResponse, Services
  - AgentInfo, AgentListResponse
  - ModelInfo, ModelListResponse, ModelSelectResponse
  - ConversationInfo, ConversationListResponse, ConversationDetail
  - Message, ChatRequest, ChatEvent

- [x] **API-002**: Implement DoomsdayClient struct ✅ *2026-01-25*
  ```rust
  pub struct DoomsdayClient {
      base_url: String,
      client: Client,
  }
  ```

- [x] **API-003**: Implement health check endpoint ✅ *2026-01-25*
- [x] **API-004**: Implement agent endpoints ✅ *2026-01-25*
  - `list_agents()` → AgentListResponse
  - `get_agent(id)` → AgentInfo

- [x] **API-005**: Implement model endpoints ✅ *2026-01-25*
  - `list_models()` → ModelListResponse
  - `get_model(id)` → ModelInfo
  - `select_model(id)` → ModelSelectResponse

- [x] **API-006**: Implement conversation endpoints ✅ *2026-01-25*
  - `list_conversations()` → ConversationListResponse
  - `get_conversation(id)` → ConversationDetail
  - `delete_conversation(id)` → ()

- [x] **API-007**: Implement chat streaming ✅ *2026-01-25*
  - `chat_stream(request)` → Receiver<ChatEvent>
  - `chat(request)` → String (convenience method)

- [x] **API-008**: Implement SSE parsing ✅ *2026-01-25*
  - Parse event types: message, tool_call, tool_result, done, error
  - Handle partial chunks in buffer

### 🧪 Integration Tests

- [x] **TEST-001**: Test health endpoint ✅ *2026-01-25*
- [x] **TEST-002**: Test agent listing ✅ *2026-01-25*
- [x] **TEST-003**: Test agent retrieval ✅ *2026-01-25*
- [x] **TEST-004**: Test agent not found error ✅ *2026-01-25*
- [x] **TEST-005**: Test model listing ✅ *2026-01-25*
- [x] **TEST-006**: Test model retrieval ✅ *2026-01-25*
- [x] **TEST-007**: Test model selection ✅ *2026-01-25*
- [x] **TEST-008**: Test conversation listing ✅ *2026-01-25*
- [x] **TEST-009**: Test simple chat ✅ *2026-01-25*
- [x] **TEST-010**: Test streaming chat ✅ *2026-01-25*
- [x] **TEST-011**: Full workflow integration test ✅ *2026-01-25*

---

## Phase 1: Application Core (Week 1-2)

### 🏗️ App Structure

- [ ] **APP-001**: Define App state struct
  ```rust
  pub struct App {
      api_client: DoomsdayClient,
      mode: Mode,
      focus: Focus,
      agents: Vec<AgentInfo>,
      models: Vec<ModelInfo>,
      conversations: Vec<ConversationInfo>,
      // ... more state
  }
  ```

- [ ] **APP-002**: Define Mode enum (Normal, Input, Command, Modal)
- [ ] **APP-003**: Define Focus enum (Sidebar, Chat, Input)
- [ ] **APP-004**: Implement app initialization
  - Connect to API
  - Fetch initial data (health, agents, models, conversations)

- [ ] **APP-005**: Implement main event loop
  ```rust
  loop {
      terminal.draw(|f| ui::render(f, &app))?;
      if let Some(event) = events.next().await { app.handle(event); }
      if app.should_quit { break; }
  }
  ```

- [ ] **APP-006**: Implement graceful shutdown
  - Restore terminal state
  - Cancel pending requests

### 📝 Event Handling

- [ ] **EVT-001**: Create event types
  ```rust
  pub enum AppEvent {
      Key(KeyEvent),
      Resize(u16, u16),
      ChatChunk(ChatEvent),
      Tick,
  }
  ```

- [ ] **EVT-002**: Implement crossterm event reader (async)
- [ ] **EVT-003**: Implement key mapping
  - Normal mode: j/k/g/G/Tab/m/n/q/?
  - Input mode: Enter/Shift+Enter/Esc
  - Command mode: :command parsing

- [ ] **EVT-004**: Implement mode transitions
- [ ] **EVT-005**: Implement command parsing (`:model`, `:kiwix`, `:quit`)

---

## Phase 2: UI Layout (Week 2-3)

### 🎨 Main Layout

- [ ] **UI-001**: Implement main layout structure
  ```
  ┌─────────────────────────────────────┐
  │ Header                              │
  ├──────────┬──────────────────────────┤
  │ Sidebar  │ Chat Area                │
  │          │                          │
  │          ├──────────────────────────┤
  │          │ Input                    │
  ├──────────┴──────────────────────────┤
  │ Status Bar                          │
  └─────────────────────────────────────┘
  ```

- [ ] **UI-002**: Implement Header widget
  - App title
  - Current model indicator
  - Current agent indicator

- [ ] **UI-003**: Implement StatusBar widget
  - Keybinding hints
  - Connection status indicators

- [ ] **UI-004**: Implement theme/colors
  - Dark theme (green/cyan accents)
  - Focused/unfocused states

### 📋 Sidebar Widget

- [ ] **SIDE-001**: Implement ConversationList widget
- [ ] **SIDE-002**: Implement ConversationItem rendering
  - Title (truncated)
  - Agent icon
  - Selected state

- [ ] **SIDE-003**: Implement list navigation (j/k)
- [ ] **SIDE-004**: Implement conversation selection (Enter)
- [ ] **SIDE-005**: Implement new conversation (n)

### 💬 Chat Widget

- [ ] **CHAT-001**: Implement ChatArea widget
- [ ] **CHAT-002**: Implement MessageWidget
  - User messages (right-aligned or distinct color)
  - Assistant messages (markdown rendered)
  - Tool calls (collapsible or dimmed)

- [ ] **CHAT-003**: Implement scrolling (j/k/g/G)
- [ ] **CHAT-004**: Implement auto-scroll on new messages
- [ ] **CHAT-005**: Implement streaming response display
  - Show partial response as it arrives
  - Typing indicator

### 📝 Input Widget

- [ ] **INPUT-001**: Implement ChatInput widget
- [ ] **INPUT-002**: Implement text editing
  - Character input
  - Backspace, Delete
  - Cursor movement (arrow keys)

- [ ] **INPUT-003**: Implement multi-line support (Shift+Enter)
- [ ] **INPUT-004**: Implement send on Enter
- [ ] **INPUT-005**: Show send indicator / loading state

---

## Phase 3: Chat Functionality (Week 3-4)

### 💬 Chat Flow

- [ ] **CHAT-010**: Implement send message flow
  1. Get message from input
  2. Clear input
  3. Add user message to display
  4. Start streaming request
  5. Display chunks as they arrive
  6. Handle done/error events

- [ ] **CHAT-011**: Implement conversation switching
- [ ] **CHAT-012**: Implement conversation creation
- [ ] **CHAT-013**: Implement agent switching during chat
- [ ] **CHAT-014**: Handle tool call display

### 📄 Markdown Rendering

- [ ] **MD-001**: Integrate termimad for markdown
- [ ] **MD-002**: Render headers, bold, italic
- [ ] **MD-003**: Render code blocks (no highlighting initially)
- [ ] **MD-004**: Render lists and blockquotes
- [ ] **MD-005**: Render links (display only, not clickable)

---

## Phase 4: Modals (Week 4-5)

### 🔧 Modal System

- [ ] **MODAL-001**: Implement modal rendering (centered overlay)
- [ ] **MODAL-002**: Implement modal keybindings (Esc to close, j/k to navigate)

### 🤖 Agent Selector Modal

- [ ] **AGENT-001**: Implement AgentSelectorModal
- [ ] **AGENT-002**: Show agent list with descriptions
- [ ] **AGENT-003**: Implement selection and close

### 🧠 Model Selector Modal

- [ ] **MODEL-001**: Implement ModelSelectorModal
- [ ] **MODEL-002**: Show model list with active indicator
- [ ] **MODEL-003**: Implement selection and API call

### ❓ Help Modal

- [ ] **HELP-001**: Implement HelpModal
- [ ] **HELP-002**: Show all keybindings organized by section

---

## Phase 5: Polish (Week 5-6)

### 🎯 UX Improvements

- [ ] **UX-001**: Add loading spinners/indicators
- [ ] **UX-002**: Add error messages in status bar
- [ ] **UX-003**: Add success confirmations
- [ ] **UX-004**: Improve focus transitions
- [ ] **UX-005**: Add conversation title auto-generation

### 🧪 Testing

- [ ] **TEST-020**: Add unit tests for state management
- [ ] **TEST-021**: Add unit tests for event handling
- [ ] **TEST-022**: Add widget snapshot tests (if feasible)

### 📚 Documentation

- [ ] **DOC-001**: Write README.md with installation and usage
- [ ] **DOC-002**: Add inline code documentation
- [ ] **DOC-003**: Add CHANGELOG.md

---

## Milestones

| Milestone | Target | Deliverable |
|-----------|--------|-------------|
| **M0: API Client** | ✅ Done | Working API client with tests |
| **M1: Basic TUI** | Week 2 | Layout renders, no interaction |
| **M2: Navigation** | Week 3 | Keyboard navigation works |
| **M3: Chat** | Week 4 | Can send/receive messages |
| **M4: Complete** | Week 5 | Modals, polish, documentation |

---

## API Reference (from main project)

### Endpoints Used

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/health` | GET | Check service health |
| `/api/agents` | GET | List agents |
| `/api/agents/{id}` | GET | Get agent info |
| `/api/models` | GET | List models |
| `/api/models/{id}` | GET | Get model info |
| `/api/models/{id}/select` | POST | Switch active model |
| `/api/conversations` | GET | List conversations |
| `/api/conversations/{id}` | GET | Get conversation |
| `/api/conversations/{id}` | DELETE | Delete conversation |
| `/api/chat` | POST | Send message (SSE stream) |

### SSE Event Types

| Event | Data | Description |
|-------|------|-------------|
| `message` | `{content: string}` | Text chunk |
| `tool_call` | `{tool, params}` | Agent calling a tool |
| `tool_result` | `{tool, result}` | Tool execution result |
| `done` | `{conversation_id, message_count}` | Stream complete |
| `error` | `{error: string}` | Error occurred |

---

## Notes

### Development Environment

```bash
# Watch for changes and rebuild
cargo watch -x build

# Run with debug logging
RUST_LOG=debug cargo run

# Run integration tests
cargo test --test api_integration -- --test-threads=1 --nocapture
```

### Dependencies Added

```toml
[dependencies]
ratatui = "0.29"
crossterm = "0.28"
tokio = { version = "1", features = ["full"] }
reqwest = { version = "0.12", features = ["json", "stream"] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"
anyhow = "1"
thiserror = "2"
tracing = "0.1"
tracing-subscriber = { version = "0.3", features = ["env-filter"] }
clap = { version = "4", features = ["derive"] }
futures = "0.3"
termimad = "0.30"

[dev-dependencies]
tokio-test = "0.4"
mockito = "1"
pretty_assertions = "1"
```

---

*Last Updated: January 25, 2026*
