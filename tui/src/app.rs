//! Main application module.
//!
//! Contains the TUI application state and main event loop.

use crate::api::{
    AgentInfo, ChatEvent, ConversationDetail, ConversationInfo, DoomsdayClient,
    HealthResponse, ModelInfo,
};
use crate::events::{AppEvent, EventHandler};
use crate::ui;
use anyhow::{Context, Result};
use crossterm::event::{KeyCode, KeyEvent, KeyModifiers};
use ratatui::DefaultTerminal;
use std::time::Duration;

// ============================================================
// Application Mode
// ============================================================

/// The current mode of the application.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Mode {
    /// Normal mode - navigating and viewing.
    #[default]
    Normal,
    /// Input mode - typing a message.
    Input,
    /// Command mode - typing a : command.
    Command,
    /// Agent selection modal.
    AgentModal,
    /// Model selection modal.
    ModelModal,
    /// Help modal.
    HelpModal,
}

// ============================================================
// Focus Area
// ============================================================

/// Which area of the UI has focus.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Focus {
    /// Conversation sidebar has focus.
    Sidebar,
    /// Chat message area has focus.
    #[default]
    Chat,
    /// Input field has focus.
    Input,
}

// ============================================================
// Health Status
// ============================================================

/// Simplified health status for display.
#[derive(Debug, Clone, Default)]
pub struct HealthStatus {
    pub is_healthy: bool,
    pub ollama_ok: bool,
    pub kiwix_ok: bool,
    pub runtime_ok: bool,
    pub active_model: Option<String>,
    pub last_error: Option<String>,
}

impl From<HealthResponse> for HealthStatus {
    fn from(h: HealthResponse) -> Self {
        Self {
            is_healthy: h.status == "healthy",
            ollama_ok: h.services.ollama,
            kiwix_ok: h.services.kiwix,
            runtime_ok: h.services.runtime,
            active_model: h.active_model,
            last_error: None,
        }
    }
}

// ============================================================
// Application State
// ============================================================

/// Main application state.
pub struct App {
    // -- Connection --
    /// API client for the Doomsday runtime.
    pub api_client: DoomsdayClient,
    /// Kiwix server URL (for opening in browser).
    pub kiwix_url: String,

    // -- UI State --
    /// Current application mode.
    pub mode: Mode,
    /// Which UI area has focus.
    pub focus: Focus,
    /// Whether the app should quit.
    pub should_quit: bool,

    // -- Data --
    /// Available agents.
    pub agents: Vec<AgentInfo>,
    /// Available models.
    pub models: Vec<ModelInfo>,
    /// List of conversations.
    pub conversations: Vec<ConversationInfo>,
    /// Currently loaded conversation (with messages).
    pub current_conversation: Option<ConversationDetail>,

    // -- Selection State --
    /// Index of the selected agent.
    pub selected_agent_idx: usize,
    /// Index of the selected conversation in the sidebar.
    pub selected_conversation_idx: usize,
    /// ID of the currently active model.
    pub active_model_id: Option<String>,

    // -- Input State --
    /// Message input buffer.
    pub input_buffer: String,
    /// Cursor position in input buffer.
    pub input_cursor: usize,
    /// Command input buffer (for : commands).
    pub command_buffer: String,

    // -- Chat State --
    /// Whether we're currently streaming a response.
    pub is_streaming: bool,
    /// Response being built during streaming.
    pub pending_response: String,

    // -- Health --
    /// Current health status.
    pub health: HealthStatus,

    // -- Scroll State --
    /// Scroll offset for chat messages.
    pub chat_scroll: usize,
    /// Scroll offset for conversation list.
    pub sidebar_scroll: usize,

    // -- Status --
    /// Status message to display.
    pub status_message: Option<String>,
}

impl App {
    /// Create a new application instance.
    pub fn new(api_url: &str, kiwix_url: &str) -> Result<Self> {
        let api_client =
            DoomsdayClient::new(api_url).context("Failed to create API client")?;

        Ok(Self {
            api_client,
            kiwix_url: kiwix_url.to_string(),
            mode: Mode::Normal,
            focus: Focus::Chat,
            should_quit: false,
            agents: Vec::new(),
            models: Vec::new(),
            conversations: Vec::new(),
            current_conversation: None,
            selected_agent_idx: 0,
            selected_conversation_idx: 0,
            active_model_id: None,
            input_buffer: String::new(),
            input_cursor: 0,
            command_buffer: String::new(),
            is_streaming: false,
            pending_response: String::new(),
            health: HealthStatus::default(),
            chat_scroll: 0,
            sidebar_scroll: 0,
            status_message: None,
        })
    }

