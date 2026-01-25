# Doomsday TUI (Rust) — Project Tasks

> **Version:** 0.1.0  
> **Created:** January 25, 2026  
> **Status:** Phase 5 In Progress - Ergonomics Improved  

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
│   ├── main.rs             # ✅ Binary entry point (working)
│   ├── api.rs              # ✅ HTTP API client (complete)
│   ├── app.rs              # ✅ Application state (async chat + vim nav + kiwix)
│   ├── events.rs           # ✅ Event handling (with chat events)
│   ├── ui.rs               # ✅ UI rendering (tool call display + kiwix modal)
│   └── widgets.rs          # ✅ Custom widgets (basic impl)
└── tests/
    └── api_integration.rs  # ✅ API integration tests (11 tests passing)
```

---

## Task Categories

| Category | Description | Priority |
|----------|-------------|----------|
| 🔌 **API Client** | HTTP client for runtime API | ✅ DONE |
| 🧪 **Integration Tests** | API endpoint verification | ✅ DONE |
| 🏗️ **App Structure** | State management, event loop | ✅ DONE |
| 🎨 **UI Layout** | Main layout with ratatui | ✅ DONE |
| 📝 **Input Handling** | Keyboard events, commands | ✅ DONE |
| 💬 **Chat Widget** | Message display, streaming | ✅ DONE (basic) |
| 📋 **Sidebar** | Conversation list | ✅ DONE |
| 🔧 **Modals** | Agent/Model/Kiwix selection | ✅ DONE |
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

## Phase 1: Application Core ✅ MOSTLY COMPLETED

### 🏗️ App Structure

- [x] **APP-001**: Define App state struct ✅ *2026-01-25*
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

- [x] **APP-002**: Define Mode enum (Normal, Input, Command, Modal) ✅ *2026-01-25*
- [x] **APP-003**: Define Focus enum (Sidebar, Chat, Input) ✅ *2026-01-25*
- [x] **APP-004**: Implement app initialization ✅ *2026-01-25*
  - Connect to API
  - Fetch initial data (health, agents, models, conversations)

- [x] **APP-005**: Implement main event loop ✅ *2026-01-25*
  ```rust
  loop {
      terminal.draw(|f| ui::render(f, &app))?;
      if let Some(event) = events.next().await { app.handle(event); }
      if app.should_quit { break; }
  }
  ```

- [x] **APP-006**: Implement graceful shutdown ✅ *2026-01-25*
  - Restore terminal state
  - Cancel pending requests

### 📝 Event Handling

- [x] **EVT-001**: Create event types ✅ *2026-01-25*
  ```rust
  pub enum AppEvent {
      Key(KeyEvent),
      Resize(u16, u16),
      Tick,
  }
  ```

- [x] **EVT-002**: Implement crossterm event reader (async) ✅ *2026-01-25*
- [x] **EVT-003**: Implement key mapping ✅ *2026-01-25*
  - Normal mode: j/k/g/G/{/}/Ctrl+u/d/Tab/m/n/q/?
  - Input mode: Enter/Shift+Enter/Esc
  - Command mode: :command parsing

- [x] **EVT-004**: Implement mode transitions ✅ *2026-01-25*
- [x] **EVT-005**: Implement command parsing (`:model`, `:quit`) ✅ *2026-01-25*

---

## Phase 2: UI Layout ✅ BASIC IMPLEMENTATION

### 🎨 Main Layout

- [x] **UI-001**: Implement main layout structure ✅ *2026-01-25*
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

- [x] **UI-002**: Implement Header widget ✅ *2026-01-25*
  - App title
  - Current model indicator
  - Current agent indicator

- [x] **UI-003**: Implement StatusBar widget ✅ *2026-01-25*
  - Keybinding hints
  - Connection status indicators

- [x] **UI-004**: Implement theme/colors ✅ *2026-01-25*
  - Dark theme (green/cyan accents)
  - Focused/unfocused states

### 📋 Sidebar Widget

- [x] **SIDE-001**: Implement ConversationList widget ✅ *2026-01-25*
- [x] **SIDE-002**: Implement ConversationItem rendering ✅ *2026-01-25*
  - Title (truncated)
  - Agent icon
  - Selected state

- [x] **SIDE-003**: Implement list navigation (j/k) ✅ *2026-01-25*
- [x] **SIDE-004**: Implement conversation selection (l) ✅ *2026-01-25*
- [x] **SIDE-005**: Implement new conversation (n) ✅ *2026-01-25*

### 💬 Chat Widget

- [x] **CHAT-001**: Implement ChatArea widget ✅ *2026-01-25*
- [x] **CHAT-002**: Implement MessageWidget ✅ *2026-01-25*
  - User messages (right-aligned or distinct color)
  - Assistant messages (markdown rendered)
  - Tool calls (collapsible or dimmed)

- [x] **CHAT-003**: Implement scrolling (j/k/g/G/{/}/Ctrl+u/d) ✅ *2026-01-25*
- [ ] **CHAT-004**: Implement auto-scroll on new messages (removed - caused issues)
- [x] **CHAT-005**: Implement streaming response display ✅ *2026-01-25*
  - Show partial response as it arrives
  - Typing indicator

### 📝 Input Widget

- [x] **INPUT-001**: Implement ChatInput widget ✅ *2026-01-25*
- [x] **INPUT-002**: Implement text editing ✅ *2026-01-25*
  - Character input
  - Backspace, Delete
  - Cursor movement (arrow keys)

- [x] **INPUT-003**: Implement multi-line support (Shift+Enter) ✅ *2026-01-25*
- [x] **INPUT-004**: Implement send on Enter ✅ *2026-01-25*
- [x] **INPUT-005**: Show send indicator / loading state ✅ *2026-01-25*

---

## Phase 3: Chat Functionality ✅ COMPLETED

### 💬 Chat Flow

- [x] **CHAT-010**: Implement send message flow ✅ *2026-01-25*
  1. Get message from input
  2. Clear input
  3. Add user message to display
  4. Start streaming request
  5. Display chunks as they arrive
  6. Handle done/error events

- [x] **CHAT-011**: Implement conversation switching ✅ *2026-01-25*
- [x] **CHAT-012**: Implement conversation creation ✅ *2026-01-25*
- [x] **CHAT-013**: Implement agent switching during chat ✅ *2026-01-25*
  - Shows status message on agent selection
  - Clears current conversation when switching to different agent
- [x] **CHAT-014**: Handle tool call display ✅ *2026-01-25*
  - Show tool name with 🔧 icon
  - Show "Calling tool..." indicator during execution
  - Display truncated tool results
- [x] **CHAT-015**: Auto-refresh conversations list ✅ *2026-01-25*
  - Automatically refresh after chat completion
  - Non-blocking refresh using `needs_conversations_refresh` flag

### 📄 Markdown Rendering

- [ ] **MD-001**: Integrate termimad for markdown
- [ ] **MD-002**: Render headers, bold, italic
- [ ] **MD-003**: Render code blocks (no highlighting initially)
- [ ] **MD-004**: Render lists and blockquotes
- [ ] **MD-005**: Render links (display only, not clickable)

---

## Phase 4: Modals ✅ BASIC IMPLEMENTATION

### 🔧 Modal System

- [x] **MODAL-001**: Implement modal rendering (centered overlay) ✅ *2026-01-25*
- [x] **MODAL-002**: Implement modal keybindings (Esc to close, j/k to navigate) ✅ *2026-01-25*

### 🤖 Agent Selector Modal

- [x] **AGENT-001**: Implement AgentSelectorModal ✅ *2026-01-25*
- [x] **AGENT-002**: Show agent list with descriptions ✅ *2026-01-25*
- [x] **AGENT-003**: Implement selection and close ✅ *2026-01-25*

### 🧠 Model Selector Modal

- [x] **MODEL-001**: Implement ModelSelectorModal ✅ *2026-01-25*
- [x] **MODEL-002**: Show model list with active indicator ✅ *2026-01-25*
- [x] **MODEL-003**: Implement selection and API call ✅ *2026-01-25*

### ❓ Help Modal

- [x] **HELP-001**: Implement HelpModal ✅ *2026-01-25*
- [x] **HELP-002**: Show all keybindings organized by section ✅ *2026-01-25*

### 📖 Kiwix Browser Modal

- [x] **KIWIX-001**: Implement KiwixModal ✅ *2026-01-25*
- [x] **KIWIX-002**: Fetch available books from Kiwix server ✅ *2026-01-25*
  - Fixed XML OPDS catalog parsing to handle `type="text/html"` links correctly
  - Added `/nojs` fallback endpoint for simpler HTML parsing
- [x] **KIWIX-003**: Open selected book in terminal browser (w3m/lynx) ✅ *2026-01-25*
- [x] **KIWIX-004**: Fix "No Kiwix books detected" bug ✅ *2026-01-25*
  - Root cause: `parse_kiwix_catalog` was matching catalog thumbnail links instead of content links
  - Fixed by looking for `type="text/html"` attribute in link elements
  - Added `parse_kiwix_nojs_page` as robust fallback parser

---

## Phase 5: Polish (Week 5-6)

### 🎯 UX Improvements

- [ ] **UX-001**: Add loading spinners/indicators
- [x] **UX-002**: Add error messages in status bar ✅ *2026-01-25*
- [x] **UX-003**: Add success confirmations ✅ *2026-01-25*
- [x] **UX-004**: Improve focus transitions ✅ *2026-01-25*
  - Esc returns to normal mode (doesn't quit)
  - 'c' focuses conversations sidebar
  - Enter on sidebar loads selected conversation
  - Agent selection enters input mode directly
- [ ] **UX-005**: Add conversation title auto-generation
- [x] **UX-006**: Show agent modal on first startup ✅ *2026-01-25*
- [x] **UX-007**: Fix G keybind to scroll to bottom ✅ *2026-01-25*

### 🧪 Testing

- [x] **TEST-020**: Add unit tests for state management ✅ *2026-01-25* (partial)
  - test_new_conversation_resets_state
  - Now 23 unit tests passing
- [x] **TEST-023**: Add unit tests for Kiwix book parsing ✅ *2026-01-25*
  - test_parse_kiwix_catalog
  - test_parse_kiwix_nojs_page  
  - test_parse_kiwix_catalog_html_entities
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
| **M1: Basic TUI** | ✅ Done | Layout renders, basic navigation |
| **M2: Navigation** | ✅ Done | Keyboard navigation, modals work |
| **M3: Chat** | ✅ Done | Send/receive messages, streaming, vim nav, tool calls |
| **M4: Complete** | Week 5 | Polish, documentation |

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
