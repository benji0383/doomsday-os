//! Main application module.
//!
//! Contains the TUI application state and main event loop.

use crate::api::{
    AgentInfo, ChatEvent, ChatRequest, ConversationDetail, ConversationInfo, DoomsdayClient,
    HealthResponse, Message, ModelInfo,
};
use crate::events::{AppEvent, EventHandler};
use crate::ui;
use anyhow::{Context, Result};
use crossterm::event::{KeyCode, KeyEvent, KeyModifiers};
use ratatui::DefaultTerminal;
use std::time::Duration;
use tokio::sync::mpsc;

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
    /// Kiwix book browser modal.
    KiwixModal,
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
    /// Index of selected model in modal.
    pub selected_model_idx: usize,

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
    /// Channel to receive chat events from async stream.
    pub chat_rx: Option<mpsc::Receiver<AppEvent>>,

    // -- Health --
    /// Current health status.
    pub health: HealthStatus,

    // -- Scroll State --
    /// Scroll offset for chat messages.
    pub chat_scroll: usize,
    /// Total lines in chat for scroll calculations.
    pub chat_total_lines: usize,
    /// Scroll offset for conversation list.
    pub sidebar_scroll: usize,

    // -- Tool Call State --
    /// Current tool call being executed (for display).
    pub current_tool_call: Option<ToolCallInfo>,

    // -- Status --
    /// Status message to display.
    pub status_message: Option<String>,

    // -- Kiwix State --
    /// List of available Kiwix books.
    pub kiwix_books: Vec<KiwixBook>,
    /// Selected book index in Kiwix modal.
    pub selected_book_idx: usize,
    /// Whether this is the first startup (show agent modal).
    pub is_first_startup: bool,
    
    // -- Refresh State --
    /// Whether the conversations list needs to be refreshed.
    pub needs_conversations_refresh: bool,
}

/// Kiwix book information.
#[derive(Debug, Clone)]
pub struct KiwixBook {
    /// Book ID/filename.
    pub id: String,
    /// Human-readable title.
    pub title: String,
}

/// Information about a tool call in progress.
#[derive(Debug, Clone)]
pub struct ToolCallInfo {
    /// Name of the tool being called.
    pub tool_name: String,
    /// Parameters (as JSON string).
    pub params: String,
    /// Result of the tool call (if completed).
    pub result: Option<String>,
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
            selected_model_idx: 0,
            input_buffer: String::new(),
            input_cursor: 0,
            command_buffer: String::new(),
            is_streaming: false,
            pending_response: String::new(),
            chat_rx: None,
            health: HealthStatus::default(),
            chat_scroll: 0,
            chat_total_lines: 0,
            sidebar_scroll: 0,
            current_tool_call: None,
            status_message: None,
            kiwix_books: Vec::new(),
            selected_book_idx: 0,
            is_first_startup: true,
            needs_conversations_refresh: false,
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

        // Fetch Kiwix books
        self.fetch_kiwix_books().await;

        // Show agent selection modal on first startup
        if self.is_first_startup && !self.agents.is_empty() {
            self.mode = Mode::AgentModal;
            self.is_first_startup = false;
        }

