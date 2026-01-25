"""
Custom widgets for Doomsday OS TUI.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from rich.markdown import Markdown
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Button, Label, ListItem, ListView, Static, TextArea


# ============================================================
# ASCII Logo
# ============================================================

DOOMSDAY_LOGO = r"""
██████╗  ██████╗  ██████╗ ███╗   ███╗███████╗██████╗  █████╗ ██╗   ██╗
██╔══██╗██╔═══██╗██╔═══██╗████╗ ████║██╔════╝██╔══██╗██╔══██╗╚██╗ ██╔╝
██║  ██║██║   ██║██║   ██║██╔████╔██║███████╗██║  ██║███████║ ╚████╔╝ 
██║  ██║██║   ██║██║   ██║██║╚██╔╝██║╚════██║██║  ██║██╔══██║  ╚██╔╝  
██████╔╝╚██████╔╝╚██████╔╝██║ ╚═╝ ██║███████║██████╔╝██║  ██║   ██║   
╚═════╝  ╚═════╝  ╚═════╝ ╚═╝     ╚═╝╚══════╝╚═════╝ ╚═╝  ╚═╝   ╚═╝   
                          ██████╗ ███████╗                            
                          ██╔═══██╗██╔════╝                            
                          ██║   ██║███████╗                            
                          ██║   ██║╚════██║                            
                          ╚██████╔╝███████║                            
                           ╚═════╝ ╚══════╝                            
"""

SMALL_LOGO = r"""
 ___  ___  ___  __  __ ___ ___   ___   ___  ___
