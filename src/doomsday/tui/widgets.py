"""
Custom widgets for Doomsday OS TUI.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from rich.markdown import Markdown
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Button, Label, ListItem, ListView, Static, TextArea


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
# Message Widget
# ============================================================


class ChatMessage(Static):
    """A single chat message widget."""
    
    DEFAULT_CSS = """
    ChatMessage {
        width: 100%;
        padding: 1;
        margin: 0 0 1 0;
        background: $surface;
        border-left: wide $border;
    }
    
    ChatMessage.-user {
        border-left: wide #00ccff;
    }
    
    ChatMessage.-assistant {
        border-left: wide #00ff88;
    }
    
    ChatMessage.-tool {
        border-left: wide #ffaa00;
        background: $surface-light;
    }
    
    ChatMessage .role-label {
        color: #00ff88;
        text-style: bold;
        margin-bottom: 1;
    }
    
    ChatMessage.-user .role-label {
        color: #00ccff;
    }
    
    ChatMessage.-tool .role-label {
        color: #ffaa00;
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
        color: #00aa66;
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
# Input Area
# ============================================================


class ChatInput(Vertical):
    """Chat input area with text area and send button."""
    
    DEFAULT_CSS = """
    ChatInput {
        height: auto;
        max-height: 12;
        padding: 1;
        background: $surface;
        border-top: solid $border;
    }
    
    ChatInput TextArea {
        height: auto;
        min-height: 3;
        max-height: 8;
        background: $surface-light;
        border: solid $border;
    }
    
    ChatInput TextArea:focus {
        border: solid #00ff88;
    }
    
    ChatInput #input-row {
        height: auto;
    }
    
    ChatInput #send-btn {
        width: 10;
        height: 3;
        margin-left: 1;
        background: #00aa66;
        color: #0a0f14;
        text-style: bold;
        border: none;
    }
    
    ChatInput #send-btn:hover {
        background: #00ff88;
    }
    
    ChatInput #send-btn.-disabled {
        background: #2a3a4a;
        color: #8899aa;
    }
    """
    
    class Submitted(Message):
        """Message sent when user submits input."""
        
        def __init__(self, text: str):
            self.text = text
            super().__init__()
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._disabled = False
    
    def compose(self) -> ComposeResult:
        with Horizontal(id="input-row"):
            yield TextArea(id="input-text")
            yield Button("Send", id="send-btn", variant="primary")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "send-btn" and not self._disabled:
            self._submit()
    
    def on_text_area_submitted(self, event) -> None:
        if not self._disabled:
            self._submit()
    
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
        """Focus the text input."""
        self.query_one("#input-text", TextArea).focus()


# ============================================================
# Conversation List Item
# ============================================================


class ConversationItem(ListItem):
    """A single conversation in the sidebar list."""
    
    DEFAULT_CSS = """
    ConversationItem {
        height: 3;
        padding: 0 1;
        background: $surface-light;
    }
    
    ConversationItem:hover {
        background: $border;
    }
    
    ConversationItem.-selected {
        background: #00aa66;
        color: #0a0f14;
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
# Agent Tab
# ============================================================


class AgentTab(Button):
    """A tab for selecting an agent."""
    
    DEFAULT_CSS = """
    AgentTab {
        width: auto;
        height: 3;
        padding: 0 2;
        background: $surface-light;
        color: $text-dim;
        border: none;
        margin: 0 1;
    }
    
    AgentTab:hover {
        background: $border;
        color: $text;
    }
    
    AgentTab.-active {
        background: #00aa66;
        color: #0a0f14;
        text-style: bold;
    }
    """
    
    def __init__(self, agent_id: str, agent_name: str, **kwargs):
        super().__init__(agent_name, **kwargs)
        self.agent_id = agent_id


# ============================================================
# Status Bar
# ============================================================


class StatusBar(Horizontal):
    """Status bar showing service health."""
    
    DEFAULT_CSS = """
    StatusBar {
        height: 1;
        background: $surface;
        padding: 0 1;
        border-top: solid $border;
    }
    
    StatusBar .indicator {
        width: auto;
        margin-right: 2;
    }
    
    StatusBar .indicator.-ok {
        color: #00ff88;
    }
    
    StatusBar .indicator.-error {
        color: #ff4444;
    }
    
    StatusBar .status-text {
        width: 1fr;
        text-align: right;
        color: #8899aa;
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
        yield Label("Press ? for help", classes="status-text")
    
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
        color: $text;
        text-style: bold;
    }
    
    EmptyState .hint {
        text-align: center;
        color: $text-dim;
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