    /// Initialize the application by fetching initial data from the API.
    pub async fn init(&mut self) -> Result<()> {
        // Fetch health status
        match self.api_client.health().await {
            Ok(health) => {
                self.active_model_id = health.active_model.clone();
                self.health = health.into();
            }
            Err(e) => {
                self.health.last_error = Some(e.to_string());
                self.status_message = Some(format!("Connection error: {}", e));
            }
        }

        // Fetch agents
        match self.api_client.list_agents().await {
            Ok(response) => {
                self.agents = response.agents;
            }
            Err(e) => {
                self.status_message = Some(format!("Failed to load agents: {}", e));
            }
        }

        // Fetch models
        match self.api_client.list_models().await {
            Ok(response) => {
                self.models = response.models;
                if self.active_model_id.is_none() {
                    self.active_model_id = response.active_model_id;
                }
            }
            Err(e) => {
                self.status_message = Some(format!("Failed to load models: {}", e));
            }
        }

        // Fetch conversations
        match self.api_client.list_conversations().await {
            Ok(response) => {
                self.conversations = response.conversations;
            }
            Err(e) => {
                self.status_message = Some(format!("Failed to load conversations: {}", e));
            }
        }

        Ok(())
    }

    /// Get the currently selected agent.
    pub fn current_agent(&self) -> Option<&AgentInfo> {
        self.agents.get(self.selected_agent_idx)
    }

    /// Get the current agent ID, defaulting to "general".
    pub fn current_agent_id(&self) -> &str {
        self.current_agent()
            .map(|a| a.id.as_str())
            .unwrap_or("general")
    }

    /// Run the main event loop.
    pub async fn run(&mut self, terminal: &mut DefaultTerminal) -> Result<()> {
        let mut events = EventHandler::new(Duration::from_millis(100));

        loop {
            // Render UI
            terminal.draw(|frame| ui::render(frame, self))?;

            // Handle events
            if let Some(event) = events.next().await {
                match event {
                    AppEvent::Key(key) => self.handle_key(key),
                    AppEvent::Resize(_, _) => {
                        // Terminal will handle resize automatically
                    }
                    AppEvent::Tick => {
                        // Could use for animations or polling
                    }
                }
            }

            // Check if should quit
            if self.should_quit {
                break;
            }
        }

        Ok(())
    }

    /// Handle a key event.
    pub fn handle_key(&mut self, key: KeyEvent) {
        match self.mode {
            Mode::Normal => self.handle_normal_key(key),
            Mode::Input => self.handle_input_key(key),
            Mode::Command => self.handle_command_key(key),
            Mode::AgentModal => self.handle_agent_modal_key(key),
            Mode::ModelModal => self.handle_model_modal_key(key),
            Mode::HelpModal => self.handle_help_modal_key(key),
        }
    }

    /// Handle key in Normal mode.
    fn handle_normal_key(&mut self, key: KeyEvent) {
        match key.code {
            // Quit
            KeyCode::Char('q') => self.should_quit = true,
            KeyCode::Esc => self.should_quit = true,

            // Help
            KeyCode::Char('?') => self.mode = Mode::HelpModal,

            // Enter input mode
            KeyCode::Char('i') | KeyCode::Enter => {
                self.mode = Mode::Input;
                self.focus = Focus::Input;
            }

            // Enter command mode
            KeyCode::Char(':') => {
                self.mode = Mode::Command;
                self.command_buffer.clear();
            }

            // Focus navigation
            KeyCode::Tab => self.cycle_focus(),
            KeyCode::BackTab => self.cycle_focus_reverse(),

            // Scrolling
            KeyCode::Char('j') | KeyCode::Down => self.scroll_down(),
            KeyCode::Char('k') | KeyCode::Up => self.scroll_up(),
            KeyCode::Char('g') => self.scroll_to_top(),
            KeyCode::Char('G') => self.scroll_to_bottom(),

            // Agent/Model modals
            KeyCode::Char('a') => self.mode = Mode::AgentModal,
            KeyCode::Char('m') => self.mode = Mode::ModelModal,

            // New conversation
            KeyCode::Char('n') => self.new_conversation(),

            _ => {}
        }
    }

    /// Handle key in Input mode.
    fn handle_input_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc => {
                self.mode = Mode::Normal;
                self.focus = Focus::Chat;
            }