|   \/ _ \/ _ \|  \/  / __|   \ /_\ \ / / / _ \/ __|
| |) | (_) | (_) | |\/| \__ \ |) / _ \ V /  | (_) \__ \
|___/ \___/ \___/|_|  |_|___/___/_/ \_\_/    \___/|___/
"""


# ============================================================
# Data Models
# ============================================================


@dataclass
class MessageData:
    """Data for a chat message."""
    
    role: str  # "user", "assistant", "tool"
    content: str
    tool_name: str | None = None
    tool_result: str | None = None
    citations: list[dict] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class ConversationData:
    """Data for a conversation."""
    
    id: str
    agent_id: str
    title: str
    messages: list[MessageData] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)


# ============================================================
# Welcome Screen
# ============================================================


class WelcomeScreen(Vertical):
    """
    Welcome screen with logo and keyboard shortcuts.
    Shown at startup before any chat begins.
    """
    
    DEFAULT_CSS = """
    WelcomeScreen {
        width: 100%;
        height: 100%;
        align: center middle;
        background: #1a1a2e;
    }
    
    WelcomeScreen #welcome-inner {
        width: auto;
        height: auto;
        align: center middle;
    }
    
    WelcomeScreen .logo {
        color: #4ade80;
        text-align: center;
    }
    
    WelcomeScreen .tagline {
        color: #f8fafc;
        text-align: center;
        text-style: bold;
        margin-top: 1;
    }
    
    WelcomeScreen .subtitle {
        color: #94a3b8;
        text-align: center;
        margin-bottom: 2;
    }
    
    WelcomeScreen #shortcuts-box {
        width: 70;
        height: auto;
        background: #16213e;
        border: round #334155;
        padding: 2;
        margin-top: 2;
    }
    
    WelcomeScreen .shortcuts-title {
        color: #60a5fa;
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }
    
    WelcomeScreen .shortcut-row {
        height: 1;
        margin: 0 2;
    }
    
    WelcomeScreen .key {
        width: 20;
        color: #fef08a;
        text-style: bold;
    }
    
    WelcomeScreen .desc {
        width: 1fr;
        color: #f8fafc;
    }
    
    WelcomeScreen .section-title {
        color: #f472b6;
        text-style: bold;
        margin-top: 1;
        margin-bottom: 1;
    }
    
    WelcomeScreen .hint {
        color: #94a3b8;
        text-align: center;
        margin-top: 2;
        text-style: italic;
    }
    """
    
    def compose(self) -> ComposeResult:
        with Vertical(id="welcome-inner"):
            yield Static(SMALL_LOGO, classes="logo")
            yield Static("Offline AI Knowledge System", classes="tagline")
            yield Static("Your survival companion for the post-internet age", classes="subtitle")
            
            with Vertical(id="shortcuts-box"):
                yield Static("⌨️  Keyboard Shortcuts", classes="shortcuts-title")
                
                yield Static("Navigation", classes="section-title")
                with Horizontal(classes="shortcut-row"):
                    yield Static("n", classes="key")
                    yield Static("New chat (select agent)", classes="desc")
                with Horizontal(classes="shortcut-row"):
                    yield Static("j / k", classes="key")
                    yield Static("Navigate chat history", classes="desc")
                with Horizontal(classes="shortcut-row"):
                    yield Static("Esc", classes="key")
                    yield Static("Enter command mode", classes="desc")
                
                yield Static("Input", classes="section-title")
                with Horizontal(classes="shortcut-row"):
                    yield Static("Enter", classes="key")
                    yield Static("Send message", classes="desc")
                with Horizontal(classes="shortcut-row"):
                    yield Static("Shift+Enter / Ctrl+Enter", classes="key")
                    yield Static("New line", classes="desc")
                
                yield Static("Commands", classes="section-title")
                with Horizontal(classes="shortcut-row"):
                    yield Static(":kiwix [query]", classes="key")
                    yield Static("Open Kiwix browser", classes="desc")
                with Horizontal(classes="shortcut-row"):
                    yield Static(":gui", classes="key")
                    yield Static("Open web interface", classes="desc")
                with Horizontal(classes="shortcut-row"):
                    yield Static("q / :quit", classes="key")
                    yield Static("Exit application", classes="desc")
            
            yield Static("Press  n  to start a new chat", classes="hint")


# ============================================================
# Help Modal
# ============================================================


class HelpModal(ModalScreen):
    """
    Help modal showing keyboard shortcuts.
    Same content as welcome screen but as a dismissible modal.
    """
    
    DEFAULT_CSS = """
    HelpModal {
        align: center middle;
    }
    
    HelpModal #help-container {
        width: 75;
        height: auto;
        max-height: 90%;
        background: #16213e;
        border: round #4ade80;
        padding: 2;
    }
    
    HelpModal .help-title {
        text-align: center;
        color: #4ade80;
        text-style: bold;
        margin-bottom: 2;
    }
    
    HelpModal .shortcuts-title {
        color: #60a5fa;
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }
    
    HelpModal .shortcut-row {
        height: 1;
        margin: 0 2;
    }
    
    HelpModal .key {
        width: 25;
        color: #fef08a;
        text-style: bold;
    }
    
    HelpModal .desc {
        width: 1fr;
        color: #f8fafc;
    }
    
    HelpModal .section-title {
        color: #f472b6;
        text-style: bold;
        margin-top: 1;
        margin-bottom: 1;
    }
    
    HelpModal .hint {
        color: #94a3b8;
        text-align: center;
        margin-top: 2;
        text-style: italic;
    }
    
    HelpModal #close-btn {
        margin-top: 2;
        width: 100%;
        background: #334155;
        color: #f8fafc;
    }
    """
    
    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("q", "close", "Close", show=False),
        Binding("?", "close", "Close", show=False),
        Binding("enter", "close", "Close", show=False),
    ]
    
    def compose(self) -> ComposeResult:
        with Vertical(id="help-container"):
            yield Static("⌨️  Keyboard Shortcuts", classes="help-title")
            
            yield Static("Navigation", classes="section-title")
            with Horizontal(classes="shortcut-row"):
                yield Static("n", classes="key")
                yield Static("New chat (select agent)", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static("m", classes="key")
                yield Static("Select model", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static("j / k", classes="key")
                yield Static("Scroll messages up/down", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static("g / G", classes="key")
                yield Static("Scroll to top/bottom", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static("Esc", classes="key")
                yield Static("Enter command mode", classes="desc")
            
            yield Static("Input", classes="section-title")
            with Horizontal(classes="shortcut-row"):
                yield Static("Enter", classes="key")
                yield Static("Send message", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static("Shift+Enter / Ctrl+Enter", classes="key")
                yield Static("Insert new line", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static("i", classes="key")
                yield Static("Enter insert mode (from command mode)", classes="desc")
            
            yield Static("TUI Commands (type in chat)", classes="section-title")
            with Horizontal(classes="shortcut-row"):
                yield Static(":kiwix [query]", classes="key")
                yield Static("Open Kiwix browser", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static(":gui", classes="key")
                yield Static("Open web interface", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static(":model <id>", classes="key")
                yield Static("Switch to model", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static(":models", classes="key")
                yield Static("List available models", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static(":help", classes="key")
                yield Static("Show this help", classes="desc")
            with Horizontal(classes="shortcut-row"):
                yield Static("q / :quit", classes="key")
                yield Static("Exit application", classes="desc")
            
            yield Button("Close (Esc)", id="close-btn", variant="default")
            yield Static("Press Esc, Enter, or ? to close", classes="hint")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close-btn":
            self.dismiss()
    
    def action_close(self) -> None:
        self.dismiss()


# ============================================================
# Agent Selector Modal
# ============================================================


class AgentOption(Button):
    """A selectable agent option in the modal."""
    
    DEFAULT_CSS = """
    AgentOption {
        width: 100%;
        height: auto;
        min-height: 3;
        padding: 1;
        margin: 0 0 1 0;
        background: #1f3460;
        border: solid #334155;
        text-align: left;
    }
    
    AgentOption:hover {
        background: #334155;
        border: solid #4ade80;
    }
    
    AgentOption:focus {
        background: #334155;
        border: solid #4ade80;
    }
    """
    
    def __init__(self, agent_id: str, name: str, description: str, **kwargs):
        super().__init__(**kwargs)
        self.agent_id = agent_id
        self.agent_name = name
        self.agent_description = description
    
    def compose(self) -> ComposeResult:
        yield Label(f"🤖 {self.agent_name}", classes="agent-name")
        yield Label(self.agent_description, classes="agent-description")


class AgentSelectorModal(ModalScreen):
    """Modal dialog for selecting an agent when starting a new chat."""
    
    DEFAULT_CSS = """
    AgentSelectorModal {
        align: center middle;
    }
    
    AgentSelectorModal #modal-container {
        width: 60;
        height: auto;
        max-height: 80%;
        background: #16213e;
        border: round #4ade80;
        padding: 2;
    }
    
    AgentSelectorModal .modal-title {
        text-align: center;
        color: #4ade80;
        text-style: bold;
        margin-bottom: 2;
    }
    
    AgentSelectorModal .modal-hint {
        text-align: center;
        color: #94a3b8;
        margin-top: 1;
    }
    
    AgentSelectorModal .agent-name {
        color: #f8fafc;
        text-style: bold;
    }
    
    AgentSelectorModal .agent-description {
        color: #94a3b8;
    }
    
    AgentSelectorModal #cancel-btn {
        margin-top: 1;
        width: 100%;
        background: #334155;
        color: #f8fafc;
    }
    """
    
    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("j", "focus_next", "Next", show=False),
        Binding("k", "focus_previous", "Previous", show=False),
        Binding("down", "focus_next", "Next", show=False),
        Binding("up", "focus_previous", "Previous", show=False),
        Binding("enter", "select_focused", "Select", show=False),
    ]
    
    class AgentSelected(Message):
        """Message sent when an agent is selected."""
        
        def __init__(self, agent_id: str, agent_name: str):
            self.agent_id = agent_id
            self.agent_name = agent_name
            super().__init__()
    
    def __init__(self, agents: list[dict], **kwargs):
        super().__init__(**kwargs)
        self.agents = agents
        self._focused_index = 0
    
    def compose(self) -> ComposeResult:
        with Vertical(id="modal-container"):
            yield Static("Select an Agent", classes="modal-title")
            
            for agent in self.agents:
                # Sanitize agent ID for valid Textual widget ID
                safe_id = agent["id"].replace(":", "_").replace(".", "_").replace("/", "_")
                yield AgentOption(
                    agent_id=agent["id"],
                    name=agent["name"],
                    description=agent.get("description", ""),
                    id=f"agent-opt-{safe_id}",
                )
            
            yield Button("Cancel", id="cancel-btn", variant="default")
            yield Static("Press Esc to cancel | j/k to navigate | Enter to select", classes="modal-hint")
    
    def on_mount(self) -> None:
        """Focus the first agent option on mount."""
        options = self.query(AgentOption)
        if options:
            options.first().focus()
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel-btn":
            self.dismiss(None)
        elif isinstance(event.button, AgentOption):
            self.dismiss({
                "agent_id": event.button.agent_id,
                "agent_name": event.button.agent_name,
            })
    
    def action_cancel(self) -> None:
        self.dismiss(None)
    
    def action_focus_next(self) -> None:
        """Focus the next agent option."""
        self.screen.focus_next()
    
    def action_focus_previous(self) -> None:
        """Focus the previous agent option."""
        self.screen.focus_previous()
    
    def action_select_focused(self) -> None:
        """Select the currently focused option."""
        focused = self.app.focused
        if isinstance(focused, AgentOption):
            self.dismiss({
                "agent_id": focused.agent_id,
                "agent_name": focused.agent_name,
            })
        elif focused and hasattr(focused, "id") and focused.id == "cancel-btn":
            self.dismiss(None)


# ============================================================
# Model Selector Modal (Multi-Model Support)
# ============================================================


class ModelOption(Button):
    """A selectable model option in the modal."""
    
    DEFAULT_CSS = """
    ModelOption {
        width: 100%;
        height: auto;
        min-height: 3;
        padding: 1;
        margin: 0 0 1 0;
        background: #1f3460;
        border: solid #334155;
        text-align: left;
    }
    
    ModelOption:hover {
        background: #334155;
        border: solid #60a5fa;
    }
    
    ModelOption:focus {
        background: #334155;
        border: solid #60a5fa;
    }
    
    ModelOption.-active {
        border: solid #4ade80;
        background: #1e4620;
    }
    """
    
    def __init__(self, model_id: str, name: str, active: bool = False, **kwargs):
        super().__init__(**kwargs)
        self.model_id = model_id
        self.model_name = name
        self.is_active = active
        if active:
            self.add_class("-active")
    
    def compose(self) -> ComposeResult:
        status = "✓ " if self.is_active else "  "
        yield Label(f"{status}🧠 {self.model_name}", classes="model-name")


class ModelSelectorModal(ModalScreen):
    """Modal dialog for selecting a model."""
    
    DEFAULT_CSS = """
    ModelSelectorModal {
        align: center middle;
    }
    
    ModelSelectorModal #modal-container {
        width: 60;
        height: auto;
        max-height: 80%;
        background: #16213e;
        border: round #60a5fa;
        padding: 2;
    }
    
    ModelSelectorModal .modal-title {
        text-align: center;
        color: #60a5fa;
        text-style: bold;
        margin-bottom: 2;
    }
    
    ModelSelectorModal .modal-hint {
        text-align: center;
        color: #94a3b8;
        margin-top: 1;
    }
    
    ModelSelectorModal .model-name {
        color: #f8fafc;
        text-style: bold;
    }
    
    ModelSelectorModal #cancel-btn {
        margin-top: 1;
        width: 100%;
        background: #334155;
        color: #f8fafc;
    }
    """
    
    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("j", "focus_next", "Next", show=False),
        Binding("k", "focus_previous", "Previous", show=False),
        Binding("down", "focus_next", "Next", show=False),
        Binding("up", "focus_previous", "Previous", show=False),
        Binding("enter", "select_focused", "Select", show=False),
    ]
    
    class ModelSelected(Message):
        """Message sent when a model is selected."""
        
        def __init__(self, model_id: str, model_name: str):
            self.model_id = model_id
            self.model_name = model_name
            super().__init__()
    
    def __init__(self, models: list[dict], **kwargs):
        """
        Initialize the model selector.
        
        Args:
            models: List of model dicts with 'id', 'name', 'active' keys
        """
        super().__init__(**kwargs)
        self.models = models
    
    def compose(self) -> ComposeResult:
        with Vertical(id="modal-container"):
            yield Static("Select Model", classes="modal-title")
            
            for model in self.models:
                # Sanitize model ID for valid Textual widget ID (no colons, periods, etc.)
                safe_id = model["id"].replace(":", "_").replace(".", "_").replace("/", "_")
                yield ModelOption(
                    model_id=model["id"],
                    name=model.get("name", model["id"]),
                    active=model.get("active", False),
                    id=f"model-opt-{safe_id}",
                )
            
            yield Button("Cancel", id="cancel-btn", variant="default")
            yield Static("Press Esc to cancel | j/k to navigate | Enter to select", classes="modal-hint")
    
    def on_mount(self) -> None:
        """Focus the first model option on mount."""
        options = self.query(ModelOption)
        if options:
            options.first().focus()
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel-btn":
            self.dismiss(None)
        elif isinstance(event.button, ModelOption):
            self.dismiss({
                "model_id": event.button.model_id,
                "model_name": event.button.model_name,
            })
    
    def action_cancel(self) -> None:
        self.dismiss(None)
    
    def action_focus_next(self) -> None:
        """Focus the next model option."""
        self.screen.focus_next()
    
    def action_focus_previous(self) -> None:
        """Focus the previous model option."""
        self.screen.focus_previous()
    
    def action_select_focused(self) -> None:
        """Select the currently focused option."""
        focused = self.app.focused
        if isinstance(focused, ModelOption):
            self.dismiss({
                "model_id": focused.model_id,
                "model_name": focused.model_name,
            })
        elif focused and hasattr(focused, "id") and focused.id == "cancel-btn":
            self.dismiss(None)


# ============================================================
# Message Widget
# ============================================================


class ChatMessage(Static):
    """A single chat message widget."""
    
    DEFAULT_CSS = """
    ChatMessage {
        width: 100%;
        padding: 1;
        margin: 0 0 1 0;
        background: #16213e;
        border-left: wide #334155;
    }
    
    ChatMessage.-user {
        border-left: wide #60a5fa;
    }
    
    ChatMessage.-assistant {
        border-left: wide #4ade80;
    }
    
    ChatMessage.-tool {
        border-left: wide #fbbf24;
        background: #1f3460;
    }
    
    ChatMessage .role-label {
        color: #4ade80;
        text-style: bold;
        margin-bottom: 1;
    }
    
    ChatMessage.-user .role-label {
        color: #60a5fa;
    }
    
    ChatMessage.-tool .role-label {
        color: #fbbf24;
    }
    """
    
    def __init__(self, message: MessageData, **kwargs):
        super().__init__(**kwargs)
        self.message = message
        self.add_class(f"-{message.role}")
    
    def compose(self) -> ComposeResult:
        # Role label
        role_text = self.message.role.capitalize()
        if self.message.tool_name:
            role_text = f"Tool: {self.message.tool_name}"
        
        yield Label(role_text, classes="role-label")
        
        # Content - render as markdown for assistant messages
        if self.message.role == "assistant":
            try:
                yield Static(Markdown(self.message.content))
            except Exception:
                yield Static(self.message.content)
        else:
            yield Static(self.message.content)
        
        # Tool result if present
        if self.message.tool_result:
            yield Static(
                f"Result: {self.message.tool_result[:200]}...",
                classes="tool-result",
            )
        
        # Citations
        for citation in self.message.citations:
            yield Static(
                f"📚 {citation.get('title', 'Unknown')} - {citation.get('book', '')}",
                classes="citation",
            )


# ============================================================
# Message List Widget
# ============================================================


class MessageList(VerticalScroll):
    """Scrollable list of chat messages."""
    
    DEFAULT_CSS = """
    MessageList {
        height: 1fr;
        padding: 1 2;
    }
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.messages: list[MessageData] = []
    
    def add_message(self, message: MessageData) -> None:
        """Add a message to the list."""
        self.messages.append(message)
        msg_widget = ChatMessage(message)
        self.mount(msg_widget)
        # Scroll to bottom
        self.scroll_end(animate=False)
    
    def clear_messages(self) -> None:
        """Clear all messages."""
        self.messages.clear()
        self.remove_children()
    
    def load_messages(self, messages: list[MessageData]) -> None:
        """Load a list of messages."""
        self.clear_messages()
        for msg in messages:
            self.add_message(msg)