        Ok(())
    }

    /// Fetch available Kiwix books from the Kiwix server.
    async fn fetch_kiwix_books(&mut self) {
        // Try to get the list of books from Kiwix server
        let client = reqwest::Client::new();
        let catalog_url = format!("{}/catalog/v2/entries", self.kiwix_url);
        
        match client.get(&catalog_url).send().await {
            Ok(response) => {
                if let Ok(text) = response.text().await {
                    // Parse XML response to extract book entries
                    // Simple parsing - look for <entry> elements with title
                    self.kiwix_books = parse_kiwix_catalog(&text);
                    if self.kiwix_books.is_empty() {
                        // Fallback: try to get from content listing
                        self.kiwix_books = self.fetch_kiwix_books_fallback().await;
                    }
                }
            }
            Err(_) => {
                // Fallback to manual detection
                self.kiwix_books = self.fetch_kiwix_books_fallback().await;
            }
        }
    }

    /// Fallback method to get Kiwix books by querying the nojs endpoint.
    async fn fetch_kiwix_books_fallback(&self) -> Vec<KiwixBook> {
        let client = reqwest::Client::new();
        // Try the nojs endpoint which provides a simpler HTML listing
        let nojs_url = format!("{}/nojs", self.kiwix_url);
        
        if let Ok(response) = client.get(&nojs_url).send().await {
            if let Ok(text) = response.text().await {
                // Look for book links
                return parse_kiwix_nojs_page(&text);
            }
        }
        
        // If all else fails, return empty
        Vec::new()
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
        let mut events = EventHandler::new(Duration::from_millis(50));

        loop {
            // Render UI
            terminal.draw(|frame| ui::render(frame, self))?;

            // Check for chat events first (non-blocking)
            // Collect events to process to avoid borrow issues
            let chat_events: Vec<AppEvent> = {
                if let Some(ref mut rx) = self.chat_rx {
                    let mut collected = Vec::new();
                    while let Ok(event) = rx.try_recv() {
                        collected.push(event);
                    }
                    collected
                } else {
                    Vec::new()
                }
            };

            // Process collected chat events
            for event in chat_events {
                match event {
                    AppEvent::Chat(chat_event) => self.handle_chat_event(chat_event),
                    AppEvent::ChatError(error) => {
                        self.is_streaming = false;
                        self.status_message = Some(format!("Error: {}", error));
                    }
                    _ => {}
                }
            }

            // Handle keyboard events
            if let Some(event) = events.next().await {
                match event {
                    AppEvent::Key(key) => self.handle_key(key).await,
                    AppEvent::Resize(_, _) => {
                        // Terminal will handle resize automatically
                    }
                    AppEvent::Tick => {
                        // Used for polling chat events above
                    }
                    AppEvent::Chat(chat_event) => self.handle_chat_event(chat_event),
                    AppEvent::ChatError(error) => {
                        self.is_streaming = false;
                        self.status_message = Some(format!("Error: {}", error));
                    }
                }
            }

            // Check if conversations list needs to be refreshed
            if self.needs_conversations_refresh {
                self.needs_conversations_refresh = false;
                self.refresh_conversations().await;
            }

            // Check if should quit
            if self.should_quit {
                break;
            }
        }

        Ok(())
    }

    /// Handle a key event.
    pub async fn handle_key(&mut self, key: KeyEvent) {
        match self.mode {
            Mode::Normal => self.handle_normal_key(key).await,
            Mode::Input => self.handle_input_key(key).await,
            Mode::Command => self.handle_command_key(key).await,
            Mode::AgentModal => self.handle_agent_modal_key(key),
            Mode::ModelModal => self.handle_model_modal_key(key).await,
            Mode::HelpModal => self.handle_help_modal_key(key),
            Mode::KiwixModal => self.handle_kiwix_modal_key(key).await,
        }
    }

    /// Handle key in Normal mode.
    async fn handle_normal_key(&mut self, key: KeyEvent) {
        match key.code {
            // Quit (only 'q', not Esc)
            KeyCode::Char('q') => self.should_quit = true,
            
            // Esc in normal mode does nothing (we're already in normal mode)
            KeyCode::Esc => {}

            // Help
            KeyCode::Char('?') => self.mode = Mode::HelpModal,

            // Enter: either load selected conversation (sidebar) or enter input mode
            KeyCode::Enter => {
                if self.focus == Focus::Sidebar && !self.conversations.is_empty() {
                    self.load_selected_conversation().await;
                } else {
                    self.mode = Mode::Input;
                    self.focus = Focus::Input;
                }
            }

            // Enter input mode with 'i'
            KeyCode::Char('i') => {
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
            // Vim-style paragraph/page navigation
            KeyCode::Char('{') => self.scroll_page_up(),
            KeyCode::Char('}') => self.scroll_page_down(),
            KeyCode::Char('u') if key.modifiers.contains(KeyModifiers::CONTROL) => self.scroll_half_page_up(),
            KeyCode::Char('d') if key.modifiers.contains(KeyModifiers::CONTROL) => self.scroll_half_page_down(),

            // Agent/Model modals
            KeyCode::Char('a') => self.mode = Mode::AgentModal,
            KeyCode::Char('m') => self.mode = Mode::ModelModal,

            // Focus conversations sidebar
            KeyCode::Char('c') => {
                self.focus = Focus::Sidebar;
            }

            // Open Kiwix book browser
            KeyCode::Char('o') => self.mode = Mode::KiwixModal,

            // New conversation
            KeyCode::Char('n') => self.new_conversation(),

            // Load selected conversation
            KeyCode::Char('l') => {
                if self.focus == Focus::Sidebar && !self.conversations.is_empty() {
                    self.load_selected_conversation().await;
                }
            }

            _ => {}
        }
    }

    /// Handle key in Input mode.
    async fn handle_input_key(&mut self, key: KeyEvent) {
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
                    self.send_message().await;
                }
            }

            KeyCode::Char(c) => {
                self.input_buffer.insert(self.input_cursor, c);
                self.input_cursor += c.len_utf8();
            }

            KeyCode::Backspace => {
                if self.input_cursor > 0 {
                    // Find the previous character boundary
                    let prev = self.input_buffer[..self.input_cursor]
                        .char_indices()
                        .next_back()
                        .map(|(idx, _)| idx)
                        .unwrap_or(0);
                    self.input_buffer.remove(prev);
                    self.input_cursor = prev;
                }
            }

            KeyCode::Delete => {
                if self.input_cursor < self.input_buffer.len() {
                    self.input_buffer.remove(self.input_cursor);
                }
            }

            KeyCode::Left => {
                if self.input_cursor > 0 {
                    // Move to previous character boundary
                    let prev = self.input_buffer[..self.input_cursor]
                        .char_indices()
                        .next_back()
                        .map(|(idx, _)| idx)
                        .unwrap_or(0);
                    self.input_cursor = prev;
                }
            }

            KeyCode::Right => {
                if self.input_cursor < self.input_buffer.len() {
                    // Move to next character boundary
                    if let Some((idx, c)) = self.input_buffer[self.input_cursor..].char_indices().next() {
                        self.input_cursor += c.len_utf8();
                    }
                }
            }

            KeyCode::Home => self.input_cursor = 0,
            KeyCode::End => self.input_cursor = self.input_buffer.len(),

            _ => {}
        }
    }

    /// Handle key in Command mode.
    async fn handle_command_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc => {
                self.mode = Mode::Normal;
                self.command_buffer.clear();
            }

            KeyCode::Enter => {
                self.execute_command().await;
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
                // Select the agent and show confirmation
                if let Some(agent) = self.agents.get(self.selected_agent_idx) {
                    let agent_name = agent.name.clone();
                    self.status_message = Some(format!("Agent: {}", agent_name));
                    
                    // If we have a current conversation with a different agent,
                    // offer to start a new conversation
                    if let Some(ref conv) = self.current_conversation {
                        if conv.agent_id != agent.id {
                            // Start a new conversation with the new agent
                            self.current_conversation = None;
                            self.pending_response.clear();
                            self.chat_scroll = 0;
                            self.status_message = Some(format!(
                                "Switched to {}. Ready for new conversation.",
                                agent_name
                            ));
                        }
                    }
                }
                // After agent selection, go directly into input mode
                self.mode = Mode::Input;
                self.focus = Focus::Input;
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
    async fn handle_model_modal_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc | KeyCode::Char('q') => self.mode = Mode::Normal,
            KeyCode::Enter => {
                // Select and switch to the model
                if !self.models.is_empty() {
                    let model_id = self.models[self.selected_model_idx].id.clone();
                    self.select_model(&model_id).await;
                }
                self.mode = Mode::Normal;
            }
            KeyCode::Char('j') | KeyCode::Down => {
                if !self.models.is_empty() {
                    self.selected_model_idx = (self.selected_model_idx + 1) % self.models.len();
                }
            }
            KeyCode::Char('k') | KeyCode::Up => {
                if !self.models.is_empty() {
                    self.selected_model_idx = self
                        .selected_model_idx
                        .checked_sub(1)
                        .unwrap_or(self.models.len() - 1);
                }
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

    /// Handle key in Kiwix Modal.
    async fn handle_kiwix_modal_key(&mut self, key: KeyEvent) {
        match key.code {
            KeyCode::Esc | KeyCode::Char('q') => self.mode = Mode::Normal,
            KeyCode::Enter => {
                // Open selected book in a terminal browser
                if !self.kiwix_books.is_empty() {
                    let book_id = self.kiwix_books[self.selected_book_idx].id.clone();
                    self.open_kiwix_book(&book_id).await;
                } else {
                    // No books, just open Kiwix main page
                    self.open_kiwix_main().await;
                }
                self.mode = Mode::Normal;
            }
            KeyCode::Char('j') | KeyCode::Down => {
                if !self.kiwix_books.is_empty() {
                    self.selected_book_idx = (self.selected_book_idx + 1) % self.kiwix_books.len();
                }
            }
            KeyCode::Char('k') | KeyCode::Up => {
                if !self.kiwix_books.is_empty() {
                    self.selected_book_idx = self
                        .selected_book_idx
                        .checked_sub(1)
                        .unwrap_or(self.kiwix_books.len() - 1);
                }
            }
            _ => {}
        }
    }

    /// Open a Kiwix book in a terminal browser.
    async fn open_kiwix_book(&mut self, book_id: &str) {
        let url = format!("{}/{}", self.kiwix_url, book_id);
        self.launch_terminal_browser(&url).await;
    }

    /// Open Kiwix main page in a terminal browser.
    async fn open_kiwix_main(&mut self) {
        self.launch_terminal_browser(&self.kiwix_url.clone()).await;
    }

    /// Launch a terminal browser with the given URL.
    async fn launch_terminal_browser(&mut self, url: &str) {
        // Try browsers in order of preference: w3m, lynx, links, elinks
        let browsers = ["w3m", "lynx", "links", "elinks"];
        
        for browser in browsers {
            if let Ok(status) = std::process::Command::new("which")
                .arg(browser)
                .output()
            {
                if status.status.success() {
                    self.status_message = Some(format!("Opening {} in {}...", url, browser));
                    
                    // Spawn browser - it will take over the terminal
                    let _ = std::process::Command::new(browser)
                        .arg(url)
                        .status();
                    
                    return;
                }
            }
        }
        
        self.status_message = Some("No terminal browser found. Install w3m, lynx, links, or elinks.".to_string());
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
            Focus::Chat => {
                self.chat_scroll = 0;
            }
            Focus::Input => {}
        }
    }

    /// Scroll up by a page (10 items/lines).
    fn scroll_page_up(&mut self) {
        match self.focus {
            Focus::Sidebar => {
                self.selected_conversation_idx =
                    self.selected_conversation_idx.saturating_sub(10);
            }
            Focus::Chat => {
                self.chat_scroll = self.chat_scroll.saturating_sub(10);
            }
            Focus::Input => {}
        }
    }

    /// Scroll down by a page (10 items/lines).
    fn scroll_page_down(&mut self) {
        match self.focus {
            Focus::Sidebar => {
                if !self.conversations.is_empty() {
                    self.selected_conversation_idx = (self.selected_conversation_idx + 10)
                        .min(self.conversations.len() - 1);
                }
            }
            Focus::Chat => {
                self.chat_scroll = self.chat_scroll.saturating_add(10);
            }
            Focus::Input => {}
        }
    }

    /// Scroll up by half a page (5 items/lines).
    fn scroll_half_page_up(&mut self) {
        match self.focus {
            Focus::Sidebar => {
                self.selected_conversation_idx =
                    self.selected_conversation_idx.saturating_sub(5);
            }
            Focus::Chat => {
                self.chat_scroll = self.chat_scroll.saturating_sub(5);
            }
            Focus::Input => {}
        }
    }

    /// Scroll down by half a page (5 items/lines).
    fn scroll_half_page_down(&mut self) {
        match self.focus {
            Focus::Sidebar => {
                if !self.conversations.is_empty() {
                    self.selected_conversation_idx = (self.selected_conversation_idx + 5)
                        .min(self.conversations.len() - 1);
                }
            }
            Focus::Chat => {
                self.chat_scroll = self.chat_scroll.saturating_add(5);
            }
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
                // Scroll to the end - use usize::MAX since chat_total_lines
                // is updated during rendering. The scroll value will be clamped
                // during rendering, so using MAX ensures we always reach the bottom.
                self.chat_scroll = usize::MAX;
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
        self.pending_response.clear();
        self.chat_scroll = 0;
    }

    /// Send the current message.
    async fn send_message(&mut self) {
        if self.input_buffer.trim().is_empty() {
            return;
        }

        let message = self.input_buffer.clone();
        self.input_buffer.clear();
        self.input_cursor = 0;

        // Build chat request
        let request = ChatRequest {
            agent_id: self.current_agent_id().to_string(),
            message: message.clone(),
            conversation_id: self.current_conversation.as_ref().map(|c| c.id.clone()),
            model_id: self.active_model_id.clone(),
        };

        // Update UI state
        self.is_streaming = true;
        self.pending_response.clear();
        self.status_message = Some("Sending...".to_string());
        self.mode = Mode::Normal;
        self.focus = Focus::Chat;

        // Add user message to current conversation display
        if let Some(ref mut conv) = self.current_conversation {
            conv.messages.push(Message {
                role: "user".to_string(),
                content: message.clone(),
                tool_name: None,
                tool_result: None,
            });
        } else {
            // Create a placeholder conversation
            self.current_conversation = Some(ConversationDetail {
                id: String::new(),
                agent_id: self.current_agent_id().to_string(),
                title: message.chars().take(30).collect(),
                messages: vec![Message {
                    role: "user".to_string(),
                    content: message.clone(),
                    tool_name: None,
                    tool_result: None,
                }],
                created_at: String::new(),
                updated_at: String::new(),
            });
        }

        // Start async chat stream
        let (tx, rx) = mpsc::channel(100);
        self.chat_rx = Some(rx);

        let api_client = self.api_client.clone();
        tokio::spawn(async move {
            match api_client.chat_stream(request).await {
                Ok(mut stream_rx) => {
                    while let Some(result) = stream_rx.recv().await {
                        match result {
                            Ok(chat_event) => {
                                if tx.send(AppEvent::Chat(chat_event)).await.is_err() {
                                    break;
                                }
                            }
                            Err(e) => {
                                let _ = tx.send(AppEvent::ChatError(e.to_string())).await;
                                break;
                            }
                        }
                    }
                }
                Err(e) => {
                    let _ = tx.send(AppEvent::ChatError(e.to_string())).await;
                }
            }
        });
    }

    /// Load the selected conversation from the sidebar.
    async fn load_selected_conversation(&mut self) {
        if self.conversations.is_empty() {
            return;
        }

        let conv_id = self.conversations[self.selected_conversation_idx].id.clone();
        self.status_message = Some("Loading conversation...".to_string());

        match self.api_client.get_conversation(&conv_id).await {
            Ok(conv) => {
                self.current_conversation = Some(conv);
                self.chat_scroll = 0;
                self.status_message = None;
                self.focus = Focus::Chat;
            }
            Err(e) => {
                self.status_message = Some(format!("Failed to load: {}", e));
            }
        }
    }

    /// Select a model via API.
    async fn select_model(&mut self, model_id: &str) {
        self.status_message = Some(format!("Switching to model: {}...", model_id));

        match self.api_client.select_model(model_id).await {
            Ok(response) => {
                self.active_model_id = Some(response.model_id.clone());
                // Update the models list to reflect new active state
                for model in &mut self.models {
                    model.active = model.id == response.model_id;
                }
                self.status_message = Some(format!("Switched to {}", response.model_name));
            }
            Err(e) => {
                self.status_message = Some(format!("Failed to switch model: {}", e));
            }
        }
    }

    /// Execute a command.
    async fn execute_command(&mut self) {
        let cmd = self.command_buffer.trim().to_string();
        self.command_buffer.clear();

        match cmd.as_str() {
            "q" | "quit" => self.should_quit = true,
            "help" => self.mode = Mode::HelpModal,
            "agents" => self.mode = Mode::AgentModal,
            "models" => self.mode = Mode::ModelModal,
            "refresh" | "r" => {
                self.status_message = Some("Refreshing...".to_string());
                let _ = self.init().await;
                self.status_message = Some("Refreshed".to_string());
            }
            _ if cmd.starts_with("model ") => {
                let model_id = cmd.strip_prefix("model ").unwrap();
                self.select_model(model_id).await;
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
                self.status_message = Some(format!("🔧 Calling {}...", tool));
                self.current_tool_call = Some(ToolCallInfo {
                    tool_name: tool,
                    params,
                    result: None,
                });
            }
            ChatEvent::ToolResult { tool, result } => {
                self.status_message = Some(format!("✓ {} complete", tool));
                // Update tool call with result
                if let Some(ref mut tc) = self.current_tool_call {
                    if tc.tool_name == tool {
                        tc.result = Some(result);
                    }
                }
            }
            ChatEvent::Done {
                conversation_id,
                message_count,
            } => {
                self.is_streaming = false;
                
                // Add assistant response to conversation
                if let Some(ref mut conv) = self.current_conversation {
                    if !self.pending_response.is_empty() {
                        conv.messages.push(Message {
                            role: "assistant".to_string(),
                            content: self.pending_response.clone(),
                            tool_name: None,
                            tool_result: None,
                        });
                    }
                    // Update conversation ID if it was a new conversation
                    if conv.id.is_empty() {
                        conv.id = conversation_id.clone();
                    }
                }
                
                self.pending_response.clear();
                self.current_tool_call = None;
                self.chat_rx = None;
                self.status_message = Some(format!("✓ {} messages", message_count));
                
                // Trigger refresh of conversations list to show new conversation
                self.needs_conversations_refresh = true;
            }
            ChatEvent::Error { error } => {
                self.is_streaming = false;
                self.pending_response.clear();
                self.current_tool_call = None;
                self.chat_rx = None;
                self.status_message = Some(format!("Error: {}", error));
            }
        }
    }
    
    /// Refresh conversations list from the API.
    pub async fn refresh_conversations(&mut self) {
        match self.api_client.list_conversations().await {
            Ok(response) => {
                self.conversations = response.conversations;
                self.status_message = Some("Conversations refreshed".to_string());
            }
            Err(e) => {
                self.status_message = Some(format!("Failed to refresh: {}", e));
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

    #[test]
    fn test_new_conversation_resets_state() {
        let mut app = App::new("http://localhost:8000", "http://localhost:8080").unwrap();
        app.input_buffer = "some text".to_string();
        app.input_cursor = 5;
        app.pending_response = "pending".to_string();
        app.chat_scroll = 10;

        app.new_conversation();

        assert!(app.current_conversation.is_none());
        assert!(app.input_buffer.is_empty());
        assert_eq!(app.input_cursor, 0);
        assert!(app.pending_response.is_empty());
        assert_eq!(app.chat_scroll, 0);
        assert_eq!(app.mode, Mode::Input);
        assert_eq!(app.focus, Focus::Input);
    }

    #[test]
    fn test_parse_kiwix_catalog() {
        let xml = r#"<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>All Entries</title>
  <entry>
    <id>urn:uuid:c89dc66d-43be-4f6c-0564-598ba2f063a6</id>
    <title>WikiMed Medical Encyclopedia</title>
    <link rel="http://opds-spec.org/image/thumbnail"
          href="/catalog/v2/illustration/c89dc66d/?size=48"
          type="image/png"/>
    <link type="text/html" href="/content/wikipedia_en_medicine_maxi_2025-09" />
  </entry>
  <entry>
    <id>urn:uuid:abc123</id>
    <title>Test Book</title>
    <link type="text/html" href="/content/test_book_2025" />
  </entry>
</feed>"#;

        let books = parse_kiwix_catalog(xml);
        assert_eq!(books.len(), 2);
        assert_eq!(books[0].id, "wikipedia_en_medicine_maxi_2025-09");
        assert_eq!(books[0].title, "WikiMed Medical Encyclopedia");
        assert_eq!(books[1].id, "test_book_2025");
        assert_eq!(books[1].title, "Test Book");
    }

    #[test]
    fn test_parse_kiwix_nojs_page() {
        let html = r#"<!DOCTYPE html>
<html>
<body>
  <div class="book__list">
    <div class="book__wrapper">
      <a class="book__link" href="/content/wikipedia_en_medicine_maxi_2025-09" title="Preview">
        <div class="book__icon"></div>
        <div class="book__header">
          <div id="book__title">WikiMed Medical Encyclopedia</div>
        </div>
      </a>
    </div>
    <div class="book__wrapper">
      <a class="book__link" href="/content/another_book_2025" title="Preview">
        <div id="book__title">Another Book</div>
      </a>
    </div>
  </div>
</body>
</html>"#;

        let books = parse_kiwix_nojs_page(html);
        assert_eq!(books.len(), 2);
        assert_eq!(books[0].id, "wikipedia_en_medicine_maxi_2025-09");
        assert_eq!(books[0].title, "WikiMed Medical Encyclopedia");
        assert_eq!(books[1].id, "another_book_2025");
        assert_eq!(books[1].title, "Another Book");
    }

    #[test]
    fn test_parse_kiwix_catalog_html_entities() {
        let xml = r#"<entry>
    <title>Test &amp; Book &lt;2025&gt;</title>
    <link type="text/html" href="/content/test_book" />
</entry>"#;

        let books = parse_kiwix_catalog(xml);
        assert_eq!(books.len(), 1);
        assert_eq!(books[0].title, "Test & Book <2025>");
    }
}

// ============================================================
// Helper Functions for Kiwix Book Parsing
// ============================================================

/// Parse Kiwix OPDS catalog XML to extract book entries.
fn parse_kiwix_catalog(xml: &str) -> Vec<KiwixBook> {
    let mut books = Vec::new();
    
    // Simple XML parsing - look for <entry> elements
    // Format: <entry><title>...</title><link type="text/html" href="/content/..." /></entry>
    for entry in xml.split("<entry") {
        if let Some(title_start) = entry.find("<title>") {
            if let Some(title_end) = entry.find("</title>") {
                let title = &entry[title_start + 7..title_end];
                
                // Look for the content link - must have type="text/html"
                // The link format is: <link type="text/html" href="/content/book_id" />
                if let Some(link_start) = entry.find("type=\"text/html\"") {
                    // Find the href attribute in this link element
                    let link_section = &entry[link_start..];
                    if let Some(href_pos) = link_section.find("href=\"") {
                        let href_start = href_pos + 6;
                        if let Some(href_end) = link_section[href_start..].find('"') {
                            let href = &link_section[href_start..href_start + href_end];
                            // Extract the book ID from href (e.g., "/content/wikipedia_en_medicine_maxi_2025-09")
                            let id = href
                                .trim_start_matches('/')
                                .trim_start_matches("content/")
                                .to_string();
                            if !id.is_empty() {
                                books.push(KiwixBook {
                                    id,
                                    title: html_decode(title),
                                });
                            }
                        }
                    }
                }
            }
        }
    }
    
    books
}

/// Parse Kiwix nojs page HTML to extract book links.
/// The nojs page has structure like:
/// <a class="book__link" href="/content/book_id" title="Preview">
///   <div id="book__title">Book Title</div>
/// </a>
fn parse_kiwix_nojs_page(html: &str) -> Vec<KiwixBook> {
    let mut books = Vec::new();
    
    // Look for book links in the nojs page
    // Format: <a class="book__link" href="/content/book_id" ...>
    for link_start in html.match_indices("class=\"book__link\"") {
        let section = &html[link_start.0..];
        
        // Find the href attribute
        if let Some(href_pos) = section.find("href=\"/content/") {
            let href_start = href_pos + 15; // length of 'href="/content/'
            if let Some(href_end) = section[href_start..].find('"') {
                let id = section[href_start..href_start + href_end].to_string();
                
                // Try to find the title in book__title div
                let title = if let Some(title_div_start) = section.find("id=\"book__title\"") {
                    let title_section = &section[title_div_start..];
                    if let Some(title_start) = title_section.find('>') {
                        if let Some(title_end) = title_section[title_start + 1..].find('<') {
                            html_decode(title_section[title_start + 1..title_start + 1 + title_end].trim())
                        } else {
                            id.clone()
                        }
                    } else {
                        id.clone()
                    }
                } else {
                    id.clone()
                };
                
                if !id.is_empty() {
                    books.push(KiwixBook { id, title });
                }
            }
        }
    }
    
    // Remove duplicates
    books.dedup_by(|a, b| a.id == b.id);
    books
}

/// Simple HTML entity decoding.
fn html_decode(s: &str) -> String {
    s.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", "\"")
        .replace("&#39;", "'")
        .replace("&apos;", "'")
}