            KeyCode::Enter => {
                if key.modifiers.contains(KeyModifiers::SHIFT) {
                    // Shift+Enter: new line
                    self.input_buffer.insert(self.input_cursor, '\n');
                    self.input_cursor += 1;
                } else {
                    // Enter: send message
                    self.send_message();
                }
            }

            KeyCode::Char(c) => {
                self.input_buffer.insert(self.input_cursor, c);
                self.input_cursor += 1;
            }

            KeyCode::Backspace => {
                if self.input_cursor > 0 {
                    self.input_cursor -= 1;
                    self.input_buffer.remove(self.input_cursor);
                }
            }

            KeyCode::Delete => {
                if self.input_cursor < self.input_buffer.len() {
                    self.input_buffer.remove(self.input_cursor);
                }
            }

            KeyCode::Left => {
                if self.input_cursor > 0 {
                    self.input_cursor -= 1;
                }
            }

            KeyCode::Right => {
                if self.input_cursor < self.input_buffer.len() {
                    self.input_cursor += 1;
                }
            }

            KeyCode::Home => self.input_cursor = 0,
            KeyCode::End => self.input_cursor = self.input_buffer.len(),

            _ => {}
        }
    }

    /// Handle key in Command mode.
    fn handle_command_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc => {
                self.mode = Mode::Normal;
                self.command_buffer.clear();
            }

            KeyCode::Enter => {
                self.execute_command();
                self.mode = Mode::Normal;
            }

            KeyCode::Char(c) => {
                self.command_buffer.push(c);
            }

            KeyCode::Backspace => {
                self.command_buffer.pop();
                if self.command_buffer.is_empty() {
                    self.mode = Mode::Normal;
                }
            }

            _ => {}
        }
    }

    /// Handle key in Agent Modal.
    fn handle_agent_modal_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc | KeyCode::Char('q') => self.mode = Mode::Normal,
            KeyCode::Enter => {
                self.mode = Mode::Normal;
            }
            KeyCode::Char('j') | KeyCode::Down => {
                if !self.agents.is_empty() {
                    self.selected_agent_idx =
                        (self.selected_agent_idx + 1) % self.agents.len();
                }
            }
            KeyCode::Char('k') | KeyCode::Up => {
                if !self.agents.is_empty() {
                    self.selected_agent_idx = self
                        .selected_agent_idx
                        .checked_sub(1)
                        .unwrap_or(self.agents.len() - 1);
                }
            }
            _ => {}
        }
    }

    /// Handle key in Model Modal.
    fn handle_model_modal_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc | KeyCode::Char('q') => self.mode = Mode::Normal,
            KeyCode::Enter => {
                // Would select model here
                self.mode = Mode::Normal;
            }
            KeyCode::Char('j') | KeyCode::Down => {
                // Navigate models
            }
            KeyCode::Char('k') | KeyCode::Up => {
                // Navigate models
            }
            _ => {}
        }
    }

    /// Handle key in Help Modal.
    fn handle_help_modal_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc | KeyCode::Char('q') | KeyCode::Char('?') | KeyCode::Enter => {
                self.mode = Mode::Normal;
            }
            _ => {}
        }
    }

    /// Cycle focus forward.
    fn cycle_focus(&mut self) {
        self.focus = match self.focus {
            Focus::Sidebar => Focus::Chat,
            Focus::Chat => Focus::Input,
            Focus::Input => Focus::Sidebar,
        };
    }

    /// Cycle focus backward.
    fn cycle_focus_reverse(&mut self) {
        self.focus = match self.focus {
            Focus::Sidebar => Focus::Input,
            Focus::Chat => Focus::Sidebar,
            Focus::Input => Focus::Chat,
        };
    }

    /// Scroll down in the current focused area.
    fn scroll_down(&mut self) {
        match self.focus {
            Focus::Sidebar => {
                if !self.conversations.is_empty()
                    && self.selected_conversation_idx < self.conversations.len() - 1
                {
                    self.selected_conversation_idx += 1;
                }
            }
            Focus::Chat => {
                self.chat_scroll = self.chat_scroll.saturating_add(1);
            }
            Focus::Input => {}
        }
    }

    /// Scroll up in the current focused area.
    fn scroll_up(&mut self) {
        match self.focus {
            Focus::Sidebar => {
                self.selected_conversation_idx =
                    self.selected_conversation_idx.saturating_sub(1);
            }
            Focus::Chat => {
                self.chat_scroll = self.chat_scroll.saturating_sub(1);
            }
            Focus::Input => {}
        }
    }

    /// Scroll to top.
    fn scroll_to_top(&mut self) {
        match self.focus {
            Focus::Sidebar => self.selected_conversation_idx = 0,
            Focus::Chat => self.chat_scroll = 0,
            Focus::Input => {}
        }
    }

    /// Scroll to bottom.
    fn scroll_to_bottom(&mut self) {
        match self.focus {
            Focus::Sidebar => {
                if !self.conversations.is_empty() {
                    self.selected_conversation_idx = self.conversations.len() - 1;
                }
            }
            Focus::Chat => {
                // Would scroll to end of messages
            }
            Focus::Input => {}
        }
    }

    /// Start a new conversation.
    fn new_conversation(&mut self) {
        self.current_conversation = None;
        self.mode = Mode::Input;
        self.focus = Focus::Input;
        self.input_buffer.clear();
        self.input_cursor = 0;
    }

    /// Send the current message.
    fn send_message(&mut self) {
        if self.input_buffer.trim().is_empty() {
            return;
        }

        // Store the message for sending
        let _message = self.input_buffer.clone();
        self.input_buffer.clear();
        self.input_cursor = 0;

        // TODO: Actually send the message via API
        // This will be implemented when we add async message handling
        self.status_message = Some("Sending...".to_string());
        self.mode = Mode::Normal;
        self.focus = Focus::Chat;
    }

    /// Execute a command.
    fn execute_command(&mut self) {
        let cmd = self.command_buffer.trim().to_string();
        self.command_buffer.clear();

        match cmd.as_str() {
            "q" | "quit" => self.should_quit = true,
            "help" => self.mode = Mode::HelpModal,
            "agents" => self.mode = Mode::AgentModal,
            "models" => self.mode = Mode::ModelModal,
            _ if cmd.starts_with("model ") => {
                let model_id = cmd.strip_prefix("model ").unwrap();
                self.status_message = Some(format!("Switching to model: {}", model_id));
                // TODO: Actually switch model via API
            }
            _ => {
                self.status_message = Some(format!("Unknown command: {}", cmd));
            }
        }
    }

    /// Handle a chat event from streaming.
    pub fn handle_chat_event(&mut self, event: ChatEvent) {
        match event {
            ChatEvent::Message { content } => {
                self.pending_response.push_str(&content);
            }
            ChatEvent::ToolCall { tool, params } => {
                self.status_message = Some(format!("Calling tool: {}", tool));
                let _ = params; // Will be used in full implementation
            }
            ChatEvent::ToolResult { tool, result } => {
                self.status_message = Some(format!("Tool {} completed", tool));
                let _ = result; // Will be used in full implementation
            }
            ChatEvent::Done {
                conversation_id,
                message_count,
            } => {
                self.is_streaming = false;
                self.status_message = Some(format!(
                    "Response complete ({} messages)",
                    message_count
                ));
                let _ = conversation_id; // Will be used in full implementation
            }
            ChatEvent::Error { error } => {
                self.is_streaming = false;
                self.status_message = Some(format!("Error: {}", error));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_mode_default() {
        assert_eq!(Mode::default(), Mode::Normal);
    }

    #[test]
    fn test_focus_default() {
        assert_eq!(Focus::default(), Focus::Chat);
    }

    #[test]
    fn test_app_creation() {
        let app = App::new("http://localhost:8000", "http://localhost:8080").unwrap();
        assert_eq!(app.mode, Mode::Normal);
        assert_eq!(app.focus, Focus::Chat);
        assert!(!app.should_quit);
        assert!(app.input_buffer.is_empty());
    }

    #[test]
    fn test_cycle_focus() {
        let mut app = App::new("http://localhost:8000", "http://localhost:8080").unwrap();
        assert_eq!(app.focus, Focus::Chat);

        app.cycle_focus();
        assert_eq!(app.focus, Focus::Input);

        app.cycle_focus();
        assert_eq!(app.focus, Focus::Sidebar);

        app.cycle_focus();
        assert_eq!(app.focus, Focus::Chat);
    }

    #[test]
    fn test_health_status_from_response() {
        let response = HealthResponse {
            status: "healthy".to_string(),
            services: crate::api::Services {
                ollama: true,
                kiwix: true,
                runtime: true,
            },
            timestamp: "2026-01-25T12:00:00".to_string(),
            active_model: Some("qwen3:1.7b".to_string()),
        };

        let status: HealthStatus = response.into();
        assert!(status.is_healthy);
        assert!(status.ollama_ok);
        assert!(status.kiwix_ok);
        assert_eq!(status.active_model, Some("qwen3:1.7b".to_string()));
    }
}