# ============================================================
# Thinking Indicator
# ============================================================


class ThinkingIndicator(Static):
    """Animated thinking indicator."""
    
    DEFAULT_CSS = """
    ThinkingIndicator {
        width: 100%;
        height: 3;
        padding: 1;
        color: #22c55e;
        text-style: italic;
        display: none;
    }
    
    ThinkingIndicator.-visible {
        display: block;
    }
    """
    
    dots = reactive(0)
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._timer = None
    
    def on_mount(self) -> None:
        self._timer = self.set_interval(0.5, self._animate)
    
    def _animate(self) -> None:
        if self.has_class("-visible"):
            self.dots = (self.dots + 1) % 4
    
    def watch_dots(self, dots: int) -> None:
        self.update(f"Thinking{'.' * dots}")
    
    def show(self) -> None:
        self.add_class("-visible")
    
    def hide(self) -> None:
        self.remove_class("-visible")


# ============================================================
# Chat Input with Vim-like Mode
# ============================================================


class ChatInput(Vertical):
    """
    Chat input area with text area and send button.
    
    Supports two modes:
    - INSERT mode: Normal text input, Enter sends message
    - COMMAND mode: Keyboard navigation (j/k, n for new chat)
    
    Shift+Enter or Ctrl+Enter inserts newline in INSERT mode.
    Escape switches to COMMAND mode.
    """
    
    DEFAULT_CSS = """
    ChatInput {
        height: auto;
        max-height: 12;
        padding: 1;
        background: #16213e;
        border-top: solid #334155;
    }
    
    ChatInput TextArea {
        height: auto;
        min-height: 3;
        max-height: 8;
        background: #1f3460;
        border: solid #334155;
    }
    
    ChatInput TextArea:focus {
        border: solid #4ade80;
    }
    
    ChatInput #input-row {
        height: auto;
    }
    
    ChatInput #send-btn {
        width: 10;
        height: 3;
        margin-left: 1;
        background: #22c55e;
        color: #1a1a2e;
        text-style: bold;
        border: none;
    }
    
    ChatInput #send-btn:hover {
        background: #4ade80;
    }
    
    ChatInput #send-btn.-disabled {
        background: #334155;
        color: #94a3b8;
    }
    
    ChatInput #mode-display {
        height: 1;
        padding: 0 1;
        margin-top: 1;
    }
    
    ChatInput #mode-display.-insert {
        color: #4ade80;
    }
    
    ChatInput #mode-display.-command {
        color: #60a5fa;
    }
    """
    
    class Submitted(Message):
        """Message sent when user submits input."""
        
        def __init__(self, text: str):
            self.text = text
            super().__init__()
    
    class ModeChanged(Message):
        """Message sent when input mode changes."""
        
        def __init__(self, mode: str):
            self.mode = mode  # "insert" or "command"
            super().__init__()
    
    mode = reactive("insert")
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._disabled = False
    
    def compose(self) -> ComposeResult:
        with Horizontal(id="input-row"):
            yield TextArea(id="input-text")
            yield Button("Send", id="send-btn", variant="primary")
        yield Label("-- INSERT --", id="mode-display", classes="-insert")
    
    def on_mount(self) -> None:
        """Set up key bindings for the text area."""
        text_area = self.query_one("#input-text", TextArea)
        text_area.focus()
    
    def watch_mode(self, mode: str) -> None:
        """Update mode display when mode changes."""
        mode_label = self.query_one("#mode-display", Label)
        mode_label.remove_class("-insert", "-command")
        mode_label.add_class(f"-{mode}")
        
        if mode == "insert":
            mode_label.update("-- INSERT --")
        else:
            mode_label.update("-- COMMAND -- (press i or start typing to insert)")
        
        self.post_message(self.ModeChanged(mode))
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "send-btn" and not self._disabled:
            self._submit()
    
    def on_key(self, event) -> None:
        """Handle key events for mode switching and special keys."""
        text_area = self.query_one("#input-text", TextArea)
        
        # Handle Escape to enter command mode
        if event.key == "escape":
            self.mode = "command"
            text_area.blur()
            event.prevent_default()
            event.stop()
            return
        
        # In command mode, 'i' or any printable char enters insert mode
        if self.mode == "command":
            if event.key == "i" or (len(event.key) == 1 and event.key.isprintable()):
                self.mode = "insert"
                text_area.focus()
                if event.key != "i":
                    # Let the character through
                    return
                event.prevent_default()
                event.stop()
                return
            return
        
        # In insert mode, handle Enter vs Shift+Enter/Ctrl+Enter
        # In Textual, modified keys are named like "shift+enter", "ctrl+enter"
        key = event.key
        if key in ("shift+enter", "ctrl+enter"):
            # Insert newline - let it through
            return
        elif key == "enter":
            # Send message
            if not self._disabled:
                self._submit()
            event.prevent_default()
            event.stop()
    
    def _submit(self) -> None:
        text_area = self.query_one("#input-text", TextArea)
        text = text_area.text.strip()
        if text:
            self.post_message(self.Submitted(text))
            text_area.clear()
    
    def disable(self) -> None:
        """Disable input during processing."""
        self._disabled = True
        btn = self.query_one("#send-btn", Button)
        btn.add_class("-disabled")
        btn.disabled = True
    
    def enable(self) -> None:
        """Enable input after processing."""
        self._disabled = False
        btn = self.query_one("#send-btn", Button)
        btn.remove_class("-disabled")
        btn.disabled = False
    
    def focus_input(self) -> None:
        """Focus the text input and enter insert mode."""
        self.mode = "insert"
        self.query_one("#input-text", TextArea).focus()
    
    def enter_command_mode(self) -> None:
        """Enter command mode."""
        self.mode = "command"
        self.query_one("#input-text", TextArea).blur()


# ============================================================
# Conversation List Item
# ============================================================


class ConversationItem(ListItem):
    """A single conversation in the sidebar list."""
    
    DEFAULT_CSS = """
    ConversationItem {
        height: 3;
        padding: 0 1;
        background: #1f3460;
    }
    
    ConversationItem:hover {
        background: #334155;
    }
    
    ConversationItem.-selected {
        background: #22c55e;
        color: #1a1a2e;
    }
    
    ConversationItem Label {
        width: 1fr;
    }
    """
    
    def __init__(self, conversation: ConversationData, **kwargs):
        super().__init__(**kwargs)
        self.conversation = conversation
    
    def compose(self) -> ComposeResult:
        yield Label(self.conversation.title or "New Conversation")


# ============================================================
# Agent Tab (kept for compatibility but not used in new UI)
# ============================================================


class AgentTab(Button):
    """A tab for selecting an agent."""
    
    DEFAULT_CSS = """
    AgentTab {
        width: auto;
        height: 3;
        padding: 0 2;
        background: #1f3460;
        color: #94a3b8;
        border: none;
        margin: 0 1;
    }
    
    AgentTab:hover {
        background: #334155;
        color: #f8fafc;
    }
    
    AgentTab.-active {
        background: #22c55e;
        color: #1a1a2e;
        text-style: bold;
    }
    """
    
    def __init__(self, agent_id: str, agent_name: str, **kwargs):
        super().__init__(agent_name, **kwargs)
        self.agent_id = agent_id


# ============================================================
# Current Agent Display
# ============================================================


class CurrentAgentDisplay(Static):
    """Display the currently selected agent."""
    
    DEFAULT_CSS = """
    CurrentAgentDisplay {
        height: 2;
        padding: 0 1;
        background: #1f3460;
        border-bottom: solid #334155;
        content-align: center middle;
    }
    
    CurrentAgentDisplay .label {
        color: #94a3b8;
    }
    
    CurrentAgentDisplay .agent-name {
        color: #f472b6;
        text-style: bold;
    }
    """
    
    agent_name = reactive("No agent selected")
    
    def render(self) -> str:
        return f"Agent: [bold #f472b6]{self.agent_name}[/]"
    
    def set_agent(self, name: str) -> None:
        self.agent_name = name


# ============================================================
# Status Bar
# ============================================================


class StatusBar(Horizontal):
    """Status bar showing service health."""
    
    DEFAULT_CSS = """
    StatusBar {
        height: 1;
        background: #16213e;
        padding: 0 1;
        border-top: solid #334155;
    }
    
    StatusBar .indicator {
        width: auto;
        margin-right: 2;
    }
    
    StatusBar .indicator.-ok {
        color: #4ade80;
    }
    
    StatusBar .indicator.-error {
        color: #ef4444;
    }
    
    StatusBar .status-text {
        width: 1fr;
        text-align: right;
        color: #94a3b8;
    }
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._ollama_ok = False
        self._kiwix_ok = False
        self._api_ok = False
    
    def compose(self) -> ComposeResult:
        yield Label("● Ollama", id="ollama-status", classes="indicator")
        yield Label("● Kiwix", id="kiwix-status", classes="indicator")
        yield Label("● API", id="api-status", classes="indicator")
        yield Label("Press ? for help | Esc for commands", classes="status-text")
    
    def update_status(
        self,
        ollama: bool | None = None,
        kiwix: bool | None = None,
        api: bool | None = None,
    ) -> None:
        """Update service status indicators."""
        if ollama is not None:
            self._ollama_ok = ollama
            indicator = self.query_one("#ollama-status", Label)
            indicator.remove_class("-ok", "-error")
            indicator.add_class("-ok" if ollama else "-error")
        
        if kiwix is not None:
            self._kiwix_ok = kiwix
            indicator = self.query_one("#kiwix-status", Label)
            indicator.remove_class("-ok", "-error")
            indicator.add_class("-ok" if kiwix else "-error")
        
        if api is not None:
            self._api_ok = api
            indicator = self.query_one("#api-status", Label)
            indicator.remove_class("-ok", "-error")
            indicator.add_class("-ok" if api else "-error")


# ============================================================
# Empty State
# ============================================================


class EmptyState(Vertical):
    """Empty state for when there are no messages."""
    
    DEFAULT_CSS = """
    EmptyState {
        width: 100%;
        height: 1fr;
        align: center middle;
    }
    
    EmptyState .title {
        text-align: center;
        color: #f8fafc;
        text-style: bold;
    }
    
    EmptyState .hint {
        text-align: center;
        color: #94a3b8;
        margin-top: 1;
    }
    """
    
    def __init__(self, title: str = "", hint: str = "", **kwargs):
        super().__init__(**kwargs)
        self._title = title
        self._hint = hint
    
    def compose(self) -> ComposeResult:
        yield Label(self._title, classes="title")
        yield Label(self._hint, classes="hint")